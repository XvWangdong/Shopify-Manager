# 步骤 03 子计划：文件对象、存储适配与内部接口

## 1. 目标

实现共享底座文件能力：对象存储适配器（本地实现可测试）、预签名上传/完成登记/小文件直传、文件状态机与扫描结果回写、文件元数据/下载授权、软删、`file_link` 关联与内部服务接口、`shared.file.*` 事件写入（pending）。

## 2. 依据

- 数据模型：`../../data-model-design.md` §3.4（`file_object`/`file_link`）、§5（保留策略）、§6（RLS/权限）
- API 设计：`../../api-design.md` §2（权限点：`platform:file`、域读写权限）、§3.3（FileObject 结构）、§4.3（文件接口与状态机/授权/错误）、§5（幂等/并发）、§6.3（`shared.file.ready/quarantined/deleted` payload）、§7、§8（内部接口）、§9（错误码）
- 阶段契约：`../01-shared-kernel/tasks.md`、`../02-sites-dictionaries/tasks.md`（`start_idempotency`/`complete_idempotency`）
- 约束：所有下载/元数据访问需站点范围 + 关联实体读权限（初始实现以域读权限为授权粒度，域实体级回调作为后续扩展点）；`is_shared=true` 仅 `platform:admin` 上传，下载需 `platform:file`/`platform:admin`；仅凭 `file_id` 不可跨站/跨域下载；下载/拒绝写审计。

## 3. 交付物与文件

| 文件 | 责任 |
|---|---|
| `backend/app/config.py` | 增加 `shared_storage_dir`（env `SHARED_STORAGE_DIR`，默认 `./shared_storage`）、`shared_storage_bucket`（env `SHARED_STORAGE_BUCKET`，默认 `shared`） |
| `backend/tests/conftest.py` | 在 import app 前设 `SHARED_STORAGE_DIR` 为临时目录（如 `_TMP_DIR / "shared-storage"`），避免污染工作区；保留已有 env 清理 |
| `backend/app/shared/adapters/__init__.py`、`README.md` | 适配器包说明 |
| `backend/app/shared/adapters/storage.py` | `ObjectMeta`、`StorageBackend`（protocol/ABC）、`LocalStorageBackend`、`get_storage()`；`provider_name="local"` |
| `backend/app/shared/schemas.py` | 追加文件请求模型：`FileRef`、`FilePresignRequest`、`FileCompleteRequest`、`FileDeleteRequest`、`FileLinkCreateRequest`、`FileScanResultRequest` |
| `backend/app/shared/services/files.py` | 文件服务（见 §4） |
| `backend/app/shared/api/files.py` | `router`（公共）与 `internal_router`（内部） |
| `backend/app/main.py` | 挂载 `files.router`、`files.internal_router`（prefix `/api/v1/shared`） |
| `backend/pyproject.toml` | 添加 `python-multipart` 依赖（FastAPI `UploadFile`/`Form` 需要）；同步 lock（`uv sync --extra dev`） |
| `backend/tests/test_shared_files.py` | 本阶段测试 |

## 4. 关键接口与行为

### 4.1 存储适配器（`app/shared/adapters/storage.py`）

- `@dataclass(frozen=True) class ObjectMeta: size_bytes: int; mime_type: str; sha256: str`
- `StorageBackend` 方法：
  - `provider_name: str`（本地实现为 `"local"`）
  - `presign_put(key: str, *, mime_type: str, max_bytes: int, expires_in: int = 900) -> dict`：返回 `{"upload_url": ..., "method": "PUT", "expires_in": expires_in, "headers": {"Content-Type": mime_type}, "max_bytes": max_bytes}`；本地实现的 URL 为可识别的本地地址（如 `local://{bucket}/{key}`），不真正提供 HTTP 上传端点；测试通过 `put_bytes` 模拟客户端直传。
  - `put_bytes(key: str, content: bytes, *, mime_type: str) -> ObjectMeta`：写入对象内容 + 元数据 sidecar（如 `<path>.meta.json` 存 `mime_type`），返回 `ObjectMeta`（size、mime、sha256 hex）。
  - `head(key: str) -> ObjectMeta`：不存在抛 `FileNotFoundError`；本地实现读内容/ sidecar 算 sha256/size/mime（sidecar 缺失时 mime 用 `application/octet-stream`）。
  - `move(src_key: str, dst_key: str) -> None`：移动内容与 sidecar（创建父目录）；源不存在抛 `FileNotFoundError`。
  - `delete(key: str) -> None`：删除内容与 sidecar（不存在不报错）。
  - `presign_get(key: str, *, expires_in: int = 300) -> dict`：返回 `{"url": ..., "expires_at": dt_str(now + expires_in)}`；本地 URL 形如 `local://{bucket}/{key}`。
