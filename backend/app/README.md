# backend/app

产品域应用主体：包含应用入口、配置、数据库、鉴权、统一响应、错误、数据模型、请求校验、HTTP 路由、业务服务、外部适配器、Agent、工具网关、事件分发与异步 Worker。

对应设计文档在 `spec/domains/product/` 与 `spec/domains/product/steps/`。

## 子目录

- `api/`：FastAPI 路由（产品域 CRUD/流程接口、开发用平台审批、Agent 运行时接口）
- `services/`：业务逻辑层（抓取、候选品、尽调、产品库、内容、素材、Listing、利润计算、通用工具）
- `adapters/`：外部能力适配层（抓取源、LLM、平台网关、Agent 运行时，当前多为 stub）
- `models/`：全部 SQLAlchemy 数据表模型
- `agent/`：Product Agent 名片、路由、状态、校验、子流程与 LangGraph 主图
- `tools/`：Agent 工具规格、注册表、上下文与具体处理函数
- `events/`：Outbox 事件分发
- `workers/`：Celery 应用与异步任务（含共享底座 `shared.outbox.relay`）
- `shared/`：全域共享底座（站点/字典/编号/文件/幂等/Outbox-Inbox/事件契约/审计；schema `shared`），详见 `shared/README.md`

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识 `app` 为 Python 包
- `main.py`：创建 FastAPI 应用、注册中间件/异常处理/全部路由/健康检查，并初始化数据库
- `config.py`：从环境变量读取配置（数据库、鉴权、任务、LLM、Checkpointer 等）
- `database.py`：SQLAlchemy engine/Session/Base、JSON 类型兼容、`init_db()`/`reset_db()`
- `auth.py`：ActorContext、开发 Header 鉴权、角色权限集合、`require_perm`、站点访问校验
- `envelope.py`：统一响应信封、请求上下文（request_id/trace_id）、请求中间件
- `errors.py`：`DomainError` 及常用错误快捷构造（校验失败、未找到、无权限等）
- `schemas.py`：全部 Pydantic 请求/响应模型与字段校验规则
