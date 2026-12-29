# 步骤 02 子计划：站点、字典与启动数据

## 1. 目标

在共享内核（步骤 01）之上实现共享底座第一批对外 API：站点主数据与字典参考数据，以及前端启动数据 `bootstrap`。要求站点范围隔离、乐观锁、幂等、审计、Outbox 事件（仅写入 pending）、ETag 缓存语义完整，并通过接口测试。

## 2. 依据

- 数据模型：`../../data-model-design.md` §3.1（`store`）、§3.2（`dictionary_type`/`dictionary_item`）、§6（RLS/权限上下文）
- API 设计：`../../api-design.md` §2（权限/通用约定）、§3.1（Store 结构）、§3.2（字典结构）、§3.6（Bootstrap）、§4.1（启动与站点接口）、§4.2（字典接口）、§5（幂等/并发）、§6.3（事件 payload）、§7（页面映射）、§9（错误码）
- 阶段 01 契约：`../01-shared-kernel/tasks.md`（`require_shared_permission`、`ensure_shared_site_access`、`apply_rls_context`、`require_idempotency_key`、`actor_key`、`request_fingerprint`、`idempotency_begin/complete/fail`、`write_audit`、`emit_event`、`dt_str`）
- 全局约定：`../../../../api-conventions.md` §2

## 3. 交付物与文件

| 文件 | 责任 |
|---|---|
| `backend/app/shared/schemas.py` | 追加 `StoreCreate`、`StoreUpdate`、`StoreStatusAction`、`DictionaryTypeCreate`、`DictionaryItemCreate`、`DictionaryItemUpdate` 等 Pydantic 模型（`extra="forbid"` 可防未知字段；字段/长度/正则与 API 文档一致） |
| `backend/app/shared/services/stores.py` | 站点服务与序列化：`store_to_dict`、`list_stores`、`get_store`、`create_store`、`update_store`、`change_store_status`、`bootstrap_data` |
| `backend/app/shared/services/dictionaries.py` | 字典服务与序列化：`item_to_dict`、`type_to_dict`、`dictionary_revision`、`dictionary_etag`、`list_types`、`list_items`、`create_type`、`create_item`、`update_item` |
| `backend/app/shared/api/common.py` | 公共幂等辅助：`start_idempotency`、`complete_idempotency`（供本阶段与阶段 03/04 写路由复用） |
| `backend/app/shared/api/stores.py` | `router`：`GET /bootstrap`、`GET /stores`、`GET /stores/{id}`、`POST /stores`、`PATCH /stores/{id}`、`POST /stores/{id}/actions/{disable|enable|archive}` |
| `backend/app/shared/api/dictionaries.py` | `router`：`GET /dictionaries`、`GET /dictionaries/{type_code}/items`、`POST /dictionaries`、`POST /dictionaries/{type_code}/items`、`PATCH /dictionaries/{type_code}/items/{item_id}` |
| `backend/app/main.py` | 挂载 `stores.router`、`dictionaries.router`（prefix `/api/v1/shared`） |
| `backend/tests/test_shared_stores_dicts.py` | 本阶段接口/服务测试 |

## 4. 关键接口与行为

### 4.1 公共幂等辅助（`app/shared/api/common.py`）

```python
def start_idempotency(request: Request, db: Session, actor: ActorContext, body: dict, *, key: str, ttl_hours: int = 24)
    -> tuple[IdempotencyRecord, JSONResponse | None]
def complete_idempotency(db: Session, record: IdempotencyRecord, *, response_status: int, data: object,
    resource_type: str | None = None, resource_id: str | None = None) -> None
```

- `operation = f"shared:{request.method.upper()}:{request.url.path}"`；`fingerprint = request_fingerprint(request.method, request.url.path, body, body.get("store_id"))`；`ak = actor_key(actor)`；调用 `idempotency_begin(db, operation=operation, actor_key=ak, key=key, request_hash=fingerprint)`。
- 若返回 `cached`：构造 `JSONResponse(status_code=cached["response_status"], content=ok(request, cached["data"]), headers={"Idempotent-Replayed": "true"})` 返回；否则 `(record, None)`。
- 路由统一模式：依赖 `key: str = Depends(require_idempotency_key)`；将 Pydantic 模型 `model_dump(mode="json")` 作为 `body` 传入；收到 `replayed_response` 直接返回；成功执行服务后 `complete_idempotency(db, record, response_status=201/200, data=..., resource_type=..., resource_id=...)`；`db.commit()`；失败路径按阶段 01 §4.3 标记 `idempotency_fail`（必要时独立事务；若业务事务回滚，重试同键可重新执行）。返回 `JSONResponse(status_code=201, content=ok(request, data))` 或 `ok(request, data)`。
- 说明：阶段 03 `files`、阶段 04 `events` 复用该 helper；不再各自实现一遍。

