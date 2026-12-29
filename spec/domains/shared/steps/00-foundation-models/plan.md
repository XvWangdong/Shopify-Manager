# 步骤 00 子计划：共享底座骨架、数据模型与迁移基线

## 1. 目标

在不破坏现有商品域后端与测试的前提下，建立 `backend/app/shared/` 共享模块骨架、`shared` schema 的全部 12 张 ORM 表、幂等种子数据、Alembic 基线/RLS 迁移与测试夹具，使后续 01–04 阶段可以直接在模型和事务基础上实现服务/API。

## 2. 依据

- 数据模型：`../../data-model-design.md` §2（通用约定）、§3.1–§3.7（12 张表）、§4–§6（索引/保留/RLS）
- API 设计：`../../api-design.md` §9（错误码，仅登记不实现）、§3（数据结构字段名）
- 全局约定：`../../../../data-model-conventions.md`、`../../../../api-conventions.md`
- 现有实现：`backend/app/database.py`（`Base`、`SessionLocal`、`init_db`、`reset_db`、`JSONType`、`utcnow`）、`backend/app/config.py`、`backend/alembic/env.py`、`backend/alembic/versions/0001_initial_product.py`、`0002_product_rls.py`、`backend/tests/conftest.py`、`backend/tests/test_infra.py`
- 现有表命名冲突检查：商品域 `Base.metadata` 已有 `OutboxEvent`/`EventInbox`/`TimelineEvent`，共享底座使用独立 `SharedBase` 与独立表名（`store`、`dictionary_type`、…、`outbox_event`、`inbox_event`、`audit_log`），SQLAlchemy 两个 DeclarativeBase 各自独立注册，避免覆盖。

## 3. 交付物与文件

| 文件 | 责任 |
|---|---|
| `backend/app/shared/README.md` | 共享模块说明（作用、文件/子目录职责、与设计文档映射） |
| `backend/app/shared/__init__.py` | 包标识；可导出 `SharedBase`（避免循环导入） |
| `backend/app/shared/models.py` | `SharedBase` + 12 个 SQLAlchemy 模型（字段/类型/约束/索引/枚举，见 §4） |
| `backend/app/shared/seed.py` | `seed_shared_defaults(conn)`：幂等写入系统字典类型/项与编号序列定义 |
| `backend/app/config.py` | 增加 `shared_db_schema` 配置（env `SHARED_DB_SCHEMA`） |
| `backend/app/database.py` | `init_db()`/`reset_db()` 同时处理 `Base.metadata` 与 `SharedBase.metadata`，PG 下自动建 schema；建表后调用 seed |
| `backend/tests/conftest.py` | 测试环境移除 `SHARED_DB_SCHEMA`，保证 SQLite 下无 schema 前缀 |
| `backend/alembic/versions/0003_shared_baseline.py` | `revision="0003_shared_baseline"`，`down_revision="0002_product_rls"`：建 `shared` schema（PG）、`SharedBase.metadata.create_all`、调用 seed；downgrade 仅 drop 共享表 |
| `backend/alembic/versions/0004_shared_rls.py` | `revision="0004_shared_rls"`，`down_revision="0003_shared_baseline"`：PostgreSQL 下为 6 张表启用 RLS 与策略（§5）；其他方言跳过 |
| `backend/alembic/versions/README.md` | 更新迁移清单（0001–0004） |
| `backend/tests/test_shared_foundation.py` | 模型元数据/约束/seed 幂等/初始化测试 |
| `backend/tests/test_infra.py` | 更新 head 断言为 `0004_shared_rls`；新增共享表在 SQLite 升级后存在、降级后不存在的断言；保留商品域迁移断言 |
| `spec/domains/shared/steps/00-foundation-models/tasks.md` 等 | 本阶段文档 |

## 4. 数据模型实现约定（与 `../../data-model-design.md` 对齐）

### 4.1 通用

