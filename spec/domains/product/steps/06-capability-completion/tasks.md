# 步骤 06 子任务：T6-CAPABILITY-COMPLETION

> 执行：F-Agent-API、F-Workers、F-Infra 子代理并行 + 主协调者接线；状态文件：`./status.md`

## 子任务清单

- [x] **T6.1 Agent API + SSE**：`app/api/agent.py` + main 挂载；`POST /api/v1/agent/internal/runs`、`GET /runs/{run_id}`、`POST /actions/resume|cancel`、`GET /events`；`AgentRuntimeStub.cancel_run`；测试 `tests/test_agent_api.py`。
- [x] **T6.2 Outbox + Celery Workers**：`app/events/outbox.py`（`dispatch_pending_events`、`publish_event`）；`app/workers/celery_app.py`（队列路由/eager 配置）；`app/workers/tasks.py`（crawl/media/listing/outbox 任务、`dispatch_internal_task`、`enqueue_process`）；测试 `tests/test_outbox_celery.py`。
- [x] **T6.3 异步任务派发接线**：`api/{crawl,media,listing,dev_platform}.py` 改用 `enqueue_process`；`INLINE_TASKS=true` 保持 BackgroundTasks 行为，false 使用 Celery `apply_async`。
- [x] **T6.4 Alembic + RLS**：`alembic.ini`、`alembic/env.py`、`0001_initial_product.py`、`0002_product_rls.py`；SQLite upgrade/downgrade 验证。
- [x] **T6.5 Postgres Checkpointer 工厂**：`app/agent/checkpoint.py`、`config.py` 新字段、`graph.py` 接入；默认 SQLite 返回 InMemorySaver，Postgres 配置时懒加载 `PostgresSaver`。
- [x] **T6.6 基础设施测试**：`tests/test_infra.py`；全量 `uv run pytest -q` 48 passed，compileall 通过。
- [x] **T6.10 MCP 客户端/配置管理**：`app/adapters/mcp/{config,client}.py`；官方 `mcp` SDK 支持 `streamable_http`（自定义 Header：卖家精灵 `secret-key`、Meta/Others Bearer）、`sse`、`stdio`；环境变量加载（卖家精灵/Meta Ads/Firecrawl/Keepa/Apify/Shopify Dev + `MCP_SERVERS_JSON` 自定义，缺失 key 标记 `configured=false`，状态不泄漏密钥）；`app/adapters/mcp/README.md`、`.env.example`。
- [x] **T6.11 MCP Tool Gateway 与 API**：`app/tools/mcp_tools.py`（MCP 工具分类：读工具 R0 自动、写/控制工具 R3 永不自动；`mcp.{server}.{tool}` 动态工具名；`invoke_tool` 支持 MCP 回退）；`app/api/mcp.py`（`/api/v1/mcp/servers`、`/servers/reload`、`/servers/{name}/tools`、`/servers/{name}/tools/{tool}/invoke`，写工具拒绝自动调用）；main 挂载。
- [x] **T6.12 选品抓取接入 MCP**：`app/adapters/crawl.py` 中 `meta_ad_library` / `sellersprite` 在对应 MCP 配置就绪时优先走真实 MCP（`ads_library_search`、`product_research` / `asin.detail|asin.list`），按工具 schema 过滤参数并解析结构化结果为 `FetchedItem`；未配置 key 时保留本地 demo 回退；空结果不误判/不替换 demo。
- [x] **T6.13 MCP 测试**：`tests/test_mcp.py`（配置/密钥脱敏/策略分类/Manager/API/抓取适配器/真实 stdio MCP server 协议 list+call）；全量 `uv run pytest -q` 54 passed。

- [x] **T6.9 SSE Last-Event-ID 补发**：`app/api/agent.py` SSE 帧增加递增 `id` 与 `Last-Event-ID` Header / `last_event_id` 查询参数过滤，仅补发更新时间之后的事件；测试 `tests/test_agent_api.py`（`test_agent_api_sse_last_event_id_replays_only_newer_frames`）。

## 后续任务（未完成，保留）

- [ ] T6.7 真实 PostgreSQL 实库执行 Alembic + RLS 集成测试（需 PG 环境）。
- [ ] T6.8 真实 Keycloak/PlatformGateway/Shopify/ComfyUI/Sandbox/LiteLLM 适配器接入。
