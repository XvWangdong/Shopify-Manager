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
- 共享底座 API 前缀：`/api/v1/shared`（启动数据/站点/字典/文件/审计/编号/事件契约/Outbox-Inbox；内部接口 `/api/v1/shared/internal/*`）
- 共享底座过渡别名（带 `Deprecation: true` 响应头，后续下线）：`GET /api/v1/platform/stores`、`/api/v1/platform/files/*`、`GET /api/v1/platform/audit-logs`
- Agent API 前缀：`/api/v1/agent`（发起运行、查询、恢复、取消、SSE 事件；事件带递增 `id`，支持 `Last-Event-ID` / `last_event_id` 断线补发）
- 统一响应信封：`{code, message, data, request_id, trace_id}`；校验失败返回 `400 VALIDATION_ERROR`
- 数据库迁移：`uv run alembic upgrade head`（当前 head：`0006_widen_product_columns`，目录说明见 `alembic/README.md`）

## 开发鉴权 Header

本地默认 `DEV_AUTH=true`，不校验真实 JWT，可用 Header 模拟身份：

| Header | 说明 |
|---|---|
| `X-User-Id` | 用户 ID，缺省为内置管理员 `00000000-0000-0000-0000-000000000001` |
| `X-Roles` | 角色列表，逗号分隔，默认 `admin`（全部权限） |
| `X-Permissions` | 直接指定权限列表，逗号分隔，会跟角色权限合并 |
| `X-Site-Ids` | 可访问站点列表，逗号分隔；缺省不限，填 `other-store` 可测试跨站点拦截 |
| `X-Actor-Source` | `user` / `agent` / `system`；`agent` 来源的高风险写操作需要人工确认 |
| `Idempotency-Key` | 写接口幂等键（`POST /listings/publish` 必填，抓取/素材生成/发布建议携带；共享底座站点/字典/文件/事件契约写接口及 Outbox 重试必填） |
| `X-Service-Name` / `X-Service-Token` | 共享底座内部服务接口鉴权（`/api/v1/shared/internal/*`）；`X-Service-Name` 必填，`SHARED_INTERNAL_TOKEN` 配置后需匹配 `X-Service-Token` |
| `X-Request-Id` | 可选请求 ID，响应头会回写 `X-Request-Id` 与 `X-API-Version: 1` |

## 目录与文件

- `app/`：应用代码（入口、配置、数据库、鉴权、模型、路由、服务、适配器、Agent、工具、事件、Worker），详见 `app/README.md`
- `alembic/`：数据库迁移脚本与说明，详见 `alembic/README.md`；根目录 `alembic.ini` 为 Alembic 配置
- `tests/`：pytest 单元/集成/Agent/基础设施测试，详见 `tests/README.md`
- `scripts/`：运维/初始化脚本；`seed_product_demo.py` 通过真实 API 写入商品域演示数据（幂等，可重复执行），详见 `scripts/README.md`
- `Dockerfile`：后端容器镜像（Python 3.12-slim + uv 依赖 + curl 健康检查；默认启动 uvicorn）
- `docker-entrypoint.sh`：容器入口脚本，默认先执行 `alembic upgrade head`（`RUN_MIGRATIONS=false` 可跳过）
- `.dockerignore`：Docker 构建忽略文件
- `pyproject.toml`：依赖与 pytest 配置（FastAPI、SQLAlchemy、LangGraph、Celery、Alembic 等）
- `uv.lock`：依赖版本锁定文件
- `.gitignore`：忽略虚拟环境、缓存、SQLite 数据库文件、`.env`
- `product.db`：本地运行生成的 SQLite 数据库（不提交）

Docker/CI/CD 部署方式见仓库根目录 `../DEPLOYMENT.md`。

## 常用环境变量

