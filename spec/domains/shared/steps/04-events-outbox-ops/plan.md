# 步骤 04 子计划：事件契约、Relay、Inbox 与事件运维 API

## 1. 目标

完成共享底座事件闭环：事件契约注册/校验、Outbox Relay（含失败退避/死信/租约回收）、Inbox 消费幂等、事件管理/运维只读与重试 API、以及 5 个 `shared.*` 事件契约的种子（迁移 0005）。阶段 02/03 已写入 pending Outbox 事件与固定 payload；本阶段确保这些事件通过 active 契约校验并可被 Relay 投递。

## 2. 依据

- 数据模型：`../../data-model-design.md` §3.6（`event_contract`、`outbox_event`、`inbox_event`）、§5（保留）、§6（RLS）
- API 设计：`../../api-design.md` §3.5（信封）、§4.6（契约/Outbox/Inbox 接口）、§5（幂等/并发）、§6（事件底座/生产消费契约/共享事件/运维）、§7、§9（错误码）
- 全局事件约定：`../../../../api-conventions.md` §3.1（信封字段）、§3.2（事件清单）；`../../../../data-model-conventions.md` §2.1–2.3
- 阶段 01 契约：`emit_event`、`outbox_to_dict`、`audit`、`idempotency`、`context`；阶段 02/03 的事件 payload（必须与 T4.6 seed 的 schema 一致）：
  - `shared.store.status_changed`：`{store_id, code, from, to, changed_by, changed_at}`（6 键）
  - `shared.dictionary.updated`：`{type_code, revision, action, item_id, updated_at}`（5 键，`item_id` 可为 null）
  - `shared.file.ready`：`{file_id, store_id, source_domain, purpose, mime_type, size_bytes, sha256}`（7 键）
  - `shared.file.quarantined`：`{file_id, store_id, source_domain, purpose, reason}`（5 键，`reason` 可为 null）
  - `shared.file.deleted`：`{file_id, store_id, source_domain, reason, deleted_by}`（5 键，`deleted_by`/`reason` 可为 null）

## 3. 交付物与文件

| 文件 | 责任 |
|---|---|
| `backend/pyproject.toml` | 添加 `jsonschema` 依赖；同步 lock |
| `backend/app/config.py` | 增加 `shared_event_publish_url: str = os.getenv("SHARED_EVENT_PUBLISH_URL", "")` |
| `backend/app/shared/schemas.py` | 追加 `EventContractCreate`、`EventContractAction`、`OutboxRetryRequest` 等 Pydantic 模型 |
| `backend/app/shared/services/contracts.py` | `validate_payload_schema`、`validate_event_payload`、`contract_to_dict`、`list_contracts`、`create_contract`、`transition_contract` |
| `backend/app/shared/services/outbox.py` | 扩展：`emit_event` 接入契约校验；`outbox_to_dict` 完整字段（含 `trace_id`/`locked_*` 可选）；`event_to_envelope` |
| `backend/app/shared/services/inbox.py` | `consume_once`、`mark_inbox_dead`、`inbox_to_dict` |
| `backend/app/shared/workers/__init__.py`、`README.md`、`relay.py` | `publish_event_default`、`relay_pending_outbox`；从 `outbox` 复用 `event_to_envelope` |
| `backend/app/workers/tasks.py`、`celery_app.py`、`README.md` | 新增 Celery 任务 `shared.outbox.relay`（队列 `shared.events`）；路由与启动说明更新 |
| `backend/app/shared/api/events.py` | `router`：契约/Outbox/Inbox 全部 HTTP 接口 |
| `backend/app/main.py` | 挂载 `events.router`（prefix `/api/v1/shared`） |
| `backend/app/shared/seed.py` | 增加 `seed_shared_event_contracts(conn)`（幂等 5 条 active 契约）；`seed_shared_defaults` 调它 |
| `backend/alembic/versions/0005_shared_event_contracts_seed.py` | `revision="0005_shared_event_contracts_seed"`，`down_revision="0004_shared_rls"`；upgrade 调 `seed_shared_event_contracts(bind)`；downgrade 删除 5 条共享事件契约 |
| `backend/alembic/versions/README.md` | 追加 0005 说明 |
| `backend/tests/test_shared_events.py` | 契约/校验/Relay/Inbox/API/Celery 测试 |
| `backend/tests/test_infra.py` | head 断言改为 `0005_shared_event_contracts_seed`；新增 0005 加载/源检查/契约存在断言 |
| `backend/tests/test_shared_foundation.py`（如需要） | 若 seed 行数断言受影响则调整为分别断言字典/编号/契约数量（不要写死总表行数） |

