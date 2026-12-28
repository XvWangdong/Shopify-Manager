# backend

Shopify 管理后台（产品域）后端：基于 Python 3.12、FastAPI、Pydantic v2、SQLAlchemy 2，使用 `uv` 管理依赖。本地默认使用 SQLite，生产目标为 PostgreSQL。

## 本地启动

```powershell
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 8000
uv run pytest -q
```

- 健康检查：`GET /healthz` 返回 `{"status":"ok","service":"product"}`
- 产品域 API 前缀：`/api/v1/product`
- 开发用平台审批 API 前缀：`/api/v1/platform/approvals`（内存 stub）
- Agent API 前缀：`/api/v1/agent`（发起运行、查询、恢复、取消、SSE 事件）
- 统一响应信封：`{code, message, data, request_id, trace_id}`；校验失败返回 `400 VALIDATION_ERROR`
- 数据库迁移：`uv run alembic upgrade head`（目录说明见 `alembic/README.md`）

## 开发鉴权 Header

本地默认 `DEV_AUTH=true`，不校验真实 JWT，可用 Header 模拟身份：

| Header | 说明 |
|---|---|
| `X-User-Id` | 用户 ID，缺省为内置管理员 `00000000-0000-0000-0000-000000000001` |
| `X-Roles` | 角色列表，逗号分隔，默认 `admin`（全部权限） |
| `X-Permissions` | 直接指定权限列表，逗号分隔，会跟角色权限合并 |
| `X-Site-Ids` | 可访问站点列表，逗号分隔；缺省不限，填 `other-store` 可测试跨站点拦截 |
| `X-Actor-Source` | `user` / `agent` / `system`；`agent` 来源的高风险写操作需要人工确认 |
| `Idempotency-Key` | 写接口幂等键（`POST /listings/publish` 必填，抓取/素材生成/发布建议携带） |
| `X-Request-Id` | 可选请求 ID，响应头会回写 `X-Request-Id` 与 `X-API-Version: 1` |

## 目录与文件

- `app/`：应用代码（入口、配置、数据库、鉴权、模型、路由、服务、适配器、Agent、工具、事件、Worker），详见 `app/README.md`
- `alembic/`：数据库迁移脚本与说明，详见 `alembic/README.md`；根目录 `alembic.ini` 为 Alembic 配置
- `tests/`：pytest 单元/集成/Agent/基础设施测试，详见 `tests/README.md`
- `pyproject.toml`：依赖与 pytest 配置（FastAPI、SQLAlchemy、LangGraph、Celery、Alembic 等）
- `uv.lock`：依赖版本锁定文件
- `.gitignore`：忽略虚拟环境、缓存、SQLite 数据库文件、`.env`
- `product.db`：本地运行生成的 SQLite 数据库（不提交）

## 常用环境变量

| 变量 | 默认值 | 作用 |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./product.db` | 数据库连接串，可指向 PostgreSQL |
| `PRODUCT_DB_SCHEMA` | 空 | PostgreSQL 下使用的 schema（产品域为 `product`） |
| `INLINE_TASKS` | `true` | 是否同步/本地执行后台任务（配合 `CELERY_TASK_ALWAYS_EAGER`） |
| `DEV_AUTH` | `true` | 开发模式 Header 鉴权；关闭后需真实认证上下文 |
| `LLM_STUB` | `true` | 是否使用 LLM 模拟输出 |
| `CRAWLER_TIMEOUT_S` | `10` | 抓取请求超时秒数 |
| `OUTBOX_PUBLISH_URL` | 空 | 外部事件投递地址；为空时外部事件本地 no-op |
| `CELERY_BROKER_URL` / `RABBITMQ_URL` | 空（回退 `memory://`） | Celery broker 地址 |
| `CELERY_RESULT_BACKEND` | 空（回退 `cache+memory://`） | Celery 结果后端 |
| `CELERY_TASK_ALWAYS_EAGER` | 空 | 设为 true 时 Celery 任务本地同步执行 |
| `LANGGRAPH_POSTGRES_CHECKPOINTER` | `false` | 是否使用 PostgreSQL 存 LangGraph 检查点，否则用内存 |
| `LANGGRAPH_CHECKPOINTER_SCHEMA` | 空 | PostgreSQL Checkpointer 使用的 schema |

## 当前简化实现（stub 与边界）

- 默认 `DATABASE_URL=sqlite:///./product.db`；测试在 `tests/conftest.py` 里改为临时 SQLite 并在每个用例前重置
- `platform_stub`（`app/adapters/platform.py`）为内存实现：审批单、发布记录、模拟 Shopify 发布/下架成功或失败
- `agent_runtime_stub`（`app/adapters/agent_runtime.py`）同步执行 LangGraph 主图并记录运行状态
- 抓取数据源 `meta_ad_library` / `sellersprite`：对应 MCP 服务配置就绪时优先走真实 MCP（Meta `ads_library_search`、卖家精灵 `product_research`/`asin.detail|asin.list`）；未配置 key 时回退固定 demo 数据；`single_url` 发真实 HTTP 请求并做 SSRF 校验
- 已提供 Alembic 迁移与 PostgreSQL RLS 策略脚本，但本地 SQLite 不启用 RLS，业务层仍用 `ensure_site_access` 做站点隔离
- Outbox 事件可由 `app/events/outbox.py` 分发，内部事件转 Celery 任务，本地默认 eager 同步执行

## MCP 接入（key 后续配置到环境变量）

- 配置模板：`backend/.env.example`；复制为 `.env` 或直接设置环境变量，**不要提交真实 key**。
- MCP 服务预设：
  - 卖家精灵：`MCP_SELLERSPRITE_URL`（默认 `https://mcp.sellersprite.com/v2/mcp`）+ `MCP_SELLERSPRITE_SECRET_KEY`（Header `secret-key`）
  - Meta Ads：`MCP_META_ADS_URL`（默认 `https://mcp.facebook.com/ads`）+ `MCP_META_ADS_TOKEN`（Bearer）
  - Firecrawl / Keepa / Apify / Shopify Dev：见 `.env.example`（默认关闭或需 key）
  - 自定义服务：`MCP_SERVERS_JSON`（JSON 对象/数组，支持 `${ENV_VAR}` 占位符与 `required_env`）
- 客户端：`app/adapters/mcp/client.py`（官方 `mcp` SDK；支持 `streamable_http` / `sse` / `stdio`，超时、错误码与密钥脱敏）；配置：`app/adapters/mcp/config.py`。
- 管理 API（需 dev Header 鉴权）：
  - `GET /api/v1/mcp/servers`：查看 MCP 服务状态（`configured`/`missing_env`，不返回密钥）
  - `POST /api/v1/mcp/servers/reload`：重新加载环境变量配置
  - `GET /api/v1/mcp/servers/{name}/tools`：列出工具及风险分级（读操作 R0 自动；写/控制类 R3 不自动）
  - `POST /api/v1/mcp/servers/{name}/tools/{tool}/invoke`：调用工具（写工具被拒绝，需人工确认/审批链路）
- Agent Tool Gateway：`app/tools/mcp_tools.py` 支持 `mcp.{server}.{tool}` 动态工具名（`invoke_tool` 自动回退到 MCP 工具），按名称/描述做 R0/R3 风险分类。
- 未配置 key 时 `configured=false`，商品域选品抓取回退本地 demo 适配器，现有测试无需真实外网即可运行。
