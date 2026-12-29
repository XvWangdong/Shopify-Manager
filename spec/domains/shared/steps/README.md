# spec/domains/shared/steps

本目录存放**全域共享底座（Shared Foundation）**的分阶段实施计划、任务清单与开发状态。每阶段一个独立文件夹，与 `spec/domains/product/steps/` 的组织方式一致。

## 文件与目录约定

每个阶段文件夹（`00-*` ~ `05-*`）包含：

- `README.md`：阶段说明、依赖、范围、文件清单
- `plan.md`：阶段子计划（目标、依据、交付物、关键决策、验收、风险）
- `tasks.md`：可执行任务清单（任务 ID、文件所有权、接口契约、测试/验收命令、完成定义）

顶层文件：

- `README.md`：本说明、阶段总览、跨阶段接口、执行规则
- `status.md`：所有阶段的当前进度与总体验证记录（每阶段完成后由执行者更新）

## 阶段总览

| 阶段 | 文件夹 | 范围 | 依赖 | 任务数 | 状态 |
|---|---|---|---|---:|---|
| 00 | `00-foundation-models/` | `shared` 包骨架、配置、12 张 ORM 模型、基线迁移 + 种子 + RLS 迁移、测试夹具 | 无 | 8 | 未开始 |
| 01 | `01-shared-kernel/` | 权限扩展、共享上下文/RLS 写入、审计、幂等、编号序列、Outbox 写入原语、编号/审计 API 与内部服务鉴权 | 00 | 8 | 未开始 |
| 02 | `02-sites-dictionaries/` | 站点主数据（CRUD/状态动作/启动数据）、字典与 ETag、缓存/事件/审计/幂等接线 | 00、01 | 7 | 未开始 |
| 03 | `03-files-storage/` | 对象存储适配器、文件预签名/完成/直传/下载/删除、文件关联与扫描回调内部接口 | 00、01、02（复用 `api/common.py` 幂等辅助） | 6 | 未开始 |
| 04 | `04-events-outbox-ops/` | 事件契约服务与校验、Inbox 消费、Outbox Relay/Celery、事件运维 API、共享事件契约种子（迁移 0005） | 00、01、02、03 | 8 | 未开始 |
| 05 | `05-integration-acceptance/` | 路由/启动收尾、`/api/v1/platform/*` 过渡兼容别名、端到端验收、全量回归与文档同步 | 00–04 | 5 | 未开始 |

合计 42 个任务。任务 ID 全局唯一（`T0.*` ~ `T5.*`），详细任务见各阶段 `tasks.md`。

## 设计依据与能力映射

目标设计（实现必须与之一致；偏差需在对应阶段 `plan.md` 的「风险/偏差」中说明并在 `05` 阶段同步文档）：

- 共享底座总览：`../README.md`
- 数据模型：`../data-model-design.md`
- API/事件/内部契约：`../api-design.md`
- 全局约定：`../../../data-model-conventions.md`、`../../../api-conventions.md`

| 设计能力（`../data-model-design.md` / `../api-design.md`） | 实施阶段 |
|---|---|
| `shared.store`、`/bootstrap`、`/stores*` | 00（表）、02（API/服务） |
| `shared.dictionary_type` / `dictionary_item`、`/dictionaries*` | 00（表/seed）、02（API/缓存/ETag） |
| `shared.code_sequence` / `code_sequence_counter`、`/codes*`、`/internal/codes/reserve` | 00（表/seed）、01（服务/API） |
| `shared.file_object` / `file_link`、`/files*`、`/internal/files/*` | 00（表）、03（存储/服务/API/扫描/关联） |
| `shared.idempotency_record`、`Idempotency-Key` 中间件/守卫 | 00（表）、01（服务/API 接入） |
| `shared.audit_log`、`/audit-logs` | 00（表）、01（写入/查询服务/API）、02/03/04（各写动作接入） |
| `shared.outbox_event`、`emit_event` 原语 | 00（表）、01（写入原语）、02/03（业务事件接入） |
| `shared.event_contract`、契约 API/校验、5 个 `shared.*` 契约 seed | 00（表）、04（服务/API/迁移 0005） |
| `shared.inbox_event`、`consume_once` | 00（表）、04（服务/测试） |
| Outbox Relay / Celery 任务 | 04 |
| 事件/审计/编号运维 API | 01（审计/编号）、04（事件） |
| 兼容别名 `/api/v1/platform/{stores,files/*,audit-logs}` | 05 |
| 全量验收、README/状态同步 | 05 |

