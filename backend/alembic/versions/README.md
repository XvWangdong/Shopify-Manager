# backend/alembic/versions

Alembic 数据库迁移脚本目录，按时间顺序存放版本文件。

## 文件

- `README.md`：本目录说明
- `0001_initial_product.py`：基线迁移：创建产品域全部 ORM 表（降级时删除）
- `0002_product_rls.py`：PostgreSQL 站点级 RLS 策略迁移（SQLite 等方言跳过）
- `0003_shared_baseline.py`：共享底座 `shared` 基线：12 张表 + 系统字典/编号序列 seed（SQLite/PG 兼容）
- `0004_shared_rls.py`：共享底座 PostgreSQL RLS 策略迁移（`store/file_object/file_link/outbox_event/inbox_event/audit_log`；SQLite 跳过）
- `0005_shared_event_contracts_seed.py`：幂等 seed 5 条 `shared.*` active 事件契约（降级时删除）
- `0006_widen_product_columns.py`（revision `0006_widen_product_columns`）：PostgreSQL 加宽商品域字段：`crawl_template/crawl_task.dedupe_scope` → VARCHAR(32)，`listing.status/previous_status` 与 `listing_publish_record.status` → VARCHAR(24)（SQLite 跳过）

新增迁移请在 `backend/` 下执行：

```bash
uv run alembic revision --autogenerate -m "describe change"
```
