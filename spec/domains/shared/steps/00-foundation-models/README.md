# steps/00-foundation-models

本文件夹为全域共享底座开发步骤 00（工程骨架、`shared` 数据模型与迁移基线）的计划与任务。当前状态：**已完成（100%）**。

## 文件

- `README.md`：本步骤说明
- `plan.md`：本步骤子计划（目标、依据、交付物、关键决策、验收、风险）
- `tasks.md`：本步骤任务清单（T0.1–T0.8）

## 范围

- 创建 `backend/app/shared/` 包骨架与配置项（`SHARED_DB_SCHEMA`）
- 定义 `SharedBase` 与 12 张共享底座 ORM 表（表名、字段、约束、索引、枚举值与 `../../data-model-design.md` 对齐）
- 幂等种子数据模块 `seed_shared_defaults(conn)`（系统字典、编号序列定义）
- 接入 `app/database.py` 的 `init_db()/reset_db()` 与 `tests/conftest.py`
- Alembic 基线迁移 `0003_shared_baseline`（建表 + seed）与 PostgreSQL RLS 迁移 `0004_shared_rls`
- 基础测试 `test_shared_foundation.py`、更新 `test_infra.py` 的 Alembic head/表断言

## 不包含

- HTTP API、业务服务、存储适配、Relay、Inbox 消费（分别在步骤 01–04）
- 事件契约 seed（步骤 04 通过迁移 0005 追加）
- 修改商品域业务表/服务语义
- 前端接入

## 参考

- 上级说明：`../README.md`、`../status.md`
- 共享底座数据模型：`../../data-model-design.md`
- 共享底座 API 设计：`../../api-design.md`
- 全局约定：`../../../../data-model-conventions.md`、`../../../../api-conventions.md`
- 现有数据库/迁移/测试实现：`backend/app/database.py`、`backend/alembic/versions/0001_initial_product.py`、`0002_product_rls.py`、`backend/tests/test_infra.py`
