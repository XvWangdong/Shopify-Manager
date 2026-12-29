# Shopify-Manager

Shopify 管理后台项目（Shopify 独立站 ERP），当前已落地 **产品域** 的后端 API + Agent 能力，以及覆盖 7 大业务域的前端页面原型（React + Ant Design，多数页面仍为 mock 数据）。

- 后端：Python 3.12 / FastAPI / Pydantic v2 / SQLAlchemy 2 / LangGraph，默认 SQLite（可切 PostgreSQL）
- 前端：React 18 / TypeScript / Vite / Ant Design
- 文档：`spec/` 下为 PRD、技术决策、各业务域设计及产品域分步开发计划

## 快速开始

```powershell
# 后端
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 8000
uv run pytest -q

# 前端
cd frontend
npm install
npm run dev        # http://localhost:5173
npm test
npm run typecheck
```

---

## 根目录

| 文件 / 目录 | 作用（通俗说明） |
|---|---|
| `README.md` | 本文件：项目总览和每个文件的用途说明 |
| `AGENTS.md` | 给 AI 编程助手看的仓库规则（如“每新建文件夹要补 README”） |
| `DEPLOYMENT.md` | 部署与 CI/CD 说明：GitHub Actions → WSL self-hosted runner → Docker Compose（含 Secrets/Variables、回滚与运维命令） |
| `docker-compose.yml` | 生产/部署编排：PostgreSQL、RabbitMQ、backend、Celery worker/beat、frontend（Nginx 反向代理） |
| `.env.prod.example` | 部署环境变量示例（复制为 `.env`；不提交真实密钥） |
| `.github/` | GitHub Actions 工作流（`workflows/ci-cd.yml`：测试 → 构建推送 GHCR → WSL Docker 部署） |
| `.gitignore` | 忽略环境变量、虚拟环境、构建产物、日志、本地数据库等 |
| `pyproject.toml` | 仓库根目录的 Python 项目占位声明（实际依赖在 `backend/pyproject.toml`） |
| `uv.lock` | 根目录的 uv 依赖锁定文件 |
| `backend/` | 后端代码（FastAPI 服务、业务逻辑、Agent、测试、Dockerfile） |
| `frontend/` | 前端代码（管理后台页面与组件、Dockerfile、Nginx 配置） |
| `spec/` | 需求与设计文档（PRD、数据模型、API 设计、UI 原型等） |
| `temp/` | 临时调试脚本和本地运行日志，不属于正式代码 |
| `.idea/` | PyCharm 本地工程配置，不提交 |
| `.venv/` | 本地 Python 虚拟环境，不提交 |
| `.opencode/` | OpenCode 命令与技能包（`command/speckit.*.md` 为研发流程命令，`skills/` 为 AI 技能说明） |
| `.specify/` | Spec-Kit 脚手架（`memory/constitution.md` 项目章程、`templates/` 文档模板、`scripts/powershell/` 建分支/建计划等脚本） |

---

## backend/（后端）

### backend/ 顶层文件

| 文件 | 作用 |
|---|---|
| `README.md` | 后端说明：如何启动、鉴权 Header、目录职责、stub 说明 |
| `pyproject.toml` | 后端依赖与配置（FastAPI、SQLAlchemy、LangGraph、Celery、Alembic、pytest 等） |
| `alembic.ini` | Alembic 数据库迁移配置 |
| `uv.lock` | 后端依赖版本锁定文件 |
| `Dockerfile` | 后端容器镜像（Python 3.12 + uv 依赖 + curl 健康检查；默认 `uvicorn` 启动） |
| `docker-entrypoint.sh` | 容器启动入口：默认执行 `alembic upgrade head` 后启动命令（`RUN_MIGRATIONS=false` 可跳过） |
| `.dockerignore` | 后端镜像构建忽略列表 |
| `.gitignore` | 忽略虚拟环境、缓存、数据库文件、`.env` |
| `product.db` | 本地运行自动生成的 SQLite 数据库文件（不入库） |
| `scripts/` | 运维/初始化脚本（`seed_product_demo.py` 商品域演示数据，详见 `scripts/README.md`） |

