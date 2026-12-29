# 步骤 00 子任务：T0-FOUNDATION-MODELS

> 子计划：`./plan.md`；上级：`../README.md`；状态：`../status.md`
> 文件所有权：仅创建/修改本任务列出的共享基础文件；不写 services/api/adapters、不改商品域业务代码与业务表语义。

## 任务清单

- [x] **T0.1 工程骨架与配置**
  - 文件：`backend/app/shared/__init__.py`、`backend/app/shared/README.md`、`backend/app/config.py`
  - 创建 `app/shared` 包与 README（说明模块作用、文件/后续子目录职责）；`config.py` 增加 `shared_db_schema: str | None`（env `SHARED_DB_SCHEMA`；未设置且 `database_url` 以 `postgres` 开头时默认 `"shared"`，否则 `None`）；保持现有字段默认值不变。
  - 验证：`python -c "from app.config import settings; print(settings.shared_db_schema)"` 在 SQLite 环境输出 `None`。

- [x] **T0.2 SharedBase 与 12 张 ORM 表**
  - 文件：`backend/app/shared/models.py`
  - 定义 `SharedBase(DeclarativeBase)`（`metadata = MetaData(schema=settings.shared_db_schema)`）与 12 个模型/表：`Store`(store)、`DictionaryType`(dictionary_type)、`DictionaryItem`(dictionary_item)、`CodeSequence`(code_sequence)、`CodeSequenceCounter`(code_sequence_counter)、`FileObject`(file_object)、`FileLink`(file_link)、`IdempotencyRecord`(idempotency_record)、`EventContract`(event_contract)、`OutboxEvent`(outbox_event)、`InboxEvent`(inbox_event)、`AuditLog`(audit_log)。
  - 字段、类型、约束、索引、枚举值严格按 `plan.md` §4.1–§4.2 与 `../../data-model-design.md` §3；ID 用 `String(36)`、JSON 用 `app.database.JSONType`、时间用 `DateTime(timezone=True)`、`outbox_event.id`/`inbox_event.id`/`audit_log.id` 用 `BigInteger().with_variant(Integer, "sqlite")` 自增 PK；内部 FK 仅 `dictionary_item.type_id`、`file_link.file_id`、`code_sequence_counter.sequence_id`；其余 `store_id`/`uploaded_by` 不建跨 schema FK。
  - 约束复核点：`Store.code` 唯一、`Store.primary_domain` 部分唯一（`postgresql_where` + `sqlite_where`）、`FileObject` `(is_shared, store_id)` CHECK、`FileObject(bucket, object_key)` 唯一、`DictionaryItem(type_id,code)` 唯一、`CodeSequence(domain,code_type)` 唯一、`CodeSequenceCounter(sequence_id,scope_key)` 唯一、`IdempotencyRecord(operation,actor_key,idempotency_key)` 唯一、`EventContract(event_type,schema_version)` 唯一、`OutboxEvent.event_id`/`idempotency_key` 唯一、`InboxEvent(consumer,event_id)` 唯一、`AuditLog` 普通表（非分区）。
  - 验证：可在 SQLite `SharedBase.metadata.create_all` 建出全部 12 张表。

- [x] **T0.3 种子数据模块**
  - 文件：`backend/app/shared/seed.py`
  - 实现 `seed_shared_defaults(conn) -> None`（SQLAlchemy `Connection`，幂等）：按 `plan.md` §4.3 写入 6 个字典类型、最小字典项集合（currency/country/timezone/unit/platform/carrier）、7 条 `code_sequence` 定义（product candidate/dd/spu/crawl_task、trade order/purchase_order、platform approval）及其 `none` 策略初始计数行（next_value 见 plan §4.3），使用自然键查重（类型 `code`、项 `(type_id,code)`、序列 `(domain,code_type)`、计数 `(sequence_id,scope_key)`）；重复调用不新增行、不覆盖已有业务修改。
  - 验证：连续调用两次后行数不变；返回 `None`，不自行 commit（由调用方事务控制）。

- [x] **T0.4 数据库初始化与测试夹具集成**
  - 文件：`backend/app/database.py`、`backend/tests/conftest.py`
  - `app/database.py`：`init_db()`/`reset_db()` 同时导入/处理 `app.models` 与 `app.shared.models`；PostgreSQL 下确保两个 schema 存在（schema 名用 `^[A-Za-z_][A-Za-z0-9_]*$` 校验，防注入）；`create_all` 后调用 `seed_shared_defaults`（使用 `with engine.begin() as conn`）；`reset_db()` 先 drop shared 再 drop 商品域（或依赖排序），再重建并 seed；SQLite 下不尝试创建 schema。
  - `backend/tests/conftest.py`：在 import app 前 `os.environ.pop("SHARED_DB_SCHEMA", None)`，确保 SQLite 测试 `shared_db_schema=None`；其余现有 reset_stub 逻辑保留。
  - 验证：现有 `tests/conftest.py` 导入路径下 `reset_db()` 建出商品域 + 共享表且 seed 成功。