- 路径安全：key 拼接后 `resolve()` 必须位于 root 内（防 `..` 穿越）；key 不得以 `/` 开头。
- `get_storage() -> StorageBackend`：模块级单例，首次调用用 `Path(settings.shared_storage_dir)` 与 `settings.shared_storage_bucket` 构造 `LocalStorageBackend`；测试通过 env 在 import 前设置临时目录；不要求每次重建。
- 上传大小/类型（服务层常量，可集中在 `services/files.py`）：
  - `PURPOSES = {"product_upload","media_gen","campaign_asset","migration","export","logistics_label","email_asset","evidence","avatar","other"}`
  - 默认上限：图片类（`product_upload`/`avatar`/`email_asset`/`evidence`/`other`）20MB；`media_gen`/`campaign_asset` 200MB；`logistics_label`/`export`/`migration` 100MB；小文件直传 `multipart` 额外上限 10MB。
  - 允许 MIME：`image/png`、`image/jpeg`、`image/webp`、`image/gif`、`video/mp4`、`video/webm`、`application/pdf`、`text/csv`、`application/json`、`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`、`application/zip`；不在集合 → `415 SHARED_FILE_TYPE_NOT_ALLOWED`。
  - 空文件（size 0）→ `400 VALIDATION_ERROR`。

### 4.2 文件服务（`services/files.py`）

- `file_to_dict(file_obj, *, include_storage: bool = False) -> dict`：字段 `id, store_id, is_shared, source_domain, purpose, filename, mime_type, size_bytes, sha256, status, scan_status, scan_result, quarantine_reason, uploaded_by, expires_at, deleted_at, created_at, updated_at, version`（日期 `dt_str`）；`include_storage=True` 时加 `storage_provider, bucket, object_key`；普通 API 不返回 bucket/object_key。
- `authorize_file_access(db, actor, file_obj, *, for_download: bool = False) -> None`（按 §4 权限规则）：
  - 先站点范围：若 `file.store_id` 非空且 `actor.site_ids is not None` 且不在范围 → `write_denied_audit(actor=actor, action="shared.file.download" if for_download else "shared.file.read", resource_type="file_object", resource_id=file.id, store_id=file.store_id, reason_code="SITE_SCOPE_DENIED")` 后抛 `DomainError("SITE_SCOPE_DENIED", "无权访问目标站点", 403)`。
  - 允许条件（满足任一）：`platform:admin` 或 `platform:file` 在 `actor.permissions`；`file.uploaded_by` 非空且等于 `actor.user_id`（且 actor.source=="user"）；存在 `FileLink` 且其 `domain` 对应 `f"{domain}:read"` 权限在 `actor.permissions`（或 link.domain=="platform" 且 actor 有 `platform:admin`/`platform:file`）；对于 `file.is_shared=true` 额外要求 `platform:file` 或 `platform:admin`（优先于链接授权）。
  - 不满足：`write_denied_audit(... reason_code="SHARED_FILE_DOWNLOAD_DENIED" if for_download else "FORBIDDEN")` 后抛 `DomainError("SHARED_FILE_DOWNLOAD_DENIED", "无权下载该文件", 403)`（元数据读取可统一用该码或 `FORBIDDEN`；本实现统一 `SHARED_FILE_DOWNLOAD_DENIED` 403）。
  - 说明：域实体级授权回调（如"用户对该 SPU 是否有读权限"）本阶段以域读权限 + 站点范围代替，接口预留后续扩展（见 §7 风险/待确认）。
