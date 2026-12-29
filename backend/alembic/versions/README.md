# backend/alembic/versions

Alembic 数据库迁移脚本目录，按时间顺序存放版本文件。

## 文件

- `README.md`：本目录说明
- `0001_initial_product.py`：基线迁移：创建产品域全部 ORM 表（降级时删除）
- `0002_product_rls.py`：PostgreSQL 站点级 RLS 策略迁移（SQLite 等方言跳过）

新增迁移请在 `backend/` 下执行：

```bash
uv run alembic revision --autogenerate -m "describe change"
```