- [x] **T0.5 基线迁移 0003（建表 + seed）**
  - 文件：`backend/alembic/versions/0003_shared_baseline.py`、`backend/alembic/versions/README.md`
  - `revision="0003_shared_baseline"`、`down_revision="0002_product_rls"`；`upgrade()`：PG 下按 `SharedBase.metadata.schema`（或 `settings.shared_db_schema or "shared"`）`CREATE SCHEMA IF NOT EXISTS`；`SharedBase.metadata.create_all(bind=bind)`；`seed_shared_defaults(bind)`。`downgrade()`：仅 `SharedBase.metadata.drop_all(bind=bind)`，不删 `shared` schema、不影响商品域表。
  - 更新 `alembic/versions/README.md` 迁移清单（0001–0004 中本任务先写 0003/0004 条目）。
  - 验证：加载模块断言 revision/down_revision；SQLite 下 `alembic upgrade head`（配合 T0.6 后到 0004）建表成功。

- [x] **T0.6 PostgreSQL RLS 迁移 0004**
  - 文件：`backend/alembic/versions/0004_shared_rls.py`
  - `revision="0004_shared_rls"`、`down_revision="0003_shared_baseline"`；PostgreSQL-only（其他方言 return）。按 `plan.md` §4.4 对 `store`、`file_object`、`file_link`、`outbox_event`、`inbox_event`、`audit_log` 执行 `ENABLE ROW LEVEL SECURITY`，创建 `POLICY shared_tenant_isolation`（`USING`/`WITH CHECK` 按各表表达式）；`downgrade()` drop policy + disable RLS。
  - 表达式要求：`store` 用 `current_setting('app.site_scope', true) = '*' OR id = ANY(string_to_array(current_setting('app.site_scope', true), ','))`；`file_object`/`file_link`/`audit_log` 用 `store_id IS NULL OR store_id = ANY(string_to_array(current_setting('app.site_scope', true), ','))`；`outbox_event` 用 `producer = current_setting('app.domain', true)`；`inbox_event` 用 `consumer_domain = current_setting('app.domain', true)`。
  - 验证：源码包含 `ENABLE ROW LEVEL SECURITY`、`DISABLE ROW LEVEL SECURITY`、`DROP POLICY IF EXISTS`、`current_setting('app.site_scope'`、`current_setting('app.domain'` 及 6 张表名；SQLite 下线上升级不执行 PG SQL。

- [x] **T0.7 基础测试与 Alembic 回归**
  - 文件：`backend/tests/test_shared_foundation.py`（新建）、`backend/tests/test_infra.py`（修改）
  - 按 `plan.md` §4.5 编写测试：12 表/唯一约束、`init_db`/`reset_db`/seed 幂等/最小 CRUD、约束违背 `IntegrityError`；更新 `test_infra.py` head=`0004_shared_rls`、迁移文件加载、SQLite 建表/降级断言、0004 RLS 源检查；保留商品域断言（`baseline.down_revision is None`、`rls.revision/down_revision` 链等）。
  - 验证：`cd backend && uv run pytest -q tests/test_shared_foundation.py tests/test_infra.py -q` 通过。

- [x] **T0.8 文档与编译验证**
  - 文件：`backend/app/shared/README.md`（补全文件职责与设计文档映射）、`backend/alembic/versions/README.md`（迁移说明）
  - 验证：`cd backend && uv run python -m compileall -q app tests alembic` 通过；`cd backend && uv run pytest -q` 全绿；`backend/app/shared/README.md` 存在且列出当前文件作用。

## 接口契约（阶段 01+ 依赖）

- `from app.shared.models import SharedBase, Store, DictionaryType, DictionaryItem, CodeSequence, CodeSequenceCounter, FileObject, FileLink, IdempotencyRecord, EventContract, OutboxEvent, InboxEvent, AuditLog`
- `from app.shared.seed import seed_shared_defaults`（参数为 SQLAlchemy `Connection`；幂等；不自行 commit）
- `settings.shared_db_schema: str | None`（SQLite 测试为 `None`，PG 默认 `"shared"`）
- 数据库初始化：`app.database.init_db/reset_db` 已包含共享表与 seed

## 完成定义

- 上述 8 个任务复选框全部勾选；
- `cd backend && uv run pytest -q` 全绿且 `compileall app tests alembic` 通过；
- Alembic SQLite `upgrade head`/`downgrade base` 通过（head=`0004_shared_rls`）；
- 所有新建目录有 README；`../status.md` 与阶段 00 进度更新。