- `presign_file_upload(db, actor, payload: dict) -> dict`：
  - 权限：若 `is_shared=true` 需 `platform:admin`；否则需 `platform:file` 或 `platform:admin`；若带 `ref` 需引用域写权限 `f"{ref.domain}:write"` 或 `platform:admin`。无权限写 denied 审计（action `shared.file.upload` / resource_type `file_object`）并抛 `403 FORBIDDEN`。
  - 校验：`purpose` ∈ PURPOSES；`filename` 非空≤256；`mime_type` 白名单；`size_bytes` 正整数且 ≤对应 purpose 上限（超过 → `413 SHARED_FILE_TOO_LARGE`）；`is_shared` 默认 false；`is_shared=false` 时 `store_id` 必填（缺失 → `400 VALIDATION_ERROR`），校验站点存在（`404 SHARED_STORE_NOT_FOUND`）并在 actor 范围；`is_shared=true` 时 `store_id` 必须为空（否则 400 VALIDATION_ERROR）；`ref` 若提供：`domain` ∈ `{"product","marketing","trade","service","finance","intelligence","platform","shared"}`，`entity_type`/`entity_id` 非空，`role` 默认 `attachment` ≤32。
  - 创建 `FileObject`：`id=uuid4`、`store_id`、`is_shared`、`source_domain = ref.domain if ref else "shared"`、`purpose`、`storage_provider = storage.provider_name`、`bucket=settings.shared_storage_bucket`、`object_key = f"tmp/{file.id}/{uuid4().hex}"`（临时 key，完成时替换）、`filename`、`mime_type`、`size_bytes`、`sha256=None`、`status="pending_upload"`、`scan_status="pending"`、`uploaded_by = actor.user_id if actor.source=="user" else None`、`expires_at = now + 900s`、`version=1`；`db.add; db.flush()`。
  - 若 `ref`：创建 `FileLink(file_id=file.id, store_id=store_id, domain=ref.domain, entity_type=ref.entity_type, entity_id=ref.entity_id, role=ref.get("role") or "attachment", created_by=uploaded_by, created_at=now)`；`db.flush()`。
  - `presign = storage.presign_put(file.object_key, mime_type=mime_type, max_bytes=size_bytes, expires_in=900)`；写审计 `write_audit(action="shared.file.presign", resource_type="file_object", resource_id=file.id, store_id=file.store_id, diff={"purpose":..., "ref": ref})`；返回 `{"file_id": file.id, "upload_url": presign["upload_url"], "method": "PUT", "expires_in": presign["expires_in"], "headers": presign["headers"], "max_bytes": size_bytes}`。不 commit。
- `complete_file_upload(db, actor, file_id: str, sha256: str | None = None) -> FileObject`：
  - 取文件（不存在或 `status='deleted'` → `404 SHARED_FILE_NOT_FOUND`）；站点范围校验（`store_id` 非空且不在范围 → denied audit + 403 `SITE_SCOPE_DENIED`）；权限：allow `platform:admin`、或 `platform:file` +（`uploaded_by` 为空或 `uploaded_by==actor.user_id` 或 admin）；system actor 允许（内部服务）；否则 denied audit（action `shared.file.upload`）+ `403 FORBIDDEN`。
  - 状态必须 `pending_upload`，否则 `409 SHARED_FILE_STATE_INVALID`（details `{current_status, allowed_statuses:["pending_upload"]}`）。
  - `meta = storage.head(file.object_key)`（`FileNotFoundError` → `409 SHARED_FILE_STATE_INVALID` details `{reason:"object_missing"}`）；`meta.size_bytes != file.size_bytes` → `413 SHARED_FILE_TOO_LARGE`；`meta.mime_type != file.mime_type` → `415 SHARED_FILE_TYPE_NOT_ALLOWED`；`sha256` 入参非空且 != `meta.sha256` → `409 SHARED_FILE_STATE_INVALID`（details `{reason:"sha256_mismatch"}`）。
  - 最终 key：`f"{file.purpose}/{file.source_domain}/{file.id}/{meta.sha256}{ext}"`（`ext` 取自 filename 后缀并仅保留 `[A-Za-z0-9.]`，≤16；否则空）；`storage.move(old_key, final_key)`；更新 `object_key=final_key, sha256=meta.sha256, status="pending_scan", scan_status="pending", expires_at=None, updated_at=now, version += 1`；`flush`；写审计 `shared.file.complete`（resource file_object, store_id, diff `{status:"pending_scan"}`）；返回文件。不 emit 事件（等待扫描回调）。不 commit。