## 4. 关键接口与行为

### 4.1 事件契约（`services/contracts.py`）

- 常量：`ALLOWED_PRODUCERS = {"product","marketing","trade","service","finance","intelligence","platform","shared","agent"}`；`EVENT_TYPE_RE = ^[a-z_]+(\.[a-z_]+){2,}$`。
- `validate_payload_schema(schema: dict) -> None`：
  - schema 必须是 dict（否则 `422 SHARED_EVENT_CONTRACT_INVALID_SCHEMA`）；递归检查不得含字符串形式的 `$ref` 指向外部（`http://`/`https://`/`file://` 或含 `://`）；`jsonschema.Draft202012Validator.check_schema(schema)` 捕获 `SchemaError` → `422 SHARED_EVENT_CONTRACT_INVALID_SCHEMA`（details `[{field:"payload_schema", reason:"invalid_schema", message:...}]`）。
- `validate_event_payload(db, event_type: str, schema_version: int, payload: dict) -> None`：
  - 查 `EventContract` `(event_type, schema_version, status='active')`；无 active 契约 → 直接返回（不校验）；有 → `Draft202012Validator(contract.payload_schema).iter_errors(payload)`；有错误抛 `422 SHARED_EVENT_PAYLOAD_INVALID`，details `[{"field":"payload", "reason":"schema_validation", "message": err.message}]`（可拼首个错误路径）。
  - 被 `emit_event` 调用（见 §4.2）；测试验证不合法 payload 不能写入 Outbox。
- `contract_to_dict(c) -> dict`：字段 `id, event_type, schema_version, producer, aggregate_type, payload_schema, sample_payload, owner, description, status, created_by, created_at, updated_at, updated_by, version`（日期 `dt_str`）。
- `list_contracts(db, *, producer=None, status=None, event_type=None, page=1, page_size=20) -> tuple[list[EventContract], int]`：精确过滤；排序 `event_type asc, schema_version desc`；分页。
- `create_contract(db, actor, data: dict) -> EventContract`：
  - 校验：`event_type` 匹配正则≤96；`schema_version` int ≥1；`producer` ∈ ALLOWED_PRODUCERS；`aggregate_type` 非空≤48；`owner` 非空≤64；description 可空；`payload_schema` 通过 `validate_payload_schema`；`sample_payload` 若提供必须是 dict（不强校验符合 schema）；`status` 若传必须为 `draft`（否则 `422 SHARED_EVENT_CONTRACT_INVALID_STATE`），默认 `draft`。
  - 重复 `(event_type, schema_version)` → `409 SHARED_EVENT_CONTRACT_DUPLICATE`。
  - 创建字段：`created_by/updated_by=actor.user_id`、`version=1`、`status="draft"`；`flush`；审计 `shared.event_contract.create`（resource event_contract，resource_id c.id，diff `{event_type, schema_version, producer, status}`）；返回。不 commit。
- `transition_contract(db, actor, contract_id, action: str, data: dict) -> EventContract`：
  - 查 id；不存在 → `404 SHARED_EVENT_CONTRACT_NOT_FOUND`；`version = data.get("version")` 若为 None 或 != contract.version → `409 VERSION_CONFLICT`（API 要求 body `version`；action `note` 可选≤512 写审计 diff）。
  - 转换表：`activate: draft→active`；`deprecate: active→deprecated`；`retire: deprecated→retired`；其他 → `422 SHARED_EVENT_CONTRACT_INVALID_STATE`（details `{current_status, allowed_statuses}`）；更新 `status`、`updated_by/updated_at`、`version += 1`；`flush`；审计 action `shared.event_contract.{action}`（resource event_contract，diff `{from,to,note?}`）；返回。不 commit。