### backend/app/（应用主体）

| 文件 | 作用 |
|---|---|
| `README.md` | app 目录总说明 |
| `__init__.py` | 标识 `app` 为 Python 包 |
| `main.py` | FastAPI 入口：创建应用、注册中间件/路由/异常处理、`/healthz` 健康检查 |
| `config.py` | 环境配置读取（数据库地址、鉴权开关、LLM stub 开关等） |
| `database.py` | 数据库连接、会话管理、建表/重置工具 |
| `auth.py` | 鉴权与权限校验：解析用户/角色/站点 Header，判断角色与权限 |
| `envelope.py` | 统一响应格式 `{code, message, data, request_id, trace_id}` 与请求追踪中间件 |
| `errors.py` | 统一业务错误类型与错误码（校验失败、无权限、不存在等） |
| `schemas.py` | Pydantic 请求/响应数据模型与校验规则 |

### backend/app/adapters/（外部能力适配层）

| 文件 | 作用 |
|---|---|
| `README.md` | 适配层说明 |
| `__init__.py` | 标识包 |
| `crawl.py` | 抓取适配器：演示数据源（Meta 广告库、卖家精灵）与单 URL 抓取 |
| `llm.py` | LLM 适配器的 stub：生成标题、卖点、图片提示词、AI 选品等模拟结果 |
| `platform.py` | 平台网关 stub：模拟向 Shopify 发布/下架商品、处理平台审批单 |
| `agent_runtime.py` | Agent 运行时 stub：同步执行 Agent 图、记录会话与运行状态 |

### backend/app/agent/（Product Agent）

| 文件 | 作用 |
|---|---|
| `README.md` | Agent 目录说明 |
| `__init__.py` | 标识包 |
| `agent_card.py` | Agent 名片：名称、版本、可服务页面、子图、提示词 key、可用工具 |
| `router.py` | 路由：根据页面或关键词判断用户请求该走哪个业务流程 |
| `state.py` | Agent 流程状态结构定义（输入、中间结果、中断等待等） |
| `validators.py` | 路由与上下文页面合法性校验 |
| `subgraphs.py` | 5 个业务子流程（选品、建议尽调、内容草稿、素材生成、Listing 发布） |
| `graph.py` | 用 LangGraph 串起子流程的完整状态图，支持中断续跑与检查点 |
| `checkpoint.py` | 检查点工厂：默认内存存储，可通过环境变量切换到 PostgreSQL 检查点 |

### backend/app/api/（HTTP 接口路由）

| 文件 | 作用 |
|---|---|
| `README.md` | API 目录说明 |
| `__init__.py` | 标识包 |
| `crawl.py` | 抓取任务/模板/预览/确认/去重相关接口 |
| `candidates.py` | 候选品列表、筛选、批量操作、转尽调/转产品库接口 |
| `due_diligence.py` | 尽调记录：创建、计算利润指标、审批、转产品库 |
| `catalog.py` | 公司产品库：SPU/SKU 管理、手动上传、站点 SEO |
| `content.py` | 详情页内容草稿与文案生成/发布接口 |
| `media.py` | 素材：生成草稿、图片/视频任务、候选素材、素材库链接 |
| `listing.py` | Listing 草稿、发布、下架、平台审核结果回写 |
| `dev_platform.py` | 开发用平台审批模拟接口（通过/拒绝审批单） |
| `agent.py` | Agent 会话接口：发起对话、SSE 流式事件、恢复中断 |

### backend/app/models/

| 文件 | 作用 |
|---|---|
| `README.md` | 模型目录说明 |
| `__init__.py` | 全部 SQLAlchemy 数据表模型（抓取、候选品、尽调、SPU/SKU、内容、素材、Listing、时间线、Outbox/Inbox 事件等 23 张表） |