- `SharedBase(DeclarativeBase)`：`metadata = MetaData(schema=settings.shared_db_schema)`。
- 配置：`Settings.shared_db_schema: str | None`，读取方式：
  - 若 env `SHARED_DB_SCHEMA` 非空 → 使用该值（如 `shared`）；
  - 否则若 `database_url` 以 `postgres` 开头 → 默认 `"shared"`；
  - 否则（SQLite 等）→ `None`。
- 字段类型（SQLite/PG 双兼容）：
  - ID/外键/`store_id`/`uploaded_by`/`created_by` 等 UUID 用 `String(36)`（默认 `uuid4` 字符串；`store.id` 支持由 API/测试传入固定 UUID）。
  - 布尔 `Boolean`；时间 `DateTime(timezone=True)`（默认 `utcnow` / 更新 `onupdate=utcnow`）；JSON `app.database.JSONType`；枚举状态用 `String(n)` + `CheckConstraint`（值见设计文档枚举）。
  - 自增大整数主键：`BigInteger().with_variant(Integer, "sqlite")` 作为 `primary_key=True, autoincrement=True`（`outbox_event.id`、`inbox_event.id`；`audit_log.id` 见 §4.7）。
  - 外键：仅 shared schema 内部 FK：`dictionary_item.type_id → dictionary_type.id`、`file_link.file_id → file_object.id`、`code_sequence_counter.sequence_id → code_sequence.id`；其余 `store_id`、`uploaded_by` 等只存值不建跨 schema FK。
- 表名按设计文档：`store`、`dictionary_type`、`dictionary_item`、`code_sequence`、`code_sequence_counter`、`file_object`、`file_link`、`idempotency_record`、`event_contract`、`outbox_event`、`inbox_event`、`audit_log`（共 12 张）。
- Python 类名（供后续阶段 import）：`Store`、`DictionaryType`、`DictionaryItem`、`CodeSequence`、`CodeSequenceCounter`、`FileObject`、`FileLink`、`IdempotencyRecord`、`EventContract`、`OutboxEvent`、`InboxEvent`、`AuditLog`。

### 4.2 字段/约束要点（对照设计文档）

- `Store`：`id, code(unique), name, platform(default shopify), primary_domain(nullable; partial unique), timezone, currency, locale, status, settings(JSON default {}), onboarded_at, created_by/created_at/updated_at/updated_by, version`；`CHECK (status IN ('active','disabled','archived'))`；`CHECK (char_length(currency)=3)`；`CHECK (code GLOB ...)` 在 SQLite/PG 不统一：用 Python/Pydantic 校验，不在 DB 层强制正则；`Index('ix_store_status','status')`；`primary_domain` 部分唯一索引用 `Index('uq_store_primary_domain','primary_domain', unique=True, postgresql_where=text('primary_domain IS NOT NULL'), sqlite_where=text('primary_domain IS NOT NULL'))`。
- `DictionaryType`：`id, code(unique), name, description, is_system, status, created_by/created_at/updated_at/updated_by, version`；`status IN ('active','disabled')`。
- `DictionaryItem`：`id, type_id FK, code, label, label_en, sort, ext(JSON default {}), status, created_by/created_at/updated_at/updated_by, version`；`UniqueConstraint('type_id','code')`；`Index('ix_dict_item_type_status_sort','type_id','status','sort')`。
- `CodeSequence`：`id, domain, code_type, prefix, code_template, width, step, scope_policy, status, description, created_by/created_at/updated_at/updated_by, version`；`UniqueConstraint('domain','code_type')`；`CHECK (scope_policy IN ('none','store','daily','monthly','yearly','custom'))`；`CHECK (width BETWEEN 1 AND 12)`；`CHECK (step > 0)`。
- `CodeSequenceCounter`：`id, sequence_id FK, scope_key(default ''), next_value(default 1; CHECK > 0), created_at/updated_at, version`；`UniqueConstraint('sequence_id','scope_key')`。
- `FileObject`：`id, store_id(nullable), is_shared, source_domain, purpose, storage_provider(数据库/模型默认 's3'，与设计文档一致；服务创建时写入实际适配器 provider_name，本地为 'local'), bucket, object_key, filename, mime_type, size_bytes, sha256, status, scan_status, scan_result(JSON), quarantine_reason, uploaded_by(nullable), expires_at, deleted_at, created_at/updated_at, version`；`UniqueConstraint('bucket','object_key')`；`CHECK ((is_shared AND store_id IS NULL) OR (NOT is_shared AND store_id IS NOT NULL))`；`CHECK (status IN (...))`、`CHECK (scan_status IN ('pending','passed','failed'))`；索引 `(store_id,purpose,created_at)`、`(source_domain,created_at)`、`(status,created_at)`、`sha256`、`expires_at`（可普通索引；部分索引用 `WHERE status='pending_upload'` 可选，SQLite/PG 双支持写法）。
  - 实现注意：`purpose` 目标值集合在服务层（步骤 03）校验；模型存 `String(64)`。`storage_provider` 默认可用 `local`（本仓库无真实 S3）；设计文档的 `s3` 是生产默认，实现以配置/适配器为准。
