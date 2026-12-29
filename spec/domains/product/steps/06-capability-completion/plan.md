# 步骤 06 子计划：按实现方案补齐基础设施能力

## 1. 目标

在已完成的商品域 MVP（步骤 00–04 + LangGraph）基础上，补齐 `implementation-design.md` / `agent-api-design.md` 中的关键生产能力边界，保持现有 SQLite/内联测试全绿。

## 2. 补齐内容（依据）

| 能力 | 实现方案依据 | 产出 |
|---|---|---|
| Agent 运行时 API/SSE/恢复/取消 | `agent-api-design.md` §3.2/3.3、`implementation-design.md` §4.7 | `app/api/agent.py`：internal direct run、run 查询、resume/cancel、SSE events |
| LangGraph 主图/子图/interrupt | `implementation-design.md` §4.5/4.7 | `app/agent/graph.py`（已在上一步完成，状态持久化/恢复） |
| Outbox 分发 + Celery 队列/Worker | `implementation-design.md` §3.4.6/3.5、ADR-003/013 | `app/events/outbox.py`、`app/workers/{celery_app,tasks}.py`、`enqueue_process` |
| Alembic 迁移 + PostgreSQL RLS + Postgres Checkpointer | `implementation-design.md` §3.2/3.3、D1/D5 | `backend/alembic/*`、`0002_product_rls.py`、`app/agent/checkpoint.py` |
| 异步任务派发开关 | `implementation-design.md` D4/§3.5 | `INLINE_TASKS=true` 仍走 BackgroundTasks；false 走 Celery `apply_async` |

## 3. 验收

- `cd backend && uv run pytest -q` 全绿（当前 **48 passed**）与 `compileall app tests alembic` 通过。
- Agent API：`/api/v1/agent/internal/runs`、`/runs/{run_id}`、`/actions/resume|cancel`、`/events` SSE 可用。
- Outbox：内部事件按 Celery 队列路由/派发，外部事件可配置 `OUTBOX_PUBLISH_URL` 投递；失败不标 published。
- Alembic：SQLite `upgrade head`/`downgrade base` 验证通过；PostgreSQL 迁移包含 RLS 策略（本地无 PG 未实跑）。
- 切换 Celery：`INLINE_TASKS=false` 时 crawl/media/listing 通过 `enqueue_process` 提交到对应队列。

## 4. 尚未补齐（后续）

- 真实 Keycloak OIDC、真实 PlatformGateway HTTP、Shopify/ComfyUI/Sandbox/真实 LiteLLM 适配器。
- PostgreSQL 实库 RLS 集成测试（需 PostgreSQL 环境）与 Alembic autogenerate 显式迁移。
- SSE 的实时推送/断线补发（当前为运行状态快照流）。
- 步骤 05 前端真实 API 接入。