### backend/app/services/（业务逻辑层）

| 文件 | 作用 |
|---|---|
| `README.md` | 服务层说明 |
| `__init__.py` | 标识包 |
| `common.py` | 通用工具：时间线/Outbox 写入、分页、URL/哈希等辅助函数 |
| `calc.py` | 尽调利润计算：毛利、净利、净利率、盈亏平衡 ROAS 等 |
| `crawl.py` | 抓取业务：创建任务、生成预览、确认入库、去重 |
| `candidates.py` | 候选品的查询、筛选、批量状态流转与转尽调 |
| `due_diligence.py` | 尽调创建、指标计算、审批流与转产品库 |
| `catalog.py` | 产品库 SPU/SKU、来源追溯、站点 SEO 的增删改查 |
| `content.py` | 内容草稿生成、编辑、发布与站点化 |
| `media.py` | 素材生成任务、候选素材选用、素材登记与关联 |
| `listing.py` | Listing 发布/审批/下架流程与 Outbox 事件生产 |

### backend/app/tools/（Agent 工具网关）

| 文件 | 作用 |
|---|---|
| `README.md` | 工具目录说明 |
| `__init__.py` | 标识包 |
| `context.py` | 工具调用上下文（用户、站点、数据库会话、人工确认标记、追踪 ID） |
| `specs.py` | 33 个产品域工具的定义与校验（风险等级、权限、是否需人工确认） |
| `registry.py` | 工具注册表与统一调用入口（权限/风险/人工确认校验） |
| `handlers.py` | 各工具的具体执行逻辑 |

### backend/app/events/（Outbox 事件分发）

| 文件 | 作用 |
|---|---|
| `README.md` | 事件目录说明 |
| `__init__.py` | 导出事件分发与发布函数 |
| `outbox.py` | 读取待发布 Outbox 事件：内部事件转 Celery，外部事件 HTTP 投递或本地 no-op，成功后写 `published_at` |

### backend/app/workers/（Celery 异步任务）

| 文件 | 作用 |
|---|---|
| `README.md` | Worker 目录说明（任务路由、环境变量、启动命令） |
| `__init__.py` | 标识包 |
| `celery_app.py` | 创建 Celery 应用并配置 broker、队列路由、UTC 与 eager 模式 |
| `tasks.py` | 注册抓取、素材、Listing 处理及 Outbox 分发任务，并将内部事件路由到对应任务；另含共享底座 `shared.outbox.relay` |

### backend/app/shared/（全域共享底座）

| 文件 / 目录 | 作用 |
|---|---|
| `README.md` | 共享底座模块说明、文件清单与已知限制 |
| `models.py` | `SharedBase` 与 12 张共享表（站点/字典/编号/文件/幂等/Outbox-Inbox/事件契约/审计） |
| `seed.py` | 幂等 seed 系统字典、编号序列（含初始计数）与 5 条 `shared.*` 事件契约 |
| `context.py` | RLS 上下文、权限/站点校验、内部服务鉴权、幂等键依赖 |
| `schemas.py` | 共享 API 请求模型 |
| `services/` | 审计/幂等/编号/Outbox/Inbox/站点/字典/文件/契约服务 |
| `api/` | `/api/v1/shared` 公共/内部路由与旧平台路径兼容别名 |
| `adapters/` | 对象存储抽象与本地实现（`LocalStorageBackend`） |
| `workers/` | Outbox Relay（`relay_pending_outbox`） |

### backend/alembic/（数据库迁移）