- `direct_upload_file(db, actor, *, filename, mime_type, content: bytes, purpose, store_id=None, is_shared=False, ref=None) -> FileObject`（供 `POST /files` multipart 调用）：
  - 大小 `size_bytes=len(content)`；`size_bytes == 0` → 400；超过 `min(purpose 上限, 10MB)` → `413 SHARED_FILE_TOO_LARGE`；其余校验/权限/建文件+链接逻辑复用 `presign_file_upload` 的路径（可调用内部 `_create_pending_file(...)` 返回 file+presign）；为其临时 key `storage.put_bytes(temp_key, content, mime_type=mime_type)`；然后调用内部完成逻辑等价 `complete_file_upload`（可提取 `_finalize_upload(db, actor, file, sha256=None)` 供两处复用，但对外保持两函数）；返回 `pending_scan` 文件。写审计 `shared.file.upload`（resource file_object）与完成审计；不 emit 事件。不 commit。
- `get_file(db, actor, file_id: str, *, download: bool = False) -> dict`：
  - 取文件；不存在或 deleted → `404 SHARED_FILE_NOT_FOUND`；`authorize_file_access(db, actor, file, for_download=download)`（站点范围+权限+拒绝审计）。
  - 若 `download=False`：返回 `{"file": file_to_dict(file), "links": links_summary}`；`links_summary` 仅当 actor 有 `platform:admin`/`platform:file` 或为上传人时返回 `[{"id","domain","entity_type","entity_id","role"}]`，否则返回 `[]`。
  - 若 `download=True`：状态 `pending_upload`/`pending_scan` → `409 SHARED_FILE_SCAN_PENDING`；`quarantined` → `409 SHARED_FILE_QUARANTINED`；`available` → `signed = storage.presign_get(file.object_key, expires_in=300)`；写审计 `shared.file.download`（success, resource file_object, store_id=file.store_id）；返回 `{"file": file_to_dict(file), "download": {"url": signed["url"], "expires_at": signed["expires_at"]}}`。
- `delete_file(db, actor, file_id: str, *, reason: str, version: int | None = None, force: bool = False) -> FileObject`：
  - 取文件；不存在/deleted → 404；站点范围校验；权限：`platform:admin`、`platform:file`、上传人本人、或任一关联 link 的 `domain:write`；否则 denied audit（action `shared.file.delete`）+ 403。
  - `version` 提供且不等于 file.version → `409 VERSION_CONFLICT`；存在 `FileLink` 且 `force=False` → `409 SHARED_FILE_IN_USE`；`force=True` 仅 `platform:admin` 允许（否则 403）。
  - 若 force：删除该文件所有 `FileLink` 行；更新 `status="deleted", deleted_at=now, updated_at=now, version += 1, expires_at=None`；`flush`；写审计 `shared.file.delete`（diff `{reason, force}`）；`emit_event(event_type="shared.file.deleted", producer="shared", aggregate_type="file", aggregate_id=file.id, store_id=file.store_id, version=file.version, payload={"file_id": file.id, "store_id": file.store_id, "source_domain": file.source_domain, "reason": reason, "deleted_by": actor.user_id or None}, idempotency_key=f"shared.file.deleted:{file.id}:v{file.version}")`；不删除存储对象（异步清理）、不 commit；返回 file。