- `FileLink`：`id, file_id FK, store_id(nullable), domain, entity_type, entity_id, role(default 'attachment'), created_by, created_at`；`UniqueConstraint('file_id','domain','entity_type','entity_id','role')`；索引 `(domain,entity_type,entity_id)`、`store_id`、`file_id`。
- `IdempotencyRecord`：`id, operation, actor_key, idempotency_key, request_hash, status(default 'in_progress'), response_status(nullable), response_body(JSON nullable), response_ref(nullable), resource_type(nullable), resource_id(nullable), locked_until(nullable), created_at, completed_at(nullable), expires_at`；`UniqueConstraint('operation','actor_key','idempotency_key')`；索引 `expires_at`、`(resource_type,resource_id)`；`status IN ('in_progress','completed','failed')`。
- `EventContract`：`id, event_type, schema_version(default 1), producer, aggregate_type, payload_schema(JSON), sample_payload(JSON nullable), owner, description, status(default 'draft'), created_by/created_at/updated_at/updated_by, version`；`UniqueConstraint('event_type','schema_version')`；索引 `producer,status`、`status`；`status IN ('draft','active','deprecated','retired')`。
- `OutboxEvent`：`id(bigser PK), event_id(unique), event_type, schema_version(default 1), occurred_at(default utcnow), producer, aggregate_type, aggregate_id, store_id(nullable), version(default 1，聚合版本), idempotency_key(unique), trace_id(nullable), payload(JSON default {}), status(default 'pending'), attempts(default 0), locked_until(nullable), locked_by(nullable), next_attempt_at(default utcnow), last_error(nullable), published_at(nullable), created_at(default utcnow)`；索引 `(status,next_attempt_at,id)`、`(producer,occurred_at)`、`(aggregate_type,aggregate_id,occurred_at)`、`(event_type,created_at)`。
- `InboxEvent`：`id(bigser PK), consumer_domain, consumer, event_id, event_type, idempotency_key(nullable), store_id(nullable), status(default 'received'), attempts(default 1), last_error(nullable), received_at(default utcnow), processed_at(nullable), expires_at(nullable)`；`UniqueConstraint('consumer','event_id')`；索引 `(consumer_domain,status,received_at)`、`(event_type,received_at)`、`received_at`。
- `AuditLog`：**初始实现用普通表**（不建分区）：`id(bigser PK, autoincrement), actor_type, actor_id(nullable), actor_name(nullable), agent_run_id(nullable), action, resource_type, resource_id, store_id(nullable), result, reason_code(nullable), diff(JSON nullable), ip(nullable), user_agent(nullable), request_id(nullable), trace_id(nullable), created_at(default utcnow)`；索引 `(resource_type,resource_id,created_at)`、`(actor_id,created_at)`、`(action,created_at)`、`(store_id,created_at)`。`audit_log` 在 PG 的月分区作为后续优化（见 steps README 全局决策 3），字段/接口与设计文档一致。