| 文件 | 作用 |
|---|---|
| `README.md` | 迁移目录说明与常用命令 |
| `env.py` | Alembic 迁移环境：加载模型元数据、连接数据库、处理 PostgreSQL schema |
| `script.py.mako` | 生成迁移脚本的模板 |
| `versions/README.md` | 迁移脚本目录说明 |
| `versions/0001_initial_product.py` | 基线迁移：创建全部产品域数据表 |
| `versions/0002_product_rls.py` | PostgreSQL 站点行级安全（RLS）策略迁移 |
| `versions/0003_shared_baseline.py` | 共享底座基线：`shared` 12 张表 + 字典/编号序列 seed |
| `versions/0004_shared_rls.py` | 共享底座 PostgreSQL RLS 策略迁移 |
| `versions/0005_shared_event_contracts_seed.py` | 幂等 seed 5 条 `shared.*` 事件契约 |
| `versions/0006_widen_product_columns.py` | PostgreSQL 加宽商品域字段：抓取去重范围（VARCHAR(32)）与 Listing/发布记录状态（VARCHAR(24)）；revision=`0006_widen_product_columns` |

### backend/tests/（后端测试）

| 文件 | 作用 |
|---|---|
| `README.md` | 测试目录说明 |
| `__init__.py` | 标识包 |
| `conftest.py` | 测试夹具：临时 SQLite 库、重置 stub、构造 TestClient 与管理员身份 |
| `test_calc.py` | 利润计算函数单元测试 |
| `test_product_flow.py` | 产品域 F1–F5 端到端流程测试 |
| `test_agent.py` | Agent 工具网关、人工确认、路由与 AI 接口测试 |
| `test_langgraph.py` | LangGraph 状态图、中断/恢复流程测试 |
| `test_agent_api.py` | Agent API 测试：直接运行、SSE 事件流、中断恢复、取消与幂等 |
| `test_infra.py` | 基础设施测试：Alembic 迁移（head=`0006`）、字段长度与 RLS 策略 SQL、检查点工厂 |
| `test_outbox_celery.py` | Outbox 事件分发与 Celery 任务测试 |
| `test_shared_foundation.py` | 共享底座模型/约束/seed/初始化测试 |
| `test_shared_kernel.py` | 共享内核：权限/RLS 上下文、审计、幂等、编号、Outbox 写入测试 |
| `test_shared_stores_dicts.py` | 站点/字典 API、ETag、事件、审计、权限测试 |
| `test_shared_files.py` | 文件存储适配、上传/扫描/下载/删除/关联与授权测试 |
| `test_shared_events.py` | 事件契约、payload 校验、Relay、Inbox、运维 API 测试 |
| `test_shared_acceptance.py` | 共享底座端到端验收与旧平台路径兼容别名测试 |

---

## frontend/（前端）

### frontend/ 顶层文件

| 文件 | 作用 |
|---|---|
| `README.md` | 前端说明与测试运行方式 |
| `package.json` | 依赖与脚本（dev/build/typecheck/test 等） |
| `package-lock.json` | npm 依赖锁定文件 |
| `tsconfig.json` | TypeScript 编译配置 |
| `vite.config.ts` | Vite 开发/构建配置，含 Vitest 测试配置与 `/api` 开发代理 |
| `Dockerfile` | 前端多阶段镜像（Node 22 构建 → Nginx 1.27 托管 `dist/`） |
| `nginx.conf` | Nginx 配置：SPA 回退、`/api/` 与 `/healthz` 反向代理到 `backend:8000`（SSE 关闭缓冲） |
| `.dockerignore` | 前端镜像构建忽略列表 |
| `index.html` | 前端页面入口 HTML |
| `.gitignore` | 忽略 `node_modules/`、`dist/`、`coverage/` |

### frontend/src/（前端源码）

