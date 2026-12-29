# 步骤 02 子任务：T2-SITES-DICTIONARIES

> 子计划：`./plan.md`；上级：`../README.md`；状态：`../status.md`
> 文件所有权：仅创建/修改本任务列出的文件；不改阶段 00/01 的模型/内核契约（若需扩展先更新 `../README.md` 接口表）。

## 任务清单

- [ ] **T2.1 站点服务**
  - 文件：`backend/app/shared/services/stores.py`（新建）
  - 按 `plan.md` §4.2 实现 `store_to_dict`、`list_stores`、`get_store`、`create_store`、`update_store`、`change_store_status`、`bootstrap_data`；包含站点范围裁剪、404/403 错误码、字段校验、唯一冲突、乐观锁、审计（`shared.store.create/update/status_changed`）、状态机、`shared.store.status_changed` 事件（payload 固定 6 键：`store_id, code, from, to, changed_by, changed_at`；显式幂等键 `shared.store.status_changed:{id}:v{version}`）；不 commit。
  - 验证：服务级单测或经 T2.3/接口测试覆盖创建/更新/状态动作/事件/审计。

- [ ] **T2.2 字典服务与 ETag**
  - 文件：`backend/app/shared/services/dictionaries.py`（新建）
  - 按 `plan.md` §4.3 实现 `item_to_dict`、`type_to_dict`、`dictionary_revision`、`dictionary_etag`、`list_types`、`list_items`、`create_type`、`create_item`、`update_item`；校验/唯一冲突/乐观锁/code 不可变/status 过滤/q 搜索/审计/`shared.dictionary.updated` 事件（payload 固定 5 键：`type_code, revision, action, item_id, updated_at`；action 为 `type_created`/`item_created`/`item_updated`）；不 commit。
  - 验证：服务级调用验证 revision 变化、ETag 字符串带双引号、事件/审计记录。

- [ ] **T2.3 启动与站点 API 及公共幂等辅助**
  - 文件：`backend/app/shared/schemas.py`（追加 Store Pydantic 模型）、`backend/app/shared/api/common.py`（新建 `start_idempotency`、`complete_idempotency`）、`backend/app/shared/api/stores.py`（新建 `router`）
  - 路由（相对路径，无 `/api/v1/shared` 前缀）：`GET /bootstrap`、`GET /stores`、`GET /stores/{id}`、`POST /stores`（201）、`PATCH /stores/{id}`、`POST /stores/{id}/actions/disable|enable|archive`；权限/幂等键/审计/`apply_rls_context` 按 `plan.md` §4.1/§4.2；错误码按 `../../api-design.md` §9。
  - 验证：T2.6 接口测试通过；幂等重放响应头 `Idempotent-Replayed: true`。

- [ ] **T2.4 字典 API**
  - 文件：`backend/app/shared/schemas.py`（追加 Dictionary Pydantic 模型）、`backend/app/shared/api/dictionaries.py`（新建 `router`）
  - 路由：`GET /dictionaries`、`GET /dictionaries/{type_code}/items`（`ETag` + `If-None-Match` → 304）、`POST /dictionaries`、`POST /dictionaries/{type_code}/items`、`PATCH /dictionaries/{type_code}/items/{item_id}`；权限/幂等/状态过滤规则按 `plan.md` §4.3。
  - 验证：T2.6 接口测试覆盖 304、ETag 变化、错误码。

- [ ] **T2.5 路由挂载与事件/审计/幂等接线**
  - 文件：`backend/app/main.py`
  - `from app.shared.api import stores as shared_stores, dictionaries as shared_dictionaries`；`app.include_router(shared_stores.router, prefix="/api/v1/shared")`、`app.include_router(shared_dictionaries.router, prefix="/api/v1/shared")`；保留现有挂载顺序/异常处理器/`init_db()`；不改阶段 01 路由路径。
  - 验证：TestClient 路由存在、无重复路径冲突；`/healthz` 正常。

- [ ] **T2.6 站点/字典测试**
  - 文件：`backend/tests/test_shared_stores_dicts.py`
  - 按 `plan.md` §4.4 编写全部测试用例（bootstrap、stores、dictionaries、权限/站点隔离、事件 outbox、审计、幂等、ETag）；复用现有 `client`/`reset_state` fixtures；测试中创建的 `Store` 使用合法 code（`S01` 等）并注意 `Store.code` 全局唯一、与 seed 无冲突（seed 不含 store）。
  - 验证：`cd backend && uv run pytest -q tests/test_shared_stores_dicts.py -q` 全绿；全量 `uv run pytest -q` 无回归。

- [ ] **T2.7 文档与编译验证**
  - 文件：`backend/app/shared/README.md`、`backend/app/shared/services/README.md`、`backend/app/shared/api/README.md`、`backend/README.md`（如有新环境变量/接口变化则同步；无新增 env 则说明 shared 路由）
  - 验证：`cd backend && uv run python -m compileall -q app tests alembic` 通过；`cd backend && uv run pytest -q` 全绿；README 更新文件清单/作用。

## 接口契约（阶段 03+ 依赖）

- `app/shared/api/common.py`：`start_idempotency(request, db, actor, body, *, key, ttl_hours=24) -> (IdempotencyRecord, JSONResponse | None)`、`complete_idempotency(db, record, *, response_status, data, resource_type=None, resource_id=None)`。
- `app/shared/services/stores.py`：`bootstrap_data`、`store_to_dict`（字段按 `../../api-design.md` §3.1）；`get_store` 等。
- `app/shared/services/dictionaries.py`：`dictionary_etag(type_code, revision)`、`list_items`（bootstrap 复用其读取/或直接查询 active 项）。
- API 路径：`/api/v1/shared/bootstrap`、`/stores`、`/stores/{id}`、`/stores/{id}/actions/{disable|enable|archive}`、`/dictionaries`、`/dictionaries/{type_code}/items`、`/dictionaries/{type_code}/items/{item_id}`。
- 事件：`shared.store.status_changed`（payload 6 键）、`shared.dictionary.updated`（payload 5 键，action: `type_created|item_created|item_updated`）写入 `shared.outbox_event`（pending）。

## 完成定义

- 7 个任务全部勾选；
- `cd backend && uv run pytest -q` 全绿（含阶段 00/01 与商品域原测试）、`compileall app tests alembic` 通过；
- 更新 `../status.md` 与各 README；无未登记的新错误码/未实现却宣称的接口。