### 4.2 站点服务（`services/stores.py`）

- `store_to_dict(store)` 字段：`id, code, name, platform, primary_domain, timezone, currency, locale, status, settings, onboarded_at, created_at, updated_at, created_by, updated_by, version`；日期用 `dt_str`；`settings` 默认 `{}`。
- 站点范围：`actor.site_ids is None` 视为全部站点；否则仅可见/可操作 `store.id ∈ actor.site_ids`。
  - 列表：`Store.id.in_(sorted(actor.site_ids))`；空集合返回空列表。
  - 详情/写：不存在 → `404 SHARED_STORE_NOT_FOUND`；存在但不在 `site_ids` → 调 `ensure_shared_site_access`（写 denied 审计并抛 `403 SITE_SCOPE_DENIED`）。
- `list_stores(db, actor, *, status=None, page=1, page_size=20) -> tuple[list[Store], int]`：过滤 status 精确；按 `code asc, id asc` 排序；分页；返回 `(rows, total)`。
- `get_store(db, actor, store_id) -> Store`：按上述规则。
- `create_store(db, actor, data: dict) -> Store`：
  - service 层校验（router Pydantic 校验外再兜底）：`code` 匹配 `^[A-Z0-9][A-Z0-9_-]{1,15}$`；`name` 非空≤128；`platform` 默认 `shopify` ≤24；`timezone` 非空≤64；`currency` 匹配 `^[A-Z]{3}$`；`locale` 可空≤16；`settings` 为 dict（默认 `{}`）；`primary_domain` 可空≤256。校验失败 `400 VALIDATION_ERROR`（details `[{field, reason, message}]`）。
  - 唯一：`Store.code == code` → `409 SHARED_STORE_CODE_DUPLICATE`；`primary_domain` 非空且已存在 → `409 SHARED_STORE_DOMAIN_DUPLICATE`。
  - 创建：`id`/默认值由模型生成；`created_by=actor.user_id`、`updated_by=actor.user_id`、`version=1`；`db.add; db.flush()`。
  - 审计：`write_audit(db, actor=actor, action="shared.store.create", resource_type="store", resource_id=store.id, store_id=store.id, diff={"after": store_to_dict(store) 摘要/关键字段})`（diff 避免放整段 settings？可放 `code/name/status` 等必要字段；不得含敏感信息）。不 emit 事件（设计仅定义状态变更事件）。
  - 不 commit。
- `update_store(db, actor, store_id, data: dict) -> Store`：
  - 取 store（含范围校验）；`version = data.get("version")` 必须等于 `store.version`，否则 `409 VERSION_CONFLICT`；若 `"code" in data and data["code"] != store.code` → `422 SHARED_STORE_CODE_IMMUTABLE`（相同 code 忽略）。
  - 可变字段：`name, platform, primary_domain, timezone, currency, locale, settings`；逐项校验；`primary_domain` 改为其他非空值且冲突 → `409 SHARED_STORE_DOMAIN_DUPLICATE`。
  - 更新 `updated_by=actor.user_id, updated_at=utcnow(), version += 1`；`write_audit(..., action="shared.store.update", ..., diff={"before": {改前关键字段}, "after": {改后关键字段}})`；`flush()`；不 commit。
- `change_store_status(db, actor, store_id, action: str, data: dict) -> Store`：
  - `action ∈ {"disable","enable","archive"}`（其他 400）；取 store；`version` 必须存在且匹配当前 version（不匹配 409 `VERSION_CONFLICT`）；`reason` 可选 ≤512。
  - 转换：`disable: active→disabled`；`enable: disabled→active`；`archive: disabled→archived`；其他 → `422 SHARED_STORE_INVALID_STATE`，details `{current_status, allowed_statuses}`。
  - 更新：`status`、`updated_by`、`updated_at`、`version += 1`；`write_audit(action="shared.store.status_changed", ..., diff={"from": old, "to": new, "reason": reason})`；`emit_event(event_type="shared.store.status_changed", producer="shared", aggregate_type="store", aggregate_id=store.id, store_id=store.id, version=store.version, payload={"store_id": store.id, "code": store.code, "from": old_status, "to": new_status, "changed_by": actor.user_id, "changed_at": dt_str(now)}, idempotency_key=f"shared.store.status_changed:{store.id}:v{store.version}")`；`flush()`；不 commit。
  - 事件 payload 固定 6 个键（供阶段 04 契约 seed 校验）。