| 文件 | 作用 |
|---|---|
| `README.md` | 源码目录说明 |
| `api/product.ts` | 商品域真实 API 客户端（统一信封、错误、幂等键、站点/文件上传接口），目录说明见 `api/README.md` |
| `main.tsx` | React 应用挂载入口 |
| `App.tsx` | 路由与布局：把 URL 映射到各页面组件 |
| `components.tsx` | 公共外壳与通用页面模板（列表、详情、编辑、向导、收件箱、审批、对话、状态标签等） |
| `types.ts` | 页面定义类型 + 全部页面配置数据（菜单、路径、PRD 映射） |
| `data.ts` | 对 `types.ts` 中页面配置的再导出入口 |
| `styles.css` | 全局样式与布局样式 |

### frontend/src/pages/（业务页面）

| 文件 | 作用 |
|---|---|
| `README.md` | 页面目录说明 |
| `product/` | 商品域真实 API 页面（抓取/候选/尽调/商品库/详情页/素材/上架），详见 `product/README.md` |
| `workbench.tsx` | 工作台首页 |
| `marketing.tsx` | 营销域页面（广告、竞品参考、邮件营销等） |
| `trade.tsx` | 交易域页面（订单、采购、库存、合约、售后等） |
| `service.tsx` | 客服域页面（会话、工单、客户 360） |
| `finance.tsx` | 财务域页面（站点、充值、成本、结算、对账等） |
| `intelligence.tsx` | 数据域页面（经营分析、风险预警、智能问答等） |
| `platform.tsx` | 平台域页面（连接管理、用户权限、审批、Skill 管理等） |
| `auth.tsx` | 登录、注册、找回密码、SSO、MFA、403/404 等认证页面 |
| `agent.tsx` | Agent 对话入口页 |

### frontend/src/test/（前端测试）

| 文件 | 作用 |
|---|---|
| `README.md` | 测试目录说明 |
| `setup.ts` | 测试环境初始化（jest-dom、cleanup、浏览器 API mock） |
| `app.test.tsx` | 冒烟测试：路由、状态标签、列表页、向导页交互 |
| `product.test.tsx` | 商品域 API 客户端与抓取页真实接口测试 |

---

## spec/（需求与设计文档）

### spec/ 顶层文档

| 文件 | 作用 |
|---|---|
| `README.md` | 文档目录总说明 |
| `prd.md` | 产品需求文档（PRD）：做什么、为什么、验收标准 |
| `technical-decision.md` | 技术架构选型与关键决策记录（ADR） |
| `domain-module-design.md` | 7 大业务域与后端模块/页面/权限的整体划分 |
| `api-conventions.md` | 全局 API 约定（响应格式、错误码、分页、事件、鉴权等） |
| `data-model-conventions.md` | 全局数据模型约定（命名、字段类型、多站点、RLS、审计等） |
| `agent-design.md` | Agent 体系设计（多 Agent 分工、路由、工具网关、风险分级等） |
| `agent-api-design.md` | Agent 运行时 API 设计（SSE、恢复、事件格式） |
| `agent-data-model-design.md` | Agent 运行时数据表设计 |
| `mcp-services-research.md` | MCP 服务选型调研报告 |
| `mcp-tools-inventory.md` | MCP 工具清单与功能说明 |

### spec/domains/（7 大业务域）

| 文件 | 作用 |
|---|---|
| `README.md` | 7 个业务域总览与对应关系 |
| `product/README.md` | 产品域概述 |
| `product/api-design.md` | 产品域 API 设计 |
| `product/data-model-design.md` | 产品域数据表设计 |
| `product/implementation-design.md` | 产品域 Agent/API 落地实现方案 |
| `product/development-plan.md` | 产品域开发计划（分组、里程碑、任务） |
| `marketing/README.md` `marketing/api-design.md` `marketing/data-model-design.md` | 营销域概述、接口、数据表设计 |
| `trade/README.md` `trade/api-design.md` `trade/data-model-design.md` | 交易域概述、接口、数据表设计 |
| `service/README.md` `service/api-design.md` `service/data-model-design.md` | 客服域概述、接口、数据表设计 |
| `finance/README.md` `finance/api-design.md` `finance/data-model-design.md` | 财务域概述、接口、数据表设计 |
| `intelligence/README.md` `intelligence/api-design.md` `intelligence/data-model-design.md` | 数据域概述、接口、数据表设计 |
| `platform/README.md` `platform/api-design.md` `platform/data-model-design.md` | 平台域概述、接口、数据表设计 |
| `shared/README.md` | 全域共享底座概述（非业务域；与 7 域同级，与 platform 通用表收敛关系） |
| `shared/data-model-design.md` | 共享底座 `shared` schema 数据表设计（站点/字典/编号/文件/幂等/Outbox-Inbox/事件契约/审计） |
| `shared/api-design.md` | 共享底座 `/api/v1/shared` API、事件底座与内部共享契约设计 |

