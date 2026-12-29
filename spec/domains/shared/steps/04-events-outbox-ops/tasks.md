# 步骤 04 子任务：T4-EVENTS-OUTBOX-OPS

> 子计划：`./plan.md`；上级：`../README.md`；状态：`../status.md`
> 文件所有权：仅创建/修改本任务列出的契约/事件/Relay/Inbox/API/seed/迁移/测试文件；不改阶段 02/03 的业务语义（如发现 payload 与 schema 不匹配，修 schema 或按设计文档确认后同步，不静默跳过校验）。

## 任务清单

- [x] **T4.1 事件契约服务与依赖**
  - 文件：`backend/pyproject.toml`（加 `jsonschema`）、`backend/app/shared/services/contracts.py`（新建）
  - 按 `plan.md` §4.1 实现 `validate_payload_schema`、`validate_event_payload`、`contract_to_dict`、`list_contracts`、`create_contract`、`transition_contract`；外部 `$ref` 禁止、JSON Schema draft 2020-12 校验、错误码生效；写审计；不 commit。
  - 验证：`uv sync --extra dev` 成功；单元/接口测试（T4.7）覆盖 schema 错误/payload 错误/状态转换。

- [x] **T4.2 Outbox 校验与序列化扩展**
  - 文件：`backend/app/shared/services/outbox.py`
  - 修改 `emit_event`：在确认无重复幂等键后调用 `validate_event_payload(db, event_type, schema_version, payload or {})`；保留阶段 01 的基本校验/大小限制/默认幂等键/返回已有行行为。新增 `event_to_envelope(event)`；扩展 `outbox_to_dict`（补 `trace_id`、`locked_until`、`locked_by`，日期 `dt_str`，`include_payload` 行为保持）。
  - 验证：T4.7 覆盖合法通过/非法 422/未注册事件不校验/重复幂等键返回既有；阶段 02/03 事件 payload 在契约 seed 后仍通过（见 T4.6/T4.7）。

- [x] **T4.3 Inbox 消费服务**
  - 文件：`backend/app/shared/services/inbox.py`（新建）
  - 按 `plan.md` §4.3 实现 `consume_once`（`(consumer,event_id)` 去重；processed/processing/skipped→duplicate；dead→skipped；failed 重试；handler 异常置 failed 并 re-raise；缺 event_id/event_type 400）、`mark_inbox_dead`、`inbox_to_dict`；不 commit（除文档说明调用方事务）。
  - 验证：T4.7 覆盖首次/重复/失败重试/dead/skipped 场景与 `mark_inbox_dead`。

- [x] **T4.4 Relay Worker 与 Celery 任务**
  - 文件：`backend/app/config.py`（加 `shared_event_publish_url`）、`backend/app/shared/workers/__init__.py`、`README.md`、`relay.py`；`backend/app/workers/tasks.py`、`celery_app.py`、`README.md`
  - 按 `plan.md` §4.4 实现 `publish_event_default`（`SHARED_EVENT_PUBLISH_URL` HTTP 或本地 no-op）、`relay_pending_outbox`（两步领取/发布/失败退避/死信/租约回收/计数返回；dead 写审计）；Celery 任务 `shared.outbox.relay` 与队列路由 `shared.events`；更新 workers README。
  - 验证：T4.7 覆盖成功、失败退避、下次成功、死信、重试不重复发布、Celery 任务注册/路由。

- [x] **T4.5 事件契约/Outbox/Inbox API**
  - 文件：`backend/app/shared/schemas.py`（追加 `EventContractCreate`、`EventContractAction`、`OutboxRetryRequest`）、`backend/app/shared/api/events.py`（新建 `router`）、`backend/app/main.py`
  - 路由（相对路径）：`GET/POST /events/contracts`、`POST /events/contracts/{id}/actions/activate|deprecate|retire`、`GET /events/outbox`、`GET /events/outbox/{event_id}`（详情写审计）、`POST /events/outbox/{event_id}/actions/retry`、`GET /events/inbox`、`GET /events/inbox/{id}`；`require_shared_permission("platform:admin")`、`apply_rls_context`、写接口 `require_idempotency_key` + `start_idempotency`/`complete_idempotency`；`main.py` 以 `prefix="/api/v1/shared"` 挂载 `events.router`。
  - 验证：T4.7 API 测试覆盖状态码/错误码/过滤/审计/幂等/权限。