- `bootstrap_data(db, actor, *, store_id=None, dictionary_types: list[str] | None = None) -> dict`：
  - 可见站点：`list_stores` 风格但仅 `status="active"`，按 `code asc`；`store_id` 指定：先查；不存在 `404 SHARED_STORE_NOT_FOUND`；不在范围 `ensure_shared_site_access` → 403；若指定站点为 active → `selected_store_id=store_id`，否则 `selected_store_id=第一个 active 可见站点 id 或 None`；未指定 → 第一个 active 可见站点 id 或 None。
  - `stores` 返回精简字段（与 API §4.1 示例一致）：`[{id, code, name, timezone, currency, status}]`（可额外带 `platform`？保持示例 5 字段；测试断言这 5 字段）。
  - 字典类型：默认 `["currency","country","timezone","unit","platform"]`；按入参去重保序；对每个 code 查询 active `DictionaryType`，找不到跳过；返回 `dictionaries[code] = [{"code","label","label_en","sort","ext"}]`（仅 active 项，按 sort asc, code asc；不返回 id/status/version，与 API §4.1 示例一致）。
  - 返回 `{"server_time": dt_str(now), "selected_store_id": ..., "stores": [...], "dictionaries": {code: [items...]}}`。
- 路由 `api/stores.py`：
  - `GET /bootstrap`：auth（`get_actor`）；query `store_id: str | None`、`dictionary_types: str | None`（逗号分隔）；调用 `bootstrap_data`；`apply_rls_context`；返回 `ok`。
  - `GET /stores`：auth；query `status`, `page`（`Query(1, ge=1)`）、`page_size`（`Query(20, ge=1, le=100)`）；范围裁剪；`page_result`。
  - `GET /stores/{id}`：auth；`store_to_dict`。
  - `POST /stores`：依赖 `require_shared_permission("platform:admin")` + `require_idempotency_key`；body `StoreCreate`；幂等 helper；`create_store`；`data=store_to_dict(store)`、完成幂等 `201`、`resource_type="store", resource_id=store.id`；`db.commit()`；返回 201 envelope。测试按此断言。
  - `PATCH /stores/{id}`：同权限 + 幂等（`Idempotency-Key` 建议必带；按 API §5.1 列表 `PATCH /stores/{id}` 要求必带）；body `StoreUpdate`（含 required `version`）；调用 `update_store`；`data=store_to_dict(store)`；200。
  - 状态动作 3 个路由：`POST /stores/{id}/actions/disable|enable|archive`，权限 + 幂等必带；body `StoreStatusAction`（`version: int`，`reason: str|None`）；调用 `change_store_status`；`data=store_to_dict(store)`；200。
  - 注意：`apply_rls_context(db, actor)` 放在获取 actor 后（PG 生效）；`IDEMPOTENCY` 的 `store_id` 用 body `store_id`（store 更新无 body store_id，用 path id 或 None；指纹需稳定，可从 path id 传 None 也可固定 `store_id=None`；实现保持同一路由稳定即可）。

### 4.3 字典服务（`services/dictionaries.py`）