### spec/domains/product/steps/（产品域分步开发）

| 文件 | 作用 |
|---|---|
| `README.md` | 分步开发总览与各步骤范围 |
| `status.md` | 全部步骤当前进度汇总 |
| `00-foundation/README.md` `plan.md` `tasks.md` `status.md` | 步骤 00：工程基础、模型、鉴权、统一响应、站点隔离（目录说明/计划/任务/状态） |
| `01-selection-dd-catalog/README.md` `plan.md` `tasks.md` `status.md` | 步骤 01：选品、尽调、产品库、站点 SEO |
| `02-content-media-listing/README.md` `plan.md` `tasks.md` `status.md` | 步骤 02：详情页内容、素材生成、上架发布 |
| `03-agent-tools/README.md` `plan.md` `tasks.md` `status.md` | 步骤 03：Product Agent 工具、路由、状态图、运行时 |
| `04-integration-tests/README.md` `plan.md` `tasks.md` `status.md` | 步骤 04：接口集成与自动化测试 |
| `05-frontend-wiring/README.md` `plan.md` `tasks.md` `status.md` | 步骤 05：前端页面接入真实 API |

### spec/domains/shared/steps/（全域共享底座分步实现）

| 文件 | 作用 |
|---|---|
| `README.md` | 共享底座 6 个阶段总览、跨阶段接口与执行规则 |
| `status.md` | 共享底座实现进度、验证记录与已知限制 |
| `00-foundation-models/README.md` `plan.md` `tasks.md` | 阶段 00：包骨架、12 张 ORM 表、迁移 0003/0004、seed、测试夹具 |
| `01-shared-kernel/README.md` `plan.md` `tasks.md` | 阶段 01：权限/上下文、审计、幂等、编号、Outbox 写入、编号/审计 API |
| `02-sites-dictionaries/README.md` `plan.md` `tasks.md` | 阶段 02：站点、字典、ETag、bootstrap |
| `03-files-storage/README.md` `plan.md` `tasks.md` | 阶段 03：存储适配、文件上传/下载/删除/关联/扫描接口 |
| `04-events-outbox-ops/README.md` `plan.md` `tasks.md` | 阶段 04：事件契约、Relay、Inbox、运维 API、契约 seed（0005） |
| `05-integration-acceptance/README.md` `plan.md` `tasks.md` | 阶段 05：路由集成、旧平台路径兼容别名、端到端验收、文档同步 |

### spec/ui-draft/（UI 原型）

| 文件 | 作用 |
|---|---|
| `README.md` | 原型目录说明 |
| `page-designs.md` | 全站页面设计说明（布局、功能点、交互） |
| `index.html` | 原型总览索引页 |
| `pages.html` | 各页面静态原型合集 |

---

## temp/（临时文件）

| 文件 | 作用 |
|---|---|
| `README.md` | 临时目录说明 |
| `lg_test.py` | 验证 LangGraph `interrupt`/恢复机制的小实验脚本 |
| `uvicorn.out.log` | 本地后端运行时的标准输出日志 |
| `uvicorn.err.log` | 本地后端运行时的错误/启动日志 |
| `uvicorn.pid` | 本地后端进程 PID 记录，用于脚本停服务 |
