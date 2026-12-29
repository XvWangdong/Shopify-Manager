# 步骤 06 开发状态与进度

- **步骤**：06-capability-completion（按实现方案补齐能力）
- **当前状态**：已完成（本地可验证部分）
- **进度**：100%（本地能力）；真实外部依赖集成留待后续
- **负责人/子代理**：F-Agent-API / F-Workers / F-Infra + 主协调者
- **最近更新**：2026-12-29

## 任务进度

| 任务 | 状态 | 备注 |
|---|---|---|
| T6.1 Agent API + SSE | 已完成 | `app/api/agent.py`；4 个新测试 |
| T6.2 Outbox + Celery Workers | 已完成 | `app/events/outbox.py`、`app/workers/*`；测试 |
| T6.3 异步任务派发接线 | 已完成 | `enqueue_process`；INLINE/Celery 开关 |
| T6.4 Alembic + RLS | 已完成 | 0001/0002 迁移；SQLite upgrade/downgrade 验证 |
| T6.5 Postgres Checkpointer | 已完成 | `app/agent/checkpoint.py`；默认 InMemorySaver，PG 可配置 |
| T6.6 基础设施测试 | 已完成 | `tests/test_infra.py`；全量 48 passed |
| T6.10 MCP 客户端/配置 | 已完成 | `app/adapters/mcp/*`；官方 mcp SDK；env/`MCP_SERVERS_JSON`；密钥脱敏 |
| T6.11 MCP Tool Gateway/API | 已完成 | `app/tools/mcp_tools.py`、`app/api/mcp.py`；读 R0/写 R3 门禁 |
| T6.12 选品抓取接入 MCP | 已完成 | Meta Ads / 卖家精灵 MCP 优先，无 key 回退 demo |
| T6.13 MCP 测试 | 已完成 | `tests/test_mcp.py`；全部 54 passed |
| T6.9 SSE Last-Event-ID 补发 | 已完成 | `app/api/agent.py`：SSE 帧递增 `id`，支持 `Last-Event-ID` Header 与 `last_event_id` 查询参数过滤补发；`tests/test_agent_api.py` 新增用例 |
| T6.7–T6.8 真实外设集成 | 未开始 | 真实 PostgreSQL RLS、Keycloak/PlatformGateway/Shopify/ComfyUI/Sandbox/LiteLLM 适配器（需外部环境，保留） |

## 已完成产出

- Agent API/SSE：`/api/v1/agent/internal/runs`、`/runs/{run_id}`、`/actions/resume|cancel`、`/events`
- Outbox/Celery：`dispatch_pending_events`、`publish_event`、Celery 任务与队列路由、`enqueue_process`
- 数据库：Alembic 迁移 (`0001_initial_product`, `0002_product_rls`)、RLS SQL（Postgres）、Checkpointer 工厂
- 测试：`tests/test_agent_api.py`、`tests/test_outbox_celery.py`、`tests/test_infra.py`、`tests/test_mcp.py`；全套 54 passed
- MCP：`app/adapters/mcp/{config,client,README}.md`、`app/tools/mcp_tools.py`、`app/api/mcp.py`、`.env.example`、选品抓取 MCP 优先接入

## 阻塞/风险

- 本地无 PostgreSQL/RabbitMQ/Keycloak/ComfyUI/S3，相关能力仅完成代码与静态/SQLite 验证，真实集成测试待环境就绪。
- RLS 策略按模型 `store_id varchar` 使用 `string_to_array(current_setting('app.site_scope', true), ',')`；若改 UUID 列需同步调整。

## 变更记录

- 2026-12-28：三子代理并行补齐 Agent API/SSE、Outbox/Celery、Alembic/RLS/Checkpointer；主协调者完成 `enqueue_process` 接线；pytest 48 passed。
- 2026-12-29：补齐 T6.9 SSE Last-Event-ID 补发（SSE 帧 id + Header/查询参数过滤）；后端全量 `uv run pytest -q` = 88 passed, 2 skipped（PG 集成用例默认跳过）。