- `item_to_dict(item)` 字段：`id, code, label, label_en, sort, ext, status, version, created_at, updated_at`（时间 `dt_str`）。
- `type_to_dict(type_row, *, item_count=None)` 字段：`code, name, description, is_system, status, item_count`（若提供）, `updated_at`（`dt_str`）。
- 版本/revision 计算：`dictionary_revision(type_row, items) -> int`：对 `f"{type_row.updated_at.isoformat()}:{type_row.version}:{len(items)}:" + ",".join(f"{i.id}:{i.version}:{i.updated_at.isoformat()}:{i.status}" for i in sorted(items, key=lambda x: x.code))` 取 SHA-256 前 8 位十六进制转 int（`int(hashlib.sha256(s.encode()).hexdigest()[:8], 16)`）；任何 type/item 变更（status/version/updated_at/数量）都会改变 revision。`dictionary_etag(type_code, revision) -> str` 返回 `'"shared:dict:{type_code}:{revision}"'`（含双引号，直接作 `ETag` 头）。
- `list_types(db, *, status: str | None = None) -> list[dict]`：可选 status 过滤（不传返回全部，避免管理端看不到 disabled；默认 API 行为见路由：默认 `active`，`platform:admin` 可 `all`）；每个 type 统计 item 总数（或 active 数？item_count 定义：全部项计数？API 未明晰，定义 `item_count` 为该项 type 下全部字典项数量；测试断言）；排序 `name asc, code asc`；返回 `type_to_dict` 列表。
- `list_items(db, type_code, *, status: str = "active", q: str | None = None) -> dict`：
  - type 查询按 code；不存在 → `404 SHARED_DICTIONARY_NOT_FOUND`（无论 status；停用类型仍可读？定义返回读取，仅写/创建项时校验；若类型 disabled 仍可读取历史项；API 404 说明「不存在或已停用」？为简化：不存在 404；disabled type 仍可由管理员/读读取；若按 API 文档要求 disabled 404 则测试需覆盖；本文采用「不存在才 404」，disabled 允许读（历史解析需要），在计划注明偏差？API §4.2 写「未知类型 404」）；为保持一致，不改文档语义；disabled 不 404（文档 error 含义 "不存在或已停用"，但设计未强制 disabled 拒绝；此处选择可读并记录在 plan 风险，后续可收紧）。
  - 全部项用于计算 revision；过滤 `status`（`active`/`disabled`/`all`；其他 400 VALIDATION_ERROR）；`q` 对 `code`/`label`/`label_en` 不区分大小写 `ilike("%q%")`；排序 `sort asc, code asc`；返回 `{"type": {"code": code, "name": name, "revision": revision}, "items": [item_to_dict...]}`。
- `create_type(db, actor, data: dict) -> DictionaryType`：code 匹配 `^[a-z][a-z0-9_]{1,63}$`；name 非空≤128；description 可空≤256；重复 code → `409 SHARED_DICTIONARY_DUPLICATE`；创建 `is_system=False, status="active", version=1`；`created_by/updated_by=actor.user_id`；`flush`；`write_audit(action="shared.dictionary.type.create", resource_type="dictionary_type", resource_id=row.id, diff=...)`；`emit_event(event_type="shared.dictionary.updated", producer="shared", aggregate_type="dictionary_type", aggregate_id=row.id, payload={"type_code": row.code, "revision": revision, "action": "type_created", "item_id": None, "updated_at": dt_str(row.updated_at)}, idempotency_key=f"shared.dictionary.updated:{row.code}:{revision}:type_created")`；返回 row。不 commit。
- `create_item(db, actor, type_code, data: dict) -> DictionaryItem`：查 type（不存在 404）；code 非空≤64 匹配 `^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$`；label 非空≤128；label_en 可空≤128；sort 默认 0；status 默认 active ∈ active/disabled；ext dict 默认 {}；重复 `(type_id, code)` → `409 SHARED_DICTIONARY_ITEM_DUPLICATE`；创建、flush；计算 revision（重新查询全部项）；`write_audit(action="shared.dictionary.item.create", resource_type="dictionary_item", resource_id=item.id, diff=...)`；`emit_event(... action="item_created", item_id=item.id, revision, updated_at=dt_str(now))` 幂等键含 item.id/revision；返回 item。
- `update_item(db, actor, type_code, item_id, data: dict) -> DictionaryItem`：查 type（404）；查 item by id+type_id（404 `SHARED_DICTIONARY_ITEM_NOT_FOUND`）；`version` 必须等于 item.version 否则 409 `VERSION_CONFLICT`；若 `"code"` 与当前不同 → `422 SHARED_DICTIONARY_ITEM_IMMUTABLE`；可改 `label,label_en,sort,ext,status`；校验同上；`updated_by, updated_at, version += 1`；flush；审计 `shared.dictionary.item.update` diff；emit `shared.dictionary.updated` action `item_updated` item_id；返回 item。
- 路由 `api/dictionaries.py`：
  - `GET /dictionaries`：auth；query `status="active"`（仅 `platform:admin` 可传 `all`；非 admin 传 `all` 视作 `active` 或 403？定义：非 admin 忽略/强制 active；测试 admin all 能看到 disabled 类型）；返回 `{items: [...], total: n}`。
  - `GET /dictionaries/{type_code}/items`：auth；query `status="active"`（admin 可 `all`；非 admin 强制 active）、`q`；调 `list_items`；计算 ETag；若请求 `If-None-Match == etag` → 返回 `Response(status_code=304, headers={"ETag": etag})`（无 body）；否则 `JSONResponse(content=ok(request, data), headers={"ETag": etag, "Cache-Control": "private, max-age=60"})`。
  - `POST /dictionaries`：`require_shared_permission("platform:admin")` + 幂等必带；body `DictionaryTypeCreate`；`data=type_to_dict(type_row, item_count=0)`；201。
  - `POST /dictionaries/{type_code}/items`：同权限 + 幂等必带；body `DictionaryItemCreate`；`data=item_to_dict(item)`；201。
  - `PATCH /dictionaries/{type_code}/items/{item_id}`：同权限 + 幂等必带；body `DictionaryItemUpdate`（含 `version: int`）；`data=item_to_dict(item)`；200。
  - 失败不回写其他字典；`db.commit()` 由路由完成；审计/事件随事务提交。