### 4.3 种子数据（`seed.py`）

- 函数签名：`def seed_shared_defaults(conn) -> None`，接受 SQLAlchemy `Connection`（迁移与 `init_db` 传入绑定连接），在已有事务内执行；所有写入按自然键查重，幂等（可重复调用）。
- 必须 seed：
  - `dictionary_type` 6 个系统类型（`is_system=true, status='active'`）：`currency` 币种、`country` 国家/地区、`timezone` 时区、`unit` 单位、`platform` 平台、`carrier` 承运商。
  - `dictionary_item` 最小可用集合（`status='active'`，`sort` 按列举顺序，`ext` 至少含设计文档示例键）：
    - currency：`USD`(美元/`$`/minor_unit 2)、`EUR`(欧元/`€`/2)、`GBP`(英镑/`£`/2)、`CAD`(加元/`C$`/2)、`AUD`(澳元/`A$`/2)、`JPY`(日元/`¥`/0)、`CNY`(人民币/`¥`/2)；
    - country：`US`(美国/iso3 USA/phone_prefix +1)、`GB`(英国/GBR/+44)、`DE`(德国/DEU/+49)、`CA`(加拿大/CAN/+1)、`AU`(澳大利亚/AUS/+61)、`JP`(日本/JPN/+81)、`CN`(中国/CHN/+86)；
    - timezone：`UTC`、`America/Los_Angeles`、`America/New_York`、`Europe/London`、`Europe/Berlin`、`Asia/Shanghai`；
    - unit：`piece`、`kg`、`g`、`lb`、`oz`、`cm`、`in`；
    - platform：`shopify`；
    - carrier：`usps`、`ups`、`fedex`、`dhl`。
  - `code_sequence` 定义 7 条：`product/candidate`（`C-`，width 4，`none`，模板 `{prefix}{value}`）、`product/dd`（`DD-`，4，`none`）、`product/spu`（`SPU-`，4，`none`）、`product/crawl_task`（`CR-`，width 3，`daily`，模板 `{prefix}{scope_key}-{value}`）、`trade/order`（`SO-`，4，`none`）、`trade/purchase_order`（`PO-`，3，`none`）、`platform/approval`（`AP-`，2，`none`）。`step=1`、`status='active'`、`created_by='system'`。
  - 同时为 `scope_policy='none'` 的 6 条序列 seed 初始计数行（`scope_key=''`），`next_value` 分别为 candidate=1001、dd=2001、spu=1001、order=8821、purchase_order=102、approval=1，使首批编号与设计示例一致（`C-1001`、`DD-2001`、`SPU-1001`、`SO-8821`、`PO-102`、`AP-01`）；`daily` 类 `crawl_task` 不预置计数（按日从 1 开始 → `CR-YYYYMMDD-001`）。
- 不在本阶段 seed 事件契约（阶段 04 在 `seed.py` 追加并由迁移 0005 调用）。

### 4.4 数据库初始化与 Alembic

- `app/database.py`：
  - `init_db()`：导入 `app.models` 与 `app.shared.models`；PostgreSQL 下先确保 `Base.metadata.schema` 与 `SharedBase.metadata.schema` 存在（`CREATE SCHEMA IF NOT EXISTS`，schema 名做正则校验防注入，复用/抽离 `_SCHEMA_RE`）；分别 `Base.metadata.create_all(bind=engine)`、`SharedBase.metadata.create_all(bind=engine)`；然后在事务中调用 `seed_shared_defaults(conn)`。
  - `reset_db()`：分别 `drop_all`（共享先 drop，避免依赖顺序问题：`SharedBase.metadata.drop_all`、`Base.metadata.drop_all`；或按 FK 依赖自动排序），再 `create_all` 两者并 seed。
  - SQLite 下 schema 为 `None`，行为与现有商品域测试兼容；`Base`/`SharedBase` 的引擎与 Session 共用 `engine`/`SessionLocal`。