| 变量 | 默认值 | 作用 |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./product.db` | 数据库连接串，可指向 PostgreSQL |
| `PRODUCT_DB_SCHEMA` | 空 | PostgreSQL 下使用的 schema（产品域为 `product`） |
| `INLINE_TASKS` | `true` | 是否同步/本地执行后台任务（配合 `CELERY_TASK_ALWAYS_EAGER`） |
| `DEV_AUTH` | `true` | 开发模式 Header 鉴权；关闭后需真实认证上下文 |
| `LLM_STUB` | `true` | 是否使用 LLM 模拟输出；设为 `false` 且配置 `LLM_API_KEY` 后启用真实大模型 |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI 兼容 API 地址（也兼容 `OPENAI_BASE_URL`） |
| `LLM_API_KEY` | 空 | 大模型 API Key（也兼容 `OPENAI_API_KEY`）；未配置时单链接抓取回退启发式解析 |
| `LLM_MODEL` | `gpt-4o-mini` | 大模型名称 |
| `LLM_TIMEOUT_S` | `60` | 大模型请求超时秒数 |
| `LLM_PAGE_TEXT_LIMIT` | `12000` | 发送给大模型的页面正文最大字符数 |
| `CRAWLER_TIMEOUT_S` | `10` | 抓取请求超时秒数 |
| `OUTBOX_PUBLISH_URL` | 空 | 外部事件投递地址；为空时外部事件本地 no-op |
| `CELERY_BROKER_URL` / `RABBITMQ_URL` | 空（回退 `memory://`） | Celery broker 地址 |
| `CELERY_RESULT_BACKEND` | 空（回退 `cache+memory://`） | Celery 结果后端 |
| `CELERY_TASK_ALWAYS_EAGER` | 空 | 设为 true 时 Celery 任务本地同步执行 |
| `LANGGRAPH_POSTGRES_CHECKPOINTER` | `false` | 是否使用 PostgreSQL 存 LangGraph 检查点，否则用内存 |
| `LANGGRAPH_CHECKPOINTER_SCHEMA` | 空 | PostgreSQL Checkpointer 使用的 schema |
| `SHARED_DB_SCHEMA` | PG 默认 `shared`，SQLite 为空 | 共享底座 PostgreSQL schema；SQLite/测试不设 |
| `SHARED_STORAGE_PROVIDER` | `local` | 共享对象存储提供方：`local`、`s3`、`r2`、`minio`（后三者走 S3 兼容适配器） |
| `SHARED_STORAGE_DIR` | `./shared_storage` | 本地对象存储根目录（测试用临时目录） |
| `SHARED_STORAGE_BUCKET` | `shared` | 本地对象存储桶标识 |
| `SHARED_STORAGE_REGION` / `SHARED_STORAGE_ENDPOINT_URL` | 空 | S3 兼容存储区域与自定义端点（R2/MinIO） |
| `SHARED_STORAGE_ACCESS_KEY` / `SHARED_STORAGE_SECRET_KEY` | 空 | S3 兼容存储凭证（不提交真实值） |
| `SHARED_STORAGE_FORCE_PATH_STYLE` | `false` | MinIO/自建 S3 是否强制 path-style 寻址 |
| `SHARED_INTERNAL_TOKEN` | 空 | 共享底座内部服务接口共享令牌；非开发环境必须配置 |
| `SHARED_EVENT_BROKER_URL` | 空 | 共享 Outbox Relay 的 RabbitMQ/Kombu broker 地址；配置后优先投递到 topic exchange |
| `SHARED_EVENT_BROKER_EXCHANGE` | `shared.events` | 共享事件 topic exchange 名称 |
| `SHARED_EVENT_BROKER_ROUTING_KEY` | 空（默认事件 `event_type`） | 共享事件 routing key |
| `SHARED_EVENT_PUBLISH_URL` | 空 | 未配置 broker 时 Relay 默认 publisher 的 HTTP 地址；为空时本地 no-op |
| `SHARED_RETENTION_OUTBOX_PUBLISHED_DAYS` / `SHARED_RETENTION_OUTBOX_DEAD_DAYS` | `14` / `90` | 已发布 / 死信 Outbox 事件保留天数 |
| `SHARED_RETENTION_INBOX_DAYS` / `SHARED_RETENTION_INBOX_DEAD_DAYS` | `60` / `90` | 已处理 / 死信 Inbox 记录保留天数 |
| `SHARED_RETENTION_FILE_DELETED_DAYS` | `7` | 已删除文件对象物理清理延迟天数 |

## 当前简化实现（stub 与边界）

- 默认 `DATABASE_URL=sqlite:///./product.db`；测试在 `tests/conftest.py` 里改为临时 SQLite 并在每个用例前重置
- `platform_stub`（`app/adapters/platform.py`）为内存实现：审批单、发布记录、模拟 Shopify 发布/下架成功或失败
- `agent_runtime_stub`（`app/adapters/agent_runtime.py`）同步执行 LangGraph 主图并记录运行状态
- 抓取数据源 `meta_ad_library` / `sellersprite`：对应 MCP 服务配置就绪时优先走真实 MCP（Meta `ads_library_search`、卖家精灵 `product_research`/`asin.detail|asin.list`）；未配置 key 时回退固定 demo 数据；`single_url` 通用抓取网页信息（优先 Firecrawl MCP，回退 httpx + SSRF 校验），抽取标题/meta/JSON-LD/正文/图片后交给 LLM 解析商品字段；未配置 LLM 时回退启发式解析，解析不到具体商品信息则返回 `PRODUCT_CRAWL_PARSE_FAILED`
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