### 4.2 Outbox 扩展（`services/outbox.py`）

- `emit_event(...)` 保持阶段 01 签名；在基本校验后、新插入前调用 `validate_event_payload(db, event_type, schema_version, payload or {})`（若库中存在该 `(event_type, schema_version)` 的 active 契约）。若同 `idempotency_key` 已存在，直接返回已有行（不重新插入）；这样重复 key 不因契约变更受阻。校验顺序：基本参数/大小校验 → 若同幂等键已存在返回现有 → `validate_event_payload` → 插入。
- `event_to_envelope(event: OutboxEvent) -> dict`：字段与 `../../api-design.md` §3.5 完全一致：`event_id, event_type, schema_version, occurred_at, producer, aggregate_type, aggregate_id, store_id, version, idempotency_key, trace_id, payload`；`occurred_at` 用 `dt_str`；`payload` 原样。
- `outbox_to_dict(event, *, include_payload=False) -> dict`：在阶段 01 基础字段上补齐 `trace_id`，可选（永远返回）`locked_until`/`locked_by`（`dt_str`/原值）；字段集合：`id, event_id, event_type, schema_version, occurred_at, producer, aggregate_type, aggregate_id, store_id, version, idempotency_key, trace_id, status, attempts, next_attempt_at, last_error, published_at, locked_until, locked_by, created_at` + 条件 `payload`；日期 `dt_str`。

### 4.3 Inbox（`services/inbox.py`）

- `inbox_to_dict(row: InboxEvent) -> dict`：`id, consumer_domain, consumer, event_id, event_type, idempotency_key, store_id, status, attempts, last_error, received_at, processed_at, expires_at`（日期 `dt_str`）。
- `consume_once(db, *, consumer_domain: str, consumer: str, envelope: dict, handler: Callable[[dict], Any]) -> str`：
  - 提取 `event_id = envelope.get("event_id")`、`event_type = envelope.get("event_type")`；缺失/非字符串 → `400 VALIDATION_ERROR`；`store_id = envelope.get("store_id")`、`idempotency_key = envelope.get("idempotency_key")`。
  - 查询已有行 `(consumer, event_id)`：
    - 不存在：新建 `InboxEvent(consumer_domain, consumer, event_id, event_type, idempotency_key, store_id, status="processing", attempts=1, received_at=now)`；`flush()`；调用 `handler(envelope)`；成功后 `status="processed"`, `processed_at=now`, `last_error=None`, `flush()`；返回 `"processed"`。`flush()` 确保唯一约束冲突在调用 handler 前暴露（PG 并发下捕获 `IntegrityError` → rollback savepoint/重查，按已存在处理；SQLite 单测不并发）。
    - 已存在且 `status in ("processed","skipped","processing")`：返回 `"duplicate"`（`skipped` 也返回 duplicate 供 ACK；不调用 handler）。
    - 已存在且 `status == "dead"`：返回 `"skipped"`（不自动处理）。
    - 已存在且 `status == "failed"`：`attempts += 1`、`status="processing"`、`last_error=None`、`processed_at=None`、`flush()`；调用 handler；成功置 `processed`、`processed_at=now`、`flush()`，返回 `"processed"`。
  - 调用 `handler` 抛异常：更新（新行或重试行）`status="failed"`、`last_error=str(exc)[:2000]`、`processed_at=None`、`flush()`，然后原样 `raise`（记录失败；生产可在独立事务中重试；单元测试需 `db.commit()` 保存 failed 状态以验证下一次重试）。注意：若调用方捕获异常后回滚整个事务，Inbox 行也会回滚，队列重试将重新插入；这也是可接受的至少一次语义。