> 说明：`outbox_event` 的 Relay 与契约校验、`inbox_event` 消费在阶段 04 完成；阶段 02/03 只通过阶段 01 的 `emit_event` 写入 `pending` 事件，因此阶段 02/03 不依赖 04。

## 跨阶段共享接口（实现时不得随意改名）

> 详细签名在各阶段 `tasks.md` 的「接口契约」中固定；后续阶段按此调用。

| 模块/文件 | 对外接口（摘要） | 首次定义 |
|---|---|---|
| `backend/app/shared/models.py` | `SharedBase`；12 个模型：`Store`、`DictionaryType`、`DictionaryItem`、`CodeSequence`、`CodeSequenceCounter`、`FileObject`、`FileLink`、`IdempotencyRecord`、`EventContract`、`OutboxEvent`、`InboxEvent`、`AuditLog` | 00 |
| `backend/app/shared/seed.py` | `seed_shared_defaults(conn)`（幂等 seed 字典/编号定义/共享事件契约） | 00（04 扩展事件契约） |
| `backend/app/shared/context.py` | `apply_rls_context(db, actor, *, domain=None)`、`require_shared_permission(permission)`、`get_internal_service`/`service_actor`、`require_idempotency_key`、`actor_key` | 01 |
| `backend/app/shared/services/audit.py` | `write_audit(...)`、`write_denied_audit(...)`、`list_audit_logs(...)`、`sanitize_diff(...)` | 01 |
| `backend/app/shared/services/idempotency.py` | `request_fingerprint(...)`、`idempotency_begin(...)`、`idempotency_complete(...)`、`idempotency_fail(...)` | 01 |
| `backend/app/shared/services/codes.py` | `resolve_scope_key(...)`、`reserve_code(...)`、`CodeResult` | 01 |
| `backend/app/shared/services/outbox.py` | `emit_event(...)`、`OutboxEvent` 序列化 `outbox_to_dict(...)`、`event_to_envelope(...)` | 01（04 扩展校验/序列化） |
| `backend/app/shared/services/stores.py` | `list_stores`、`get_store`、`create_store`、`update_store`、`change_store_status`、`store_to_dict`、`bootstrap_data` | 02 |
| `backend/app/shared/services/dictionaries.py` | `list_types`、`list_items`、`create_type`、`create_item`、`update_item`、`dictionary_etag` | 02 |
| `backend/app/shared/adapters/storage.py` | `StorageBackend`、`LocalStorageBackend`、`get_storage()` | 03 |
| `backend/app/shared/services/files.py` | `presign_file_upload`、`complete_file_upload`、`direct_upload_file`、`get_file`、`delete_file`、`link_file`、`unlink_file`、`apply_scan_result`、`authorize_file_access`、`file_to_dict` | 03 |
| `backend/app/shared/services/contracts.py` | `validate_payload_schema`、`validate_event_payload`、`create_contract`、`list_contracts`、`transition_contract`、`contract_to_dict` | 04 |
| `backend/app/shared/services/inbox.py` | `consume_once(...)`、`mark_inbox_dead(...)` | 04 |
| `backend/app/shared/workers/relay.py` | `relay_pending_outbox(...)`、`publish_event_default(...)`、`event_to_envelope(...)` | 04 |
| `backend/app/shared/api/common.py` | `start_idempotency(...)`、`complete_idempotency(...)`（路由幂等复用） | 02 |
| `backend/app/shared/api/compat.py` | `router`（旧 `GET /api/v1/platform/stores` 别名）、`DeprecationMiddleware` | 05 |
| `backend/app/shared/api/*.py` | 公共路由（相对路径，由 `main.py` 挂到 `/api/v1/shared`）与内部路由（`/internal/*`） | 01–05 |

## 全局实现决策（所有阶段遵守）

