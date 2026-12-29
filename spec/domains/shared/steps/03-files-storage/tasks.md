# 步骤 03 子任务：T3-FILES-STORAGE

> 子计划：`./plan.md`；上级：`../README.md`；状态：`../status.md`
> 文件所有权：仅创建/修改本任务列出的共享文件适配器/服务/API/测试；不改站点/字典/内核契约；新增依赖需同步 pyproject/lock。

## 任务清单

- [x] **T3.1 存储适配器与配置**
  - 文件：`backend/app/config.py`、`backend/tests/conftest.py`、`backend/app/shared/adapters/__init__.py`、`backend/app/shared/adapters/README.md`、`backend/app/shared/adapters/storage.py`
  - `config.py` 增加 `shared_storage_dir`（env `SHARED_STORAGE_DIR`，默认 `./shared_storage`）、`shared_storage_bucket`（env `SHARED_STORAGE_BUCKET`，默认 `shared`）；`conftest.py` 在 import app 前设置 `SHARED_STORAGE_DIR` 指向 `_TMP_DIR / "shared-storage"`（保留已有 env 清理）。
  - 实现 `ObjectMeta`、`StorageBackend` 协议/ABC、`LocalStorageBackend`（`presign_put`、`put_bytes`、`head`、`move`、`delete`、`presign_get`，`provider_name="local"`，路径穿越校验、sidecar 元数据）、`get_storage()` 单例。按 `plan.md` §4.1。
  - 验证：单元测试 `test_storage_adapter` 通过（写/head/move/delete/presign/越界 key）。

- [x] **T3.2 文件服务（状态机/权限/元数据）**
  - 文件：`backend/app/shared/services/files.py`
  - 按 `plan.md` §4.2 实现 `file_to_dict`、`authorize_file_access`、`presign_file_upload`、`complete_file_upload`、`direct_upload_file`、`get_file`、`delete_file`、`link_file`、`unlink_file`、`apply_scan_result`；常量（PURPOSES、大小上限、MIME 白名单、TTL、multipart 10MB）。包含权限/站点校验、状态机、`shared.file.*` 事件（payload/幂等键按 `plan.md`）、审计、幂等辅助集成由路由负责；不 commit。
  - 验证：服务级/接口测试（T3.5）覆盖状态与错误码。

- [x] **T3.3 文件公共 API**
  - 文件：`backend/app/shared/schemas.py`（追加 `FileRef`、`FilePresignRequest`、`FileCompleteRequest`、`FileDeleteRequest` 等）、`backend/app/shared/api/files.py`（`router`）、`backend/pyproject.toml`（加 `python-multipart`）、`backend/app/main.py`
  - 路由（相对路径，无 `/api/v1/shared` 前缀）：`POST /files/presign`、`POST /files/complete`、`POST /files`（multipart；幂等键取 header `Idempotency-Key` 或 form `idempotency_key`，都缺 400）、`GET /files/{file_id}`（`download` query）、`POST /files/{file_id}/actions/delete`；除 multipart 路由外使用 `require_idempotency_key`；统一 `get_actor` + `apply_rls_context` + `start_idempotency`/`complete_idempotency`；响应状态码/结构按 `plan.md` §4.3；`main.py` 用 `prefix="/api/v1/shared"` 挂载 `files.router`。
  - 验证：`uv sync --extra dev` 成功；TestClient 路由存在；multipart 上传接口可用。

- [x] **T3.4 文件内部 API（link/unlink/scan-result）**
  - 文件：`backend/app/shared/api/files.py`（追加 `internal_router`）、`backend/app/shared/schemas.py`（`FileLinkCreateRequest`、`FileScanResultRequest`）、`backend/app/main.py`
  - 路由：`POST /internal/files/{file_id}/links`（201，重复返回既有；校验 `domain==X-Service-Name` 不符 403）、`DELETE /internal/files/{file_id}/links/{link_id}`（204；`link.domain==service_name` 不符 403）、`POST /internal/files/{file_id}/scan-result`（200 file 摘要）；`service_name=Depends(get_internal_service)`；调用服务并 commit；`main.py` 用 `prefix="/api/v1/shared"` 挂载 `files.internal_router`（最终 `/api/v1/shared/internal/files/*`）。
  - 验证：T3.5 内部接口测试通过（缺服务名 401、token 规则、204 空 body）。

- [x] **T3.5 文件测试**
  - 文件：`backend/tests/test_shared_files.py`
  - 按 `plan.md` §4.4 编写 8 组测试（存储适配器、pre-sign/complete、multipart、scan/download/事件、授权隔离、删除、内部 link、错误码/审计）；测试用 `get_storage().put_bytes(...)` 模拟直传；站点/用户用 `X-User-Id`/`X-Permissions`/`X-Site-Ids` 控制；避免修改全局 settings（动作用 env/临时目录已由 conftest 设好）。
  - 验证：`cd backend && uv run pytest -q tests/test_shared_files.py -q` 全绿；全量 `uv run pytest -q` 无回归。

- [x] **T3.6 文档与编译验证**
  - 文件：`backend/app/shared/adapters/README.md`（若 T3.1 未完成则补齐）、`backend/app/shared/services/README.md`、`backend/app/shared/api/README.md`、`backend/app/shared/README.md`、`backend/README.md`（env `SHARED_STORAGE_DIR`/`SHARED_STORAGE_BUCKET`；共享文件接口）
  - 验证：`cd backend && uv run python -m compileall -q app tests alembic` 通过；`cd backend && uv run pytest -q` 全绿；README 同步。

## 接口契约（阶段 04/05 依赖）

- `app/shared/adapters/storage.py`：`ObjectMeta`、`StorageBackend`、`LocalStorageBackend`、`get_storage()`。
- `app/shared/services/files.py`：`file_to_dict`、`authorize_file_access`、`presign_file_upload`、`complete_file_upload`、`direct_upload_file`、`get_file`、`delete_file`、`link_file`、`unlink_file`、`apply_scan_result`；事件 payload：`shared.file.ready`（7 键）、`shared.file.quarantined`（5 键）、`shared.file.deleted`（5 键）。
- API：`POST /api/v1/shared/files/presign`、`POST /api/v1/shared/files/complete`、`POST /api/v1/shared/files`、`GET /api/v1/shared/files/{id}`、`POST /api/v1/shared/files/{id}/actions/delete`；内部：`POST /api/v1/shared/internal/files/{id}/links`、`DELETE /api/v1/shared/internal/files/{id}/links/{link_id}`、`POST /api/v1/shared/internal/files/{id}/scan-result`。
- 依赖：`backend/pyproject.toml` 新增 `python-multipart`；env `SHARED_STORAGE_DIR`、`SHARED_STORAGE_BUCKET`；测试 conftest 设置临时存储目录。

## 完成定义

- 6 个任务全部勾选；
- `cd backend && uv run pytest -q` 全绿（含阶段 00–02 与商品域测试）、`uv run python -m compileall -q app tests alembic` 通过；
- 更新 `../status.md` 与本阶段相关目录 README；未使用未登记错误码；新增依赖已写入 `backend/pyproject.toml` 并同步。