- [x] **T4.6 共享事件契约 seed 与迁移 0005**
  - 文件：`backend/app/shared/seed.py`、`backend/alembic/versions/0005_shared_event_contracts_seed.py`、`backend/alembic/versions/README.md`、`backend/tests/test_infra.py`、`backend/tests/test_shared_foundation.py`（如需）
  - 按 `plan.md` §4.6 增加 `seed_shared_event_contracts(conn)`（5 条 active 契约，schema required 键与阶段 02/03 payload 精确一致）并让 `seed_shared_defaults` 调用；新增迁移 0005（upgrade seed、downgrade 删除 5 条）；更新 `alembic/versions/README.md`；`test_infra.py` head=`0005_shared_event_contracts_seed` 及相关断言；如 `test_shared_foundation.py` 有总行数断言则改为分项断言。
  - 验证：`cd backend && uv run pytest -q tests/test_infra.py tests/test_shared_foundation.py -q` 通过；重复 seed 不新增；SQLite 升级后 5 条 active 契约存在。

- [x] **T4.7 事件测试**
  - 文件：`backend/tests/test_shared_events.py`
  - 按 `plan.md` §4.7 编写 7 组测试（契约服务/API、payload 校验、Relay、Inbox、API 权限过滤审计、Celery、迁移/seed 幂等）；Relay 测试传入 fake publisher/自定义 now；Inbox 失败测试注意先 commit 失败状态再重试；覆盖 5 条种子契约与阶段 02/03 实际 payload 兼容性。
  - 验证：`cd backend && uv run pytest -q tests/test_shared_events.py -q` 全绿；全量 `uv run pytest -q` 无回归（重点确认阶段 02/03 测试在 active 契约生效后仍通过）。

- [x] **T4.8 文档与编译验证**
  - 文件：`backend/app/shared/README.md`、`backend/app/shared/services/README.md`、`backend/app/shared/workers/README.md`、`backend/app/workers/README.md`、`backend/README.md`（环境变量 `SHARED_EVENT_PUBLISH_URL`、Celery 队列 `shared.events`、依赖 `jsonschema`）
  - 验证：`cd backend && uv run python -m compileall -q app tests alembic` 通过；`cd backend && uv run pytest -q` 全绿；README 同步。

## 接口契约（阶段 05 依赖）

- `app/shared/services/contracts.py`：`validate_payload_schema`、`validate_event_payload`、`contract_to_dict`、`list_contracts`、`create_contract`、`transition_contract`。
- `app/shared/services/outbox.py`：`emit_event`（含契约校验）、`outbox_to_dict`、`event_to_envelope`。
- `app/shared/services/inbox.py`：`consume_once`、`mark_inbox_dead`、`inbox_to_dict`。
- `app/shared/workers/relay.py`：`relay_pending_outbox`、`publish_event_default`；Celery 任务名 `shared.outbox.relay`（队列 `shared.events`）。
- 事件契约 seed：5 条 `shared.*` 事件（`shared.store.status_changed`、`shared.dictionary.updated`、`shared.file.ready`、`shared.file.quarantined`、`shared.file.deleted`），`schema_version=1`、`status=active`。
- API 路径：`/api/v1/shared/events/contracts*`、`/events/outbox*`、`/events/inbox*`。
- 迁移 head：`0005_shared_event_contracts_seed`。

## 完成定义

- 8 个任务全部勾选；
- `cd backend && uv run pytest -q` 全绿（含阶段 00–03 与商品域原测试）、`uv run python -m compileall -q app tests alembic` 通过；
- 新增依赖已写入 `backend/pyproject.toml` 并同步 lock；
- 更新 `../status.md` 与相关 README；`test_infra.py` head 断言为 `0005_shared_event_contracts_seed`。