- Alembic：
  - `0003_shared_baseline.py`：`upgrade()` 中 `from app.shared.models import SharedBase`、`from app.shared.seed import seed_shared_defaults`；PostgreSQL 且 schema 存在时 `CREATE SCHEMA IF NOT EXISTS`；`SharedBase.metadata.create_all(bind=bind)`；`seed_shared_defaults(bind)`；`downgrade()` 仅 `SharedBase.metadata.drop_all(bind=bind)`（不 drop `shared` schema，不触碰商品域表）。
  - `0004_shared_rls.py`：PostgreSQL-only（参考 `0002_product_rls.py` 的模式）；`_schema()` 用 `settings.shared_db_schema or "shared"`；对以下 6 张表 `ENABLE ROW LEVEL SECURITY` 并建 `POLICY shared_tenant_isolation FOR ALL USING (...) WITH CHECK (...)`：
    - `store`：`current_setting('app.site_scope', true) = '*' OR id = ANY(string_to_array(current_setting('app.site_scope', true), ','))`
    - `file_object`、`file_link`、`audit_log`：`store_id IS NULL OR store_id = ANY(string_to_array(current_setting('app.site_scope', true), ','))`
    - `outbox_event`：`producer = current_setting('app.domain', true)`（`WITH CHECK` 同样）
    - `inbox_event`：`consumer_domain = current_setting('app.domain', true)`（`USING`/`WITH CHECK`）
    - `downgrade()`：drop policy + disable RLS（PG only）。
  - 迁移文件 docstring 说明与设计文档的差异：`store_id` 用 `varchar`（与现有 ORM `String(36)` 匹配，沿用 0002 的文本数组策略）；`audit_log` 分区后置；Worker 角色在生产用 BYPASSRLS 独立账号（见 `../../data-model-design.md` §6）。
  - 注意 Alembic `env.py` 目前只导入 `app.models` 到 `Base.metadata`；0003 显式导入 `SharedBase` 即可，不改 `env.py` 的 `target_metadata`（autogenerate 不覆盖 shared；后续 shared 迁移手写）。`env.py` 的 `_schema()` 仅创建 `settings.db_schema`；0003/0004 自行管理 `shared` schema。

### 4.5 测试（`test_shared_foundation.py` 与 `test_infra.py`）

- `test_shared_foundation.py` 至少覆盖：
  1. `SharedBase.metadata.tables` 包含 12 张表；关键唯一约束名/列存在（`store.code`、`dictionary_item(type_id,code)`、`code_sequence(domain,code_type)`、`code_sequence_counter(sequence_id,scope_key)`、`file_link` 唯一、`idempotency_record` 唯一、`event_contract(event_type,schema_version)`、`inbox_event(consumer,event_id)`；`outbox_event.event_id/idempotency_key` 唯一）。
  2. `init_db()`/`reset_db()` 在 SQLite 建表并 seed；重复调用 seed 不增加行数（幂等）；断言字典类型 6 个、币种含 USD/CNY、编号定义 7 条。
  3. 插入/查询最小样例可完成：`Store`、`DictionaryItem`、`CodeSequence`+`CodeSequenceCounter`、`FileObject`+`FileLink`、`OutboxEvent`/`InboxEvent`、`AuditLog`；约束违背（如 `file_object` 同时 `is_shared=true` 与 `store_id` 非空、`inbox_event` 重复 `(consumer,event_id)`）抛 `IntegrityError`。
  4. `settings.shared_db_schema` 默认在 SQLite 为 None（测试进程环境）。