- 关于缓存：本阶段不引入 Redis 依赖；ETag/revision 由数据库状态确定性计算，客户端可带 `If-None-Match` 命中 304；`shared.dictionary.updated` 事件供后续缓存/消费端失效。此实现偏差记录在 plan 风险。

### 4.4 测试要求（`backend/tests/test_shared_stores_dicts.py`）

1. Bootstrap：admin 得到 3 个 active 站点（自行创建几个 store 并含 disabled 一个验证不返回）、默认常用字典类型；`store_id` 在范围且 active → selected；`store_id` 不在范围 → 403 `SITE_SCOPE_DENIED`；不存在 → 404；`dictionary_types=currency,unknown` 只返回 currency 且忽略 unknown；精简字段正确。
2. Stores：GET 列表/详情（含范围裁剪；受限 actor 只看自己站点并访问他站 403）；POST 创建 201、字段默认值、审计写入 `shared.store.create`、缺 `Idempotency-Key` 400、同键重放返回同 id 且 `Idempotent-Replayed: true`、不重复创建；重复 code 409、重复 primary_domain 409；PATCH 更新成功 version+1、旧 version 409、改 code 422、审计 `shared.store.update`；状态动作：active→disabled→active 成功、active→archive 422、disabled→archive 成功、归档后 enable 422 `SHARED_STORE_INVALID_STATE`；每次状态变化写审计 `shared.store.status_changed` 与 outbox `shared.store.status_changed`（pending，payload 6 键且值正确）。
3. Dictionaries：种子 6 类型；GET items 返回 type code/name/revision 与 USD/EUR 等；ETag 响应头存在，带同 `If-None-Match` 得 304，PATCH 更新 USD label 后 ETag/revision 变化；POST type 成功/重复 409；POST item 成功/重复 409/未知 type 404；PATCH 改 code 422、旧 version 409、改 status 成功；审计写入；outbox `shared.dictionary.updated` 记录 payload `{type_code, revision, action, item_id, updated_at}`（type_created/item_created/item_updated）。
4. 权限：`X-Permissions: product:read` 调 POST/PATCH/actions 得 403 且 `shared.access.denied` 审计可查（或至少返回 403）；GET bootstrap 无需 `platform:admin`；`platform:admin` 权限用户可写；非 admin 传 `status=all` 字典列表不暴露 disabled（按实现定义断言）。

## 5. 验收标准

- `cd backend && uv run python -m compileall -q app tests alembic` 通过；
- `cd backend && uv run pytest -q` 全绿（含商品域原测试与阶段 00/01 测试）；
- `backend/app/shared/services/README.md`、`backend/app/shared/api/README.md`、`backend/app/shared/README.md` 已同步列出新文件；
- 测试覆盖上述所有接口/事件/审计/幂等/越权路径。

## 6. 风险与后续

| 风险 | 处置 |
|---|---|
| 文档提到 Redis 字典缓存，本阶段未引入 Redis | 采用确定性 revision/ETag + 304；事件供后续缓存失效；记录在阶段 05 限制 |
| 字典类型 disabled 是否 404 文档未强制 | 当前实现：读取允许（历史解析需要），写入仅平台管理员；若需拒绝需评审后调整文档/测试 |
| `Store.primary_domain` 部分唯一索引在 SQLite/PG 行为 | 模型层定义双条件；服务层显式查重返回 409 码，不依赖捕获 DB 错误 |
| 幂等 `PATCH`/actions 的指纹含 `version`，自动重放注意 | 指纹按 method+path+body+store_id；同键不同 `version` 应 409 IDEMPOTENCY_CONFLICT（符合约定） |
| 拒绝审计重复导致日志膨胀 | 仅权限/站点越权写 denied；普通校验错误不写审计 |
| 与设计文档 `dictionary_type` 无 revision 字段 | revision 由 `type.version + items` 计算，不新增列；如后续需持久 revision 再迁移 |
