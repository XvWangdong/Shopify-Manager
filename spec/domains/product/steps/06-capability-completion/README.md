# steps/06-capability-completion

本文件夹为产品域步骤 06（实现方案能力补齐与基础设施落地）的子计划、任务清单与状态记录。当前状态：**核心能力已完成（T6.9 SSE Last-Event-ID 已补齐；T6.7 真实 PostgreSQL RLS 与 T6.8 真实外部适配器保留）**。

## 文件

- `README.md`：本步骤说明
- `plan.md`：步骤 06 子计划
- `tasks.md`：步骤 06 任务清单（可多子代理并行 + 主协调者整合）
- `status.md`：当前步骤状态与完成记录

## 范围

补齐后端基础设施能力：Agent API 与 SSE 事件流、Outbox 事件分发、Celery Worker 与任务路由、Alembic 迁移与 PostgreSQL RLS、PostgreSQL Checkpointer，以及对应基础设施测试。

## 参考

- 上级说明：`../README.md`、`../status.md`
- 实现方案：`../../implementation-design.md`
- 基础设施说明：`../../../../backend/README.md`、`../../../../backend/alembic/README.md`、`../../../../backend/app/workers/README.md`
