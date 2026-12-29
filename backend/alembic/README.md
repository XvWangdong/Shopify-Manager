# backend/alembic

数据库迁移目录（Alembic）：同时支持 SQLite 与 PostgreSQL。应用模型集中在 `app/models/__init__.py`，元数据来自 `app.database.Base.metadata`。

## 文件

- `README.md`：本目录说明
- `env.py`：迁移运行入口：导入 `app.models` 注册全部表、设置 `target_metadata = Base.metadata`，支持 offline/online 模式，并在 PostgreSQL 下按 `PRODUCT_DB_SCHEMA` 自动建 schema、设置 `version_table_schema`
- `script.py.mako`：`alembic revision` 生成迁移脚本时使用的标准模板

## 子目录

- `versions/`：迁移脚本
  - `0001_initial_product.py`：基线迁移，使用 `Base.metadata.create_all` 创建全部业务表，降级时 `drop_all`（不删 `alembic_version`）
  - `0002_product_rls.py`：仅 PostgreSQL 生效：为带 `store_id` 的站点化表启用 RLS 并创建 `tenant_isolation` 策略，按事务内设置的逗号分隔字符串 `app.site_scope` 判断可访问站点；SQLite 等方言自动跳过

相关配置在上级目录 `backend/alembic.ini`：`script_location = alembic`、`prepend_sys_path = .`；`sqlalchemy.url` 留空时依次读取 `DATABASE_URL`、`app.config.settings.database_url`。

## 常用命令（在 `backend/` 下）

```bash
uv run alembic upgrade head
uv run alembic downgrade base
uv run alembic revision --autogenerate -m "describe change"
```

PostgreSQL 租户作用域示例：`SET LOCAL app.site_scope = 'store-s01,store-s02';`。当前模型的 `store_id` 为 `String(36)`（varchar），策略使用 `string_to_array(current_setting('app.site_scope', true), ',')` 比较；若改为 UUID 类型需同步调整策略表达式。
