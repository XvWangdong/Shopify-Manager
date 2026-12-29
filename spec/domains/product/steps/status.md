# 商品域开发总进度

> 更新时间：2026-12-29
> 当前状态：步骤 00–06 本地可验证能力已全部完成：后端代码、Agent 工具、LangGraph、Agent API/SSE（含 Last-Event-ID 补发）、Outbox/Celery、Alembic/RLS/Checkpointer、MCP 客户端/Tool Gateway/选品抓取接入、商品域前端接入真实 API 已落地；后端 `uv run pytest -q` = 89 passed, 2 skipped（PG 集成用例需环境）；前端 `npm run typecheck`、`npm test`（11 passed）、`npm run build` 通过；仅 T6.7 真实 PostgreSQL 实库集成与 T6.8 真实外部依赖（Keycloak/Shopify/ComfyUI/Sandbox/LiteLLM）需外部环境联调。
> 说明：每个步骤的详细状态见对应目录 `status.md`；本文件由主协调者在每个步骤完成后更新。

| 步骤 | 子代理 | 状态 | 进度 | 开始时间 | 完成时间 | 备注 |
|---|---|---|---|---:|---|---|
| 00-foundation | 主协调者（F-Foundation 被中断后补齐） | 已完成 | 100% | 2026-12-28 | 2026-12-28 | 基础层/模型（`app/models/__init__.py`）/schemas/README；uv sync、建表、compileall 通过 |
| 01-selection-dd-catalog | F-SelectionDD | 已完成 | 100% | 2026-12-28 | 2026-12-28 | F1/F2/F3 服务/抓取适配器/API；compileall 通过 |
| 02-content-media-listing | F-ContentMedia | 已完成 | 100% | 2026-12-28 | 2026-12-28 | F4/F5 服务/LLM&Platform stub/API（含 dev approvals）；compileall + 冒烟通过 |
| 03-agent-tools | F-Agent + 主协调者补 LangGraph | 已完成 | 100% | 2026-12-28 | 2026-12-28 | 33 工具规格与 handlers、AgentCard/路由、真实 LangGraph 主图+5 子图+InMemorySaver+interrupt/resume、AgentRuntimeStub 接入 graph + resume_run；compileall 通过 |
| 04-integration-tests | F-Integration | 已完成 | 100% | 2026-12-28 | 2026-12-28 | `app/main.py` + conftest/calc/flow/agent 测试；`uv run pytest -q` 25 passed；README 补全 |
| 05-frontend-wiring | 主协调者 | 已完成 | 100% | 2026-12-29 | 2026-12-29 | 新增 `frontend/src/api/product.ts` 与 `pages/product/*` 真实 API 页面（抓取/候选/尽调/商品库/详情页/素材/上架）；typecheck/test/build 通过 |
| 06-capability-completion | F-Agent-API / F-Workers / F-Infra + 主协调者 | 已完成（本地） | 100% | 2026-12-28 | 2026-12-29 | Agent API/SSE（含 T6.9 Last-Event-ID 补发）、Outbox/Celery、Alembic/RLS/Postgres Checkpointer、MCP 客户端/Tool Gateway/选品抓取接入、`enqueue_process` 接线；pytest 89 passed, 2 skipped |

## 验证结果

- `cd backend && uv run pytest -q` → **89 passed, 2 skipped**（跳过的 2 项为需 `SHARED_PG_TEST_URL` 的共享底座 PostgreSQL 集成测试；商品域新增 SSE Last-Event-ID 用例）
- `uv run python -m compileall -q app tests alembic` → 通过
- 后端代码目录：`backend/app/{api,services,adapters,tools,agent,models}`；测试：`backend/tests/*`
- 前端：`cd frontend && npm run typecheck` 通过；`npm test` = 2 文件 11 passed；`npm run build` 通过（仅 chunk 体积提示）
- 前端代码目录：`frontend/src/api/product.ts`、`frontend/src/pages/product/*`（真实 API 接入）；测试 `frontend/src/test/product.test.tsx`

## 当前阻塞/风险

- 首版使用 SQLite + 本地内存 stub（platform、agent runtime、LLM、抓取 demo）；真实 PostgreSQL RLS、Celery/Outbox 投递、ComfyUI、S3、Shopify、真实 LLM 未联调。
- 后端已提供 Alembic 迁移（`0001_initial_product`、`0002_product_rls` 及 shared 迁移），本地 SQLite 不启用 RLS。
- 步骤 05 前端已接入真实 API；`frontend/src/api/product.ts` 默认以 `/api/v1` 为 base（本地需 Vite 代理/反代到后端），真实鉴权与外部联调仍需环境。
- 步骤 06 保留 T6.7 真实 PostgreSQL 实库 RLS 集成测试、T6.8 真实 Keycloak/PlatformGateway/Shopify/ComfyUI/Sandbox/LiteLLM 适配器（需外部环境）；T6.9 SSE Last-Event-ID 已补齐。

## 更新记录

- 2026-12-28：创建步骤目录结构；记录后端清空后的初始状态（全部未开始）。
- 2026-12-28：步骤 00 foundation 完成（主协调者补齐，恢复 `models/__init__.py` 完整模型）；uv sync/建表通过。
- 2026-12-28：F-SelectionDD 完成步骤 01；F-ContentMedia 完成步骤 02；F-Agent 完成步骤 03（三代理并行执行）。
- 2026-12-28：F-Integration 完成步骤 04；`uv run pytest -q` 25 passed；compileall 通过；README 补全。
- 2026-12-28：按实现方案补齐 LangGraph：`app/agent/graph.py`（主图 + 5 子图 + InMemorySaver）、interrupt/resume、AgentRuntimeStub 接入与 `resume_run`；新增 `tests/test_langgraph.py`；pytest 29 passed。
- 2026-12-28：步骤 06 补齐能力：Agent API/SSE（`app/api/agent.py`）、Outbox+Celery（`app/events/outbox.py`、`app/workers/*`、`enqueue_process` 接线）、Alembic+RLS（`backend/alembic/*`）、Postgres Checkpointer 工厂（`app/agent/checkpoint.py`）；新增 19 项测试，pytest 48 passed，compileall 通过。
- 2026-12-29：完成步骤 05 前端接入真实 API（`frontend/src/api/product.ts`、`frontend/src/pages/product/*`、`App.tsx` 路由、`product.test.tsx`）；`npm run typecheck` 通过、`npm test` 11 passed、`npm run build` 通过。
- 2026-12-29：补齐 T6.9 SSE Last-Event-ID 补发（SSE 帧递增 `id`，支持 Header/查询参数过滤）；后端全量 pytest 89 passed, 2 skipped；compileall 通过。