- `link_file(db, *, actor, file_id, domain, entity_type, entity_id, role="attachment", store_id=None) -> FileLink`（内部/域服务调用；也供 presign 复用可选）：校验 file 存在且非 deleted（404）；domain 允许集合；entity_type/entity_id 非空≤64；role 非空≤32；`effective_store = store_id if store_id is not None else file.store_id`；若 `file.store_id` 非空且 `effective_store not in (None, file.store_id)` → `400 VALIDATION_ERROR`；若 `file.store_id is None` 且 `store_id` 传入 → 使用传入值（共享文件可被站点实体引用）；查重按唯一键；已存在返回已有（不新增）；否则创建 link（`created_by = actor.user_id if actor.source=="user" else None`）；`flush`；写审计 `shared.file.link`（resource_type `file_link`, resource_id link.id, store_id=effective_store）；不 commit。并发唯一键冲突（`IntegrityError`）捕获后重查并返回既有链接；API §9 的 `SHARED_FILE_LINK_DUPLICATE` 作为保留码（当前重复关联幂等返回既有，不返回 409）。
- `unlink_file(db, *, service_name: str, file_id: str, link_id: str) -> None`：查 link by id+file_id；不存在 → `404 SHARED_FILE_LINK_NOT_FOUND`；`link.domain != service_name` → 写 denied 审计（actor=service_actor(service_name), action `shared.file.unlink`, reason FORBIDDEN）并抛 `403 FORBIDDEN`；删除 link、`flush`；写审计 `shared.file.unlink`（resource_type file_link, resource_id link_id, store_id link.store_id，actor service_actor）；不 commit。
- `apply_scan_result(db, *, service_name: str, file_id: str, scan_status: str, scan_result: dict | None = None, scanner: str | None = None) -> FileObject`：
  - `scan_status` ∈ `passed`/`failed` 否则 400；取文件（不存在/deleted → 404）；`file.status` 必须 `pending_scan` 否则 `409 SHARED_FILE_STATE_INVALID`（details `{current_status, allowed_statuses:["pending_scan"]}`）。
  - 更新：`file.scan_status = scan_status`；`file.scan_result = {**(scan_result or {}), **({"scanner": scanner} if scanner else {})}`；若 passed：`status="available"`；若 failed：`status="quarantined"`，`quarantine_reason = (scan_result or {}).get("reason") or f"scan failed ({scanner or service_name})"`；`updated_at/version += 1`；`flush`。
  - 审计 `shared.file.scan`（actor=service_actor(service_name), resource file_object, resource_id=file.id, store_id=file.store_id, diff `{status, scan_status}`）。
  - 事件：passed → `shared.file.ready` payload `{"file_id", "store_id", "source_domain", "purpose", "mime_type", "size_bytes", "sha256"}`（7 键），幂等键 `shared.file.ready:{file.id}:v{file.version}`；failed → `shared.file.quarantined` payload `{"file_id", "store_id", "source_domain", "purpose", "reason"}`（5 键），幂等键 `shared.file.quarantined:{file.id}:v{file.version}`；两者 producer `shared`、aggregate_type `file`、aggregate_id `file.id`、store_id `file.store_id`、version `file.version`。不 commit。

### 4.3 API 路由（`api/files.py`，相对路径）

- 公共 `router`（`main.py` prefix `/api/v1/shared`）：
  - `POST /files/presign`：`get_actor` + `require_idempotency_key`；body `FilePresignRequest`（`filename, mime_type, size_bytes, purpose, store_id?, is_shared=false, ref?: FileRef{domain,entity_type,entity_id,role?}`）；幂等指纹 body；`presign_file_upload`；完成幂等 `status=200`、data 结果；`db.commit()`；返回 200 `ok`；成功时 HTTP 200（API 示例）。
  - `POST /files/complete`：`get_actor` + 幂等键；body `FileCompleteRequest{file_id, sha256?}`；`complete_file_upload`；完成幂等 200；commit；200。
  - `POST /files`：multipart：`file: UploadFile = File(...)`, `purpose: str = Form(...)`, `store_id: str | None = Form(None)`, `is_shared: bool = Form(False)`, `ref_domain/ref_entity_type/ref_entity_id/ref_role: str | None = Form(None)`, `idempotency_key: str | None = Form(None)`；幂等键取 header `Idempotency-Key` 或 form `idempotency_key`（都缺 → `400 VALIDATION_ERROR`，长度≤128，按 `require_idempotency_key` 规则校验）；读 `content = await file.read()`；构造 `ref` 若三者齐全，部分缺失 400；指纹用 sha256(content) 等；调用 `direct_upload_file`；完成幂等 201；commit；返回 201 `ok`。此路由不使用 `Depends(require_idempotency_key)`，以兼容 multipart 表单键。
  - `GET /files/{file_id}`：`get_actor`；query `download: bool = False`；`get_file`；返回 `ok(request, data)`（下载时 `data` 含 `file`/`download`；非下载时 `file`/`links`）。
  - `POST /files/{file_id}/actions/delete`：`get_actor` + 幂等键；body `FileDeleteRequest{reason, version?, force=false}`；`delete_file`；完成幂等 200；commit；200。
  - 所有路由开头 `apply_rls_context(db, actor)`（PG）。