1. **SQLite 兼容 + PostgreSQL `shared` schema**：`SharedBase.metadata` 的 schema 来自 `settings.shared_db_schema`（env `SHARED_DB_SCHEMA`；未设置且 DB URL 为 PostgreSQL 时默认 `shared`，SQLite 时为 `None`）。所有 ID/外键字段用 `String(36)`（与现有商品域一致，便于 SQLite），时间用 `DateTime(timezone=True)`，JSON 用 `app.database.JSONType`，大整数自增 PK 用 `BigInteger().with_variant(Integer, "sqlite")`。ORM 层不强依赖 PG 专有类型。
2. **Alembic 链**：现有 `0001_initial_product` → `0002_product_rls` 保持不变；新增 `0003_shared_baseline` → `0004_shared_rls` → `0005_shared_event_contracts_seed`。`backend/tests/test_infra.py` 的 head 断言需随阶段更新（00 改到 `0004`，04 改到 `0005`）；SQLite 迁移跳过 PG RLS。
3. **审计表分区**：初始实现用普通表 + `(created_at)` 索引与复合查询索引（SQLite 可建）；PostgreSQL 月分区作为生产优化后置（在阶段 05 文档/风险中记录），不阻塞功能与测试。
4. **路由前缀**：共享路由模块声明**相对路径**（如 `/stores`、`/files/presign`、`/internal/codes/reserve`），由 `app/main.py` 分别以 `prefix="/api/v1/shared"`（公共/内部）注册；不要把 `/api/v1/shared` 硬编码在各路由文件的每个路径里，便于阶段 05 复用文件路由做 `/api/v1/platform` 兼容别名。
5. **权限**：复用 `app/auth.py` 的 `ActorContext` / `get_actor` / `require_perm`；阶段 01 将 `platform:admin`、`platform:file`、`platform:audit_read` 加入 `ALL_PERMISSIONS`（admin/platform_admin/operator 自动拥有，viewer/product_dev 不默认拥有）。开发/测试仍用 Header 鉴权；不接入真实 Keycloak（后续计划）。
6. **统一信封/错误**：复用 `app/envelope.py`（`ok`/`error_envelope`/`page_result`/`dt_str`）与 `app/errors.py` 的 `DomainError`；共享错误码使用 `SHARED_*` 与 `api-conventions` 通用码；不得发明未在 `../api-design.md` §9 登记的错误码（若确需新增，先更新设计文档并在此登记）。
7. **幂等**：阶段 01 提供 `Idempotency-Key` 服务与依赖；阶段 02/03/04 的写接口按 `../api-design.md` §5.1 接入；响应重放保存 `data` 与状态码，不改写业务数据。
8. **测试**：所有共享测试放 `backend/tests/`（不新建测试子目录），文件命名 `test_shared_*.py`；每个阶段必须保持现有商品域测试全绿；运行命令：
   - `cd backend && uv run pytest -q`
   - `cd backend && uv run python -m compileall -q app tests alembic`
   - 迁移验证：`cd backend && uv run alembic -x ...`（测试中通过 Alembic Config 指向临时 SQLite 执行；见 `test_infra.py`）
9. **README 规则（AGENTS.md）**：每个新建目录必须有 `README.md`，说明整体作用、其中每个文件作用、每个子目录作用；新建文件若改变目录用途需同步该目录 README；后端顶层 `backend/README.md` 在阶段 05 统一更新（阶段 00–04 至少更新各自新建目录 README）。
10. **禁止**：不修改商品域业务语义、不删除商品域表、不把共享底座写成跨 schema 查询业务表；不引入真实外部服务依赖（S3/RabbitMQ/Keycloak 用可替换适配器或本地实现）。

## 各阶段执行顺序与验收规则

- 阶段严格按 00 → 01 → 02 → 03 → 04 → 05 顺序执行；每阶段开始前确认前置阶段 `tasks.md` 全部勾选且 `status.md` 状态为已完成。
- 每个任务完成即勾选 `tasks.md` 并补 `status.md`；阶段结束运行该阶段验收命令并记录结果。
- 阶段内如需变更跨阶段接口命名/签名，必须先更新本 README「跨阶段共享接口」，再同步修改受影响阶段任务。
- 任务清单 `tasks.md` 中每个任务均列：涉及文件、接口/行为要求、测试或验证点；「完成定义」见各文件末尾。

## 相关文档

- 共享底座总览：`../README.md`
- 数据模型：`../data-model-design.md`
- API 设计：`../api-design.md`
- 总进度：`./status.md`
- 产品域分步模板参考：`../../product/steps/README.md`、`../../product/steps/status.md`
- 仓库规程：`../../../../AGENTS.md`、`../../../../README.md`、`../../../../backend/README.md`