- `mark_inbox_dead(db, inbox_id: str, error: str | None = None) -> InboxEvent`：查 `id`；不存在 → `404 SHARED_INBOX_ENTRY_NOT_FOUND`；置 `status="dead"`、`last_error=error`（可选）、`processed_at=None`；`flush`；返回。不 commit。
- 消费者在业务事务内调用 `consume_once`；本阶段只提供库函数与测试，不改造商品域消费者。

### 4.4 Relay 与 Worker（`app/shared/workers/relay.py` + Celery）

- `publish_event_default(envelope: dict) -> None`：若 `settings.shared_event_publish_url` 非空 → `httpx.post(url, json=envelope, timeout=5.0)` 并 `raise_for_status()`；否则本地模式记录 debug 日志并返回（视为成功）。真实 RabbitMQ 适配器后续替换此函数（API 文档目标）；本阶段用可注入 publisher 测试。
- `relay_pending_outbox(*, limit: int = 100, publisher: Callable[[dict], None] | None = None, now: datetime | None = None, max_attempts: int = 10, session_factory: Callable[[], Session] | None = None) -> dict[str, int]`：
  - 默认 `session_factory=SessionLocal`、`publisher=publish_event_default`、`now=utcnow()`；返回 `{"fetched": n, "published": n, "failed": n, "dead": n}`。
  - 领取条件：`(status IN ('pending','failed') AND next_attempt_at <= now) OR (status='publishing' AND locked_until < now)`；按 `id asc` 取至多 `limit`；对每条/批量更新 `status="publishing"`、`attempts += 1`、`locked_by="shared-relay"`（或实例 UUID）、`locked_until = now + 60s`，提交（释放行锁/允许中断恢复）；再次读取已领取事件并转换 `event_to_envelope(event)`。
  - 发布结果：
    - 成功：`status="published"`, `published_at=now`, `last_error=None`, `locked_until=None`, `locked_by=None`；提交；`published += 1`。
    - 异常：`error = str(exc)[:512]`；若 `attempts >= max_attempts` → `status="dead"`, `next_attempt_at=now`（或保留）, `last_error=error`, 清 locks；写审计（`write_audit` 使用 `ActorContext(user_id="shared-relay", roles=frozenset({"system"}), permissions=frozenset(), source="system")`、`action="shared.outbox.dead_lettered"`、`resource_type="outbox_event"`、`resource_id=event.event_id`、`store_id=event.store_id`、`result="failed"`、`reason_code="OUTBOX_DEAD"`、`diff={"event_type": event.event_type, "attempts": event.attempts}`）；`dead += 1`。否则 `status="failed"`, `next_attempt_at = now + timedelta(seconds=min(60 * (2 ** (attempts - 1)), 3600))`, `last_error=error`, 清 locks；`failed += 1`。提交。
  - `fetched` 为领取数量；若 publisher 成功后 DB 更新失败，事件保持 publishing 租约到期后可重投（至少一次）；测试不模拟 DB 失败。
  - 可移植性：SQLite 不支持 `FOR UPDATE SKIP LOCKED`；单进程测试足够；PG 生产实现用 `with_for_update(skip_locked=True)` 或上述两步提交 + 租约；并发领取需在 PG 测试（阶段 05 限制/后续）。
- Celery：
  - `backend/app/workers/tasks.py` 增加 `@celery_app.task(name="shared.outbox.relay") def relay_shared_outbox(limit: int = 100) -> dict[str, int]: return relay_pending_outbox(limit=limit)`（注意避免与现有 `dispatch_outbox_task` 名称冲突；导入路径 `from app.shared.workers.relay import relay_pending_outbox`）。
  - `backend/app/workers/celery_app.py` 的 `task_routes` 增加 `"shared.outbox.relay": {"queue": "shared.events"}`；不改现有队列路由/应用名；`backend/app/workers/README.md` 增加任务与启动说明（`-Q ...,shared.events`）。
  - 测试可验证 `celery_app.tasks` 含 `shared.outbox.relay`，或 eager 调用返回 `{"fetched":0,...}`（若 `INLINE_TASKS`/eager）。