- 内部 `internal_router`（同样 prefix `/api/v1/shared`；完整路径 `/api/v1/shared/internal/...`）：
  - `POST /internal/files/{file_id}/links`：`service_name = Depends(get_internal_service)`；body `FileLinkCreateRequest{domain, entity_type, entity_id, role="attachment", store_id?}`；校验 `payload.domain == service_name`（不符写 denied 审计并 `403 FORBIDDEN`；`platform`/`shared` 服务也不自动跨域）；`link_file(db, actor=service_actor(service_name), ...)`；commit；返回 201 `ok(request, {"link": link_to_dict(link)})`（重复关联返回既有的同结构 201）；`link_to_dict` 可放 `services/files.py` 或本文件（固定字段 `id,file_id,store_id,domain,entity_type,entity_id,role,created_by,created_at`；后续无复用，放 `api/files.py` 私有 helper 即可）。
  - `DELETE /internal/files/{file_id}/links/{link_id}`：service auth；`unlink_file`；commit；返回 `Response(status_code=204)`（无 body）。
  - `POST /internal/files/{file_id}/scan-result`：service auth；body `FileScanResultRequest{scan_status: Literal["passed","failed"], scan_result?: dict, scanner?: str}`；`apply_scan_result`；commit；返回 `ok(request, file_to_dict(file))`（不含 storage 字段）。
- 错误码仅使用 `../../api-design.md` §9 已登记：`SHARED_FILE_NOT_FOUND`(404)、`SHARED_FILE_TOO_LARGE`(413)、`SHARED_FILE_TYPE_NOT_ALLOWED`(415)、`SHARED_FILE_STATE_INVALID`(409)、`SHARED_FILE_SCAN_PENDING`(409)、`SHARED_FILE_QUARANTINED`(409)、`SHARED_FILE_IN_USE`(409)、`SHARED_FILE_LINK_NOT_FOUND`(404)、`SHARED_FILE_DOWNLOAD_DENIED`(403)、`SHARED_STORE_NOT_FOUND`(404)、`VERSION_CONFLICT`(409)、`VALIDATION_ERROR`(400)、`SITE_SCOPE_DENIED`(403)、`FORBIDDEN`(403)。

### 4.4 测试要求（`backend/tests/test_shared_files.py`）