- `test_infra.py` 更新：
  - `test_alembic_ini_and_migrations_exist`：加载 `0003_shared_baseline.py`、`0004_shared_rls.py`，断言 revision/down_revision 链（0002→0003→0004）；断言 `SharedBase.metadata` 含共享表；保留原商品域断言。
  - `test_alembic_upgrade_sqlite`：head 断言改为 `0004_shared_rls`；断言 SQLite 表集合包含共享表（`store`、`outbox_event`、`audit_log` 等）与商品域表、`alembic_version`；downgrade base 后断言共享表也不存在；升级后断言 seed 数据存在（如 `dictionary_type` 至少 6 行）。
  - `test_rls_sql_contains_policies`：增加对 0004 源文件的检查（`ENABLE ROW LEVEL SECURITY`、`app.site_scope`、`app.domain`、6 张表名、`outbox_event`/`inbox_event` 策略）；保留原商品域测试。
  - 迁移加载用 `importlib` 模式参考现有 helper。
- 现有商品域测试（`test_product_flow.py`、`test_agent*.py`、`test_outbox_celery.py`、`test_langgraph.py`）必须继续全绿；`reset_db()` 变慢可接受。

## 5. 验收标准

- `cd backend && uv run python -m compileall -q app tests alembic` 通过。
- `cd backend && uv run pytest -q` 全绿（新增 foundation 测试 + 更新后的 infra + 原商品域测试）。
- `SharedBase.metadata` 含 12 张表，字段/约束与 `../../data-model-design.md` §3 一致（差异仅：`audit_log` 非分区、`String(36)` ID、RLS SQL 文本数组、`storage_provider` 可 `local`，均已在本计划 §4.4 声明）。
- Alembic SQLite `upgrade head`（到 `0004_shared_rls`）与 `downgrade base` 通过；PG 分支仅做 SQL 源检查（无 PG 环境）。
- 所有新建目录有 README（`backend/app/shared/README.md`）。

## 6. 风险与后续

| 风险 | 处置 |
|---|---|
| `test_infra.py` 原断言 head=`0002_product_rls` 会失败 | T0.7 同步更新断言并保留商品域断言；阶段 04 再加 0005 时再次更新 head |
| SQLAlchemy 部分唯一索引在 SQLite/PG 语法差异 | 使用 `postgresql_where`/`sqlite_where` 双条件；简化约束优先在服务层校验 |
| `init_db()` 与 Alembic 重复建表/seed | `create_all` 幂等；seed 幂等；迁移只用于 Alembic 路径，测试 `reset_db` 走 create_all + seed，两条路径结果一致（列/表名一致） |
| 两个 DeclarativeBase 的 metadata 混淆 | 共享模型只继承 `SharedBase`；商品域 `Base.metadata` 不导入 shared 模型；`alembic/env.py` 的 `target_metadata` 仍为 `Base.metadata` |
| 真实 PostgreSQL RLS 未实跑 | 与商品域一致先做 SQL 源检查；在阶段 05 限制/后续任务中登记；生产前需 PG 集成测试 |
| PostgreSQL 数据库角色/GRANT（`app_domain`/`shared_worker`/`analytics_ro`、BYPASSRLS）未在迁移中创建 | 迁移仅创建 RLS 策略；角色与 GRANT 由生产部署脚本/DBA 配置；在阶段 05 限制中明确记录，测试环境不验证 |
| `audit_log` 分区未实现 | 初始普通表 + 索引；设计文档目标月分区在生产优化另立任务（阶段 05 文档注明） |
| seed 数据与商品域现有编号风格不一致 | seed 只定义共享定义表，不改商品域现有 `next_code` 码；商品域接入 shared 编号留待后续计划 |

## 7. 下一步

- 阶段 01：实现共享内核（权限/RLS 上下文、审计、幂等、编号、Outbox 写入、编号/审计 API），可直接使用本阶段的 `SharedBase` 模型与 `seed_shared_defaults`。