### 4.5 API（`api/events.py`，相对路径；main.py prefix `/api/v1/shared`）

所有接口 `apply_rls_context(db, actor)`；`platform:admin` 权限通过 `require_shared_permission("platform:admin")`；写接口带 `require_idempotency_key` 并使用 `start_idempotency`/`complete_idempotency`（阶段 02 `common.py`）。

- 契约：
  - `GET /events/contracts`：query `producer?, status?, event_type?, page, page_size`；返回 `page_result([contract_to_dict(c)...], ...)`。
  - `POST /events/contracts`：body `EventContractCreate{event_type, schema_version=1, producer, aggregate_type, payload_schema, sample_payload?, owner, description?, status?="draft"}`；调用 `create_contract`；完成幂等 `201`；commit；返回 201 envelope `data=contract_to_dict(contract)`。
  - `POST /events/contracts/{id}/actions/activate|deprecate|retire`：body `EventContractAction{version: int, note?: str}`；调用 `transition_contract(db, actor, id, action, data)`；幂等 200；commit；返回 200。
- Outbox：
  - `GET /events/outbox`：query `producer?, event_type?, status?, store_id?, aggregate_type?, aggregate_id?, date_from?, date_to?, include_payload=false, page=1, page_size=20`；`date_from/date_to` 为 `YYYY-MM-DD` 或 ISO datetime（`Z`），日期边界按 UTC 当日开始/结束（`date_to` 日期含当日）；精确过滤；按 `id desc` 排序；`data=page_result([outbox_to_dict(e, include_payload=include_payload) ...])`。
  - `GET /events/outbox/{event_id}`：按 event_id 查；不存在 → `404 SHARED_OUTBOX_EVENT_NOT_FOUND`；`write_audit(action="shared.event.outbox.view", resource_type="outbox_event", resource_id=event_id, store_id=event.store_id, diff={"event_type": event.event_type, "producer": event.producer})` 后 commit（审计查询详情写审计，按 API 文档）；返回 `outbox_to_dict(event, include_payload=True)`。
  - `POST /events/outbox/{event_id}/actions/retry`：幂等 key 必带；body `OutboxRetryRequest{note?}`；查 event_id 不存在 404；status 必须 `failed`/`dead`，否则 `422 SHARED_OUTBOX_INVALID_STATE` details `{current_status, allowed_statuses:["failed","dead"]}`；置 `status="pending", attempts=0, next_attempt_at=now, last_error=None, locked_until=None, locked_by=None, published_at=None`；`flush`；`write_audit(action="shared.outbox.retry", resource_type="outbox_event", resource_id=event_id, store_id=event.store_id, diff={"note": note})`；完成幂等 200 data=`outbox_to_dict(event, include_payload=True)`；commit。
- Inbox：
  - `GET /events/inbox`：query `consumer_domain?, consumer?, event_type?, status?, store_id?, date_from?, date_to?, page, page_size`；按 `id desc`；返回 `page_result([inbox_to_dict(row)...])`。
  - `GET /events/inbox/{id}`：按 int id 查询；不存在 → `404 SHARED_INBOX_ENTRY_NOT_FOUND`；返回 `inbox_to_dict(row)`。
  - 不提供 Inbox 写接口。
- 错误码仅使用 `../../api-design.md` §9：`SHARED_EVENT_CONTRACT_NOT_FOUND`(404)、`SHARED_EVENT_CONTRACT_DUPLICATE`(409)、`SHARED_EVENT_CONTRACT_INVALID_SCHEMA`(422)、`SHARED_EVENT_CONTRACT_INVALID_STATE`(422)、`SHARED_EVENT_PAYLOAD_INVALID`(422)、`SHARED_EVENT_PAYLOAD_TOO_LARGE`(422)、`SHARED_OUTBOX_EVENT_NOT_FOUND`(404)、`SHARED_OUTBOX_INVALID_STATE`(422)、`SHARED_INBOX_ENTRY_NOT_FOUND`(404)、通用码。