1. 存储适配：`LocalStorageBackend` presign 结果字段；`put_bytes`/`head`/`move`/`delete`/`presign_get` 行为；越界 key 拒绝（`../`）。
2. 预签名/完成：创建站点（可用 API 带 idempotency key 或直接 Session 插入）；admin 预签名 png → 200、file_id、upload_url、headers、max_bytes；缺 `Idempotency-Key` 400；同键重放返回相同 file_id 且 `Idempotent-Replayed: true`、不新增文件；非法 purpose 400、未知 MIME 415、超大小 413、非共享缺 store_id 400、`is_shared=true` 非 admin 403、引用他站 store 站点范围 403、引用 domain 缺写权限 403；带 `ref` 创建 `file_link`；用 `get_storage().put_bytes(file.object_key, png_bytes, mime_type="image/png")` 模拟上传；complete 成功 → `pending_scan`、`sha256` 写入、最终 `object_key` 改变、版本增加、审计；重复 complete 409；size 不匹配 413；MIME 不匹配 415；sha256 入参不匹配 409；对象缺失 409。
3. 直传：`POST /files` multipart 上传小 PNG（带 `Idempotency-Key` 或 form `idempotency_key`、purpose、store_id，可带 ref 表单字段）→ 201、`pending_scan`、`sha256` 与本地 `sha256(content)` 一致；两种键位置至少各测一种；都缺键 400；无 ref 的 `source_domain="shared"`；缺失/非法表单字段报对应错误。
4. 扫描/下载/事件：`POST /internal/files/{id}/scan-result` 无服务名 401、带服务名成功；passed → `available`，`GET /files/{id}?download=true` 返回 `download.url/expires_at`，写 `shared.file.download` 审计，outbox 有 `shared.file.ready`（pending，payload 7 键）；failed → `quarantined`、下载返回 409 `SHARED_FILE_QUARANTINED`、outbox `shared.file.quarantined`（payload 5 键）；非 `pending_scan` 再回调 409；恶意/未知状态 400。
5. 授权/隔离：上传人可读/可下载；带 `product:read` 且站点范围的用户可下载有 `product` link 的文件（需测试用户有 `platform:file`? 依据 §4.2 授权：关联域读权限即可，不要求 platform:file；构造 `X-User-Id`/`X-Permissions: product:read`/`X-Site-Ids`）；无关联域读权限用户 403 `SHARED_FILE_DOWNLOAD_DENIED` 且拒绝审计写入；站点受限用户访问他站文件 403 `SITE_SCOPE_DENIED`；`is_shared=true` 文件需 `platform:file`/`platform:admin`（普通用户即便有 link 读权限也不允许？实现按 §4.2：is_shared 优先要求 platform 权限）；元数据 `download=false` 返回 `file`/`links` 且普通用户无 bucket/object_key；`links` 仅管理员/上传人可见。
6. 删除：有 link 的 `POST /files/{id}/actions/delete` 无 force → 409 `SHARED_FILE_IN_USE`；非 admin force → 403；admin force → 200、`deleted`、links 清空、outbox `shared.file.deleted` payload 5 键、审计；删后 GET 404；无 link 上传人可删除；越权用户 403。
7. 内部 link：service（`X-Service-Name: product`）建 `domain=product` link 201；重复调用返回既有 link（表行数不增）；`POST` 用不匹配的 `X-Service-Name: finance` 与 `domain=product` 返回 403；`DELETE` 用错误服务名（与 link.domain 不同）403；正确服务名 204；不存在 link 404；未带服务名 401。
8. 权限/幂等/事件全局：文件事件均为 `pending` 状态（无 Relay）；审计动作名称符合本计划；所有接口路径/响应信封符合 API 文档。

## 5. 验收标准

- `cd backend && uv sync --extra dev`（新增 `python-multipart`）；`cd backend && uv run python -m compileall -q app tests alembic` 通过；
- `cd backend && uv run pytest -q` 全绿（含阶段 00/01/02 与商品域测试）；
- 新建/更新目录 README 完整（`app/shared/adapters/README.md`、`app/shared/services/README.md`、`app/shared/api/README.md`、`app/shared/README.md` 等）；
- 文件状态机、授权、错误码、事件与 `../../api-design.md` §4.3/§6.3 一致；未实现真实对象存储/扫描器已记录。

## 6. 风险与后续

| 风险 | 处置 |
|---|---|
| 新增 `python-multipart` 依赖需同步 lock/环境 | T3.3 修改 `backend/pyproject.toml` 并 `uv sync --extra dev`；任务验收包含 |
| 本地存储 sidecar 与跨平台路径/Windows 分隔符 | 用 `Path` 拼接与 `resolve().is_relative_to(root)` 校验；key 统一 `/` 逻辑；测试在 Windows 可跑 |
| 本地 `local://` URL 不是真实 HTTP 预签名 | 仅为适配器接口占位；真实 S3 adapter 后续实现；测试通过 `put_bytes` 模拟直传；前端本地联调后续 |
| 下载授权未做域实体级回调 | 初始按"域读权限 + 站点范围"；记录为待改进（`../../api-design.md` §10 已列）；后续可在 `authorize_file_access` 增加可插拔 validator |
| `is_shared` 文件下载权限较严 | 按 API 文档 shared 文件需 `platform:file`/`platform:admin`；若业务需要"素材库共享读"可在后续放开时同步文档/测试 |
| 软删未物理删除对象 | 按设计异步清理；当前无清理任务，文件残留需后续 retention 任务（阶段 05 记录）；不影响接口语义 |
| 失败/拒绝审计使用独立 session 与 SQLite 锁 | 单测串行；如遇 database locked 调整 helper（已捕获异常不阻断响应） |
| presign 阶段即创建 link，上传失败留下待清理 link | 文件 deleted/过期清理时应删除 links；当前 delete force 删除；过期清理任务后续补；本阶段测试不依赖清理任务 |