### 4.6 契约 seed 与迁移 0005

- `seed_shared_event_contracts(conn) -> None`（定义在 `app/shared/seed.py`，幂等按 `(event_type, schema_version)` 查重；`seed_shared_defaults(conn)` 在写完字典/编号后调用它）：
  - 5 条均 `schema_version=1`、`producer="shared"`、`owner="Shared"`、`status="active"`、`created_by="system"`、`updated_by="system"`、`version=1`；
  - 聚合类型：`shared.store.status_changed` → `store`；`shared.dictionary.updated` → `dictionary_type`；`shared.file.ready/quarantined/deleted` → `file`。
  - `payload_schema` 使用 JSON Schema（draft 2020-12）`{"type":"object","required":[...],"properties":{...}}`；`required` 键与阶段 02/03 payload 完全一致（见 §2 列表）；属性类型：字符串字段 `"type":"string"`，`store_id`/`item_id`/`sha256`/`reason`/`deleted_by` 允许 null 用 `["string","null"]`，`revision`/`size_bytes` 用 `"integer"`；不禁止额外字段（`additionalProperties` 不设为 false，便于向后兼容）；`sample_payload` 可给合规示例。
  - 作用：阶段 02/03 已写入事件在阶段 04 后会被 `validate_event_payload` 校验；因此 schema 必须宽松到接受现有 payload（特别是可空字段）。测试覆盖 5 条种子、合法 payload 通过、非法 payload 失败。
- `0005_shared_event_contracts_seed.py`：
  - `revision="0005_shared_event_contracts_seed"`、`down_revision="0004_shared_rls"`；`upgrade()` 调用 `seed_shared_event_contracts(bind)`（import 自 `app.shared.seed`）；`downgrade()` 删除 `event_contract` 中上述 5 个 `(event_type, schema_version=1)`（使用模型 Table 的 `delete().where(...)` 以兼容 schema）；不删除其他契约。
- 更新 `alembic/versions/README.md`；`tests/test_infra.py` head 断言更新为 `0005_shared_event_contracts_seed`，加载 0005 并断言 revision/down_revision；SQLite 升级后 `event_contract` 至少有 5 条 active 契约；downgrade base 后共享表清空。

### 4.7 测试要求（`backend/tests/test_shared_events.py`）

1. **契约服务/API**：seed 后列表含 5 条 active；admin `GET /events/contracts` 可见；`POST /events/contracts` 创建 draft 201（event_type 例 `custom.shared.test_created`），重复 409，非法 event_type 400/422，外部 `$ref`/坏 schema 422，`status` 非 draft 422；`activate` 需正确 version→active，旧 version 409，非法转换（draft→deprecate/retire）422；deprecate/retire 成功；动作写审计；写接口幂等重放；受限权限 403。
2. **payload 校验**：为测试事件创建 active 契约（required fields）后 `emit_event` 合法 payload 成功；缺必填/类型错误 → `422 SHARED_EVENT_PAYLOAD_INVALID` 且不写 Outbox；未注册事件类型不校验成功；`shared.file.ready` 种子契约对阶段 03 实际 payload 通过（可用 `emit_event` 重新发一条合法 7 键事件验证）。
3. **Relay**：`relay_pending_outbox` 用 fake publisher（首次抛错，之后成功）与自定义 session_factory/now：
   - 第一次：领取 pending，attempts=1，published 失败 → status failed、next_attempt_at 未来、failed=1、published=0；
   - 同 now 再跑不重复领取（没有 due 事件）→ fetched=0；
   - now 推进超过退避后再跑成功 → `published=1`、status published、published_at 设置、envelope 字段齐全、publisher 收到 `event_to_envelope`；
   - max_attempts=2 场景第二次失败 → dead、审计 `shared.outbox.dead_lettered`；`POST /events/outbox/{id}/actions/retry` 只能重试 failed/dead（pending/published 422），重置字段成功、审计 `shared.outbox.retry`；重试后再 Relay 成功发布；
   - 重复调用不会重复发布已 published 事件。
4. **Inbox**：`consume_once` 首次调用 handler 一次返回 processed；同事件再调返回 duplicate、handler 不再调用；handler 抛错时 status failed、last_error 记录并 re-raise（测试 catch 后 commit），再次调用成功→processed 且 attempts=2；构造 `skipped`/`dead` 行返回 duplicate/skipped 不调 handler；缺 event_id 400；`mark_inbox_dead` 生效；`GET /events/inbox` 过滤/分页与详情 404；无写接口（POST 405/404）。
5. **API 权限/过滤/审计**：`GET /events/outbox` 过滤 producer/status/event_type/aggregate/日期；`include_payload` 开关；详情含 payload 并写审计 `shared.event.outbox.view`；不存在 404；Inbox 列表/详情；受限用户调用各事件接口 403。
6. **Celery/路由**：`celery_app.tasks` 含 `shared.outbox.relay`；任务执行（无待处理事件或 mock）返回 `fetched/published/failed/dead` 结构；路由 queue `shared.events`。
7. **迁移/幂等**：`seed_shared_event_contracts` 重复调用不新增；`test_infra.py` 更新断言通过；`init_db`/`reset_db` 后 5 条契约存在（active）。

## 5. 验收标准

- `cd backend && uv sync --extra dev`（新增 `jsonschema`）；`cd backend && uv run python -m compileall -q app tests alembic` 通过；
- `cd backend && uv run pytest -q` 全绿（含阶段 00–03 与商品域测试；注意 seed 契约启用后阶段 02/03 事件仍通过校验）；
- 新建 `backend/app/shared/workers/` 有 README；更新 `backend/app/workers/README.md`、`backend/app/shared/README.md` 等；
- 5 条共享事件契约 seed 与阶段 02/03 payload 完全匹配；head 迁移为 `0005_shared_event_contracts_seed`；
- 所有 API/错误码/事件行为与 `../../api-design.md` §4.6、§6 一致（真实 RabbitMQ 适配器替换项已记录）。

## 6. 风险与后续

| 风险 | 处置 / 后续 |
|---|---|
| `jsonschema` 新依赖 | 加入 pyproject 并 `uv sync --extra dev`；若离线环境无包则需提前缓存（记录风险） |
| seed active 契约导致阶段 02/03 事件校验失败 | T4.6 schema 必须严格按阶段 02/03 已定义的 payload 键/可空性；T4.7 覆盖 5 类合法 payload 回归；如字段不符先修 schema/实现，不放宽到无校验 |
| Relay 在 SQLite 与 PG 的领取并发差异 | 单测 SQLite；生产 PG 需 `FOR UPDATE SKIP LOCKED` + 租约并发测试（阶段 05 限制）；两步提交 + 租约确保至少一次 |
| `publish_event_default` 用 HTTP 而非 RabbitMQ | 适配器可注入；真实 RabbitMQ（pika/kombu）后续替换；本阶段测试用 fake publisher；`SHARED_EVENT_PUBLISH_URL` 文档注明 |
| `consume_once` 失败状态可能随外层事务回滚 | 文档注明：推荐业务事务内使用（回滚即整体重试）；需要失败留痕时外层单独提交或使用独立失败会话（后续优化）；测试覆盖当前约定 |
| Inbox 多个消费者/重复事件 | `(consumer,event_id)` 唯一；同域多消费者名称不同即可独立处理；测试覆盖 |
| Outbox 详情查询写审计可能造成日志增长 | 仅详情接口写；列表不写；后续按采样/合规调整 |
| 契约多 active 版本并存 | 允许同 event_type 多版本 active（文档说明可标旧 deprecated）；`validate_event_payload` 按请求的 schema_version 匹配校验；后续可加唯一 active 约束 |
