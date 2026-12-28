# Shopify 独立站 ERP · 最终技术方案（敲定）

> 版本：v1.5（2026-11-18）
> 状态：**Decided / 待 Phase 0 落地**
> 变更：v1.5 明确域 Agent 是逻辑边界 + 薄代码，并补充任务边界规则（ADR-014）；v1.4 执行模型 A/A+/B；v1.3 统一入口；v1.2 路由；v1.1 Skill。
> 位置：`spec/technical-decision.md`
> 依据：`spec/prd.md`（v1.1）；`technical-design.md`、`technical-architecture.md` 及 `.tmp-understanding/` 历史资料未随仓库迁移
> 说明：本文是**敲定结论**，不是候选对比；个别依赖环境的项标记为「条件敲定 / 后置」，并给出触发条件。

---

## 1. 决策摘要

| # | 决策项 | 最终结论 | 状态 |
|---|---|---|---|
| 1 | 架构风格 | 模块化单体 + 4 类部署单元 + 独立执行层 | 敲定 |
| 2 | 后端语言/框架 | Python 3.12 + FastAPI + Pydantic v2 | 敲定 |
| 3 | 数据访问 | SQLAlchemy 2 + Alembic | 敲定 |
| 4 | 主库 | PostgreSQL 16，一域一 schema，`store_id` + RLS | 敲定 |
| 5 | 缓存 | Redis（会话、限流、锁、Pub/Sub） | 敲定 |
| 6 | 队列/事件 | RabbitMQ 作 broker；Outbox 保证一致性 | 敲定 |
| 7 | 长流程 | Celery + 领域状态机；Temporal 后置 | 敲定 |
| 8 | 前端 | React 18 + TypeScript + Vite + Ant Design Pro | 条件敲定 |
| 9 | 实时 | FastAPI WebSocket + Redis Pub/Sub；Centrifugo 后置 | 敲定 |
| 10 | 抓取 | Playwright + Scrapy/httpx + 代理池 | 敲定 |
| 11 | AI 代码沙箱 | microsandbox 主；Docker + gVisor 回退 | 条件敲定 |
| 12 | Agent 编排 | LangGraph + Postgres Checkpointer + Tool Gateway | 敲定 |
| 13 | LLM 接入 | LiteLLM 内部网关 | 敲定 |
| 14 | LLM 观测 | Langfuse + OpenTelemetry | 敲定 |
| 15 | 向量/RAG | pgvector；Qdrant 后置 | 敲定 |
| 16 | 素材生成 | ComfyUI + GPU Worker + 工作流注册表 | 敲定 |
| 17 | 外部工具 | MCP 经 Tool Gateway；契约测试 + 熔断 | 敲定 |
| 18 | 语义层 | dbt + 指标注册表 + 查询 API | 敲定 |
| 19 | OLAP | Postgres 只读副本 + 物化视图；ClickHouse 后置 | 敲定 |
| 20 | 对象存储 | S3 兼容 + CDN | 敲定 |
| 21 | 搜索 | Postgres FTS + zhparser/pg_bigm；Meilisearch 后置 | 敲定 |
| 22 | IAM | Keycloak（OIDC + RBAC + 站点范围） | 条件敲定 |
| 23 | 邮件 | SES + 发信抽象 + 按店铺发件身份 | 敲定 |
| 24 | 可观测 | OTel + Prometheus/Grafana/Loki + Sentry + Langfuse | 敲定 |
| 25 | 部署 | Docker + 托管 PG/Redis/RabbitMQ；K8s 后置 | 敲定 |
| 26 | CI/CD | GitHub Actions（若用 GitLab 则 GitLab CI） | 敲定 |
| 27 | 测试 | pytest + testcontainers + Playwright + Schemathesis/Pact | 敲定 |
| 28 | 域边界 | import-linter + DB 权限 + 运行时告警 | 敲定 |
| 29 | Skill 管理 | Skill Registry + 治理型 Agent；发布由小组负责人审批 | 敲定 |
| 30 | Agent 调用与路由 | 统一入口 + route.mode direct/auto；主图会话状态；A2A 后置 | 敲定 |
| 31 | 执行模型 | A+ 整图异步为默认；Product 长任务 B + 专用队列 | 敲定 |
| 32 | 域 Agent 定位 | 逻辑边界 + 薄代码；非独立服务、非任务中转站 | 敲定 |

---

## 2. 架构结论

### 2.1 总体形态

**模块化单体 + 物理分离的执行平面**，不是微服务。

- 一个代码库，7 个域模块，一域一 schema。
- 4 类核心部署单元：`api`、`worker`、`agent-runtime`、`chat-gateway`。
- 2 类独立执行层：`sandbox-host`（AI 代码）、`gpu-worker`（ComfyUI）。
- 外部系统只经平台域适配器出入。
- 事件用 Transactional Outbox + RabbitMQ，消费幂等。

### 2.2 部署单元

| 单元 | 职责 | 伸缩 |
|---|---|---|
| `api` | REST API、鉴权、领域命令/查询 | 水平 |
| `worker` | 同步、批处理、通知、抓取 | 按队列 |
| `agent-runtime` | LangGraph 图执行、检查点、中断 | 按队列 |
| `chat-gateway` | 50 站 WebSocket | 按连接数 |
| `sandbox-host` | microsandbox / microVM | 独立节点池 |
| `gpu-worker` | ComfyUI 图片/视频 | GPU 池 |
| `scheduler` | 定时、重试、补偿 | 单活/主备 |

### 2.3 数据流

- 订单：Shopify → 平台连接 → 交易域 → 库存预留 → 履约 → 财务。
- 商品：抓取 → 原始页面 → AI 解析（沙箱）→ 候选 → 尽调。
- 内容：SEO + 商品 → Agent 草稿 → 人工确认 → 上架。
- 广告：生成 → 合规 → MCP 暂停态发布 → 指标 → 复盘。
- 客服：挂件 → Chat Gateway → 客服域 → AI 草稿 → 工单。
- 财务：订单/花费/成本/退款 → 批处理 → 利润/提成 → 对账。

---

## 3. 最终技术栈

| 层 | 最终选型 | 版本策略 | 状态 |
|---|---|---|---|
| 运行时 | Python 3.12 | 固定 3.12.x | 敲定 |
| 依赖管理 | uv + `pyproject.toml` | 锁文件 | 敲定 |
| Web | FastAPI + Pydantic v2 | 锁 minor | 敲定 |
| ORM | SQLAlchemy 2 + Alembic | 锁 minor | 敲定 |
| 主库 | PostgreSQL 16 | 锁 major | 敲定 |
| 缓存 | Redis 7.x | 锁 major | 敲定 |
| Broker | RabbitMQ 3.13+ | 锁 major | 敲定 |
| 任务 | Celery 5.x | 锁 minor | 敲定 |
| 事件 | Outbox + RabbitMQ | 自研库 | 敲定 |
| 前端 | React 18 + TS + Vite + Ant Design 5 / Pro | 锁版本 | 条件敲定 |
| 实时 | FastAPI WebSocket + Redis Pub/Sub | — | 敲定 |
| 抓取 | Playwright + Scrapy/httpx + 代理池 | 锁版本 | 敲定 |
| 沙箱 | microsandbox（microVM） | 锁精确版本 | 条件敲定 |
| Agent | LangGraph + Postgres Checkpointer | 锁精确版本 | 敲定 |
| LLM | LiteLLM 内部服务 | 锁版本 | 敲定 |
| 观测 | Langfuse + OTel + Prometheus/Grafana/Loki + Sentry | 锁版本 | 敲定 |
| 向量 | pgvector | 跟随 PG | 敲定 |
| 素材 | ComfyUI + GPU Worker | 锁版本 | 敲定 |
| 集成 | MCP 客户端 + 适配器 | 锁版本 | 敲定 |
| 语义层 | dbt + 指标注册表 + API | 锁版本 | 敲定 |
| OLAP | Postgres 副本 | — | 敲定 |
| 对象存储 | S3 兼容（S3/R2/MinIO） + CDN | — | 敲定 |
| 搜索 | Postgres FTS + zhparser/pg_bigm | — | 敲定 |
| IAM | Keycloak | 锁 major | 条件敲定 |
| 邮件 | SES（备选 Postmark） | — | 敲定 |
| 部署 | Docker + 托管中间件 | — | 敲定 |
| CI/CD | GitHub Actions / GitLab CI | — | 敲定 |
| 测试 | pytest + testcontainers + Playwright + Schemathesis/Pact | 锁版本 | 敲定 |
| 边界 | import-linter + DB 权限 | — | 敲定 |

---

## 4. Agent 架构结论

详细设计见 `specs/shopify-erp/agent-architecture.md`，结论如下：

- **组织方式**：一级按域（Product / Marketing / Trade / Service / Finance / Intelligence），二级按域内流程子图；Skill Management Agent 为治理型，挂在 Supervisor 下但不属于业务域；Platform 只提供能力。
- **分析 Agent**：Intelligence 域，只读业务分析，经语义层；不管理 Skill。
- **Skill 管理**：Skill Registry 管定义/版本/工具绑定/评测/发布；Skill Management Agent 只起草/提交（R1），发布/修改由小组负责人审批，不能自批。
- **能力分层**：Platform 管执行（连接/凭证/审批/调度），业务域管工具，Skill Registry 管定义，Agent 管编排。
- **调用与路由**：所有请求经 Manager 统一入口；`route.mode=direct` 校验后跳过 LLM 路由直跳子图，`auto` 走 Supervisor LLM 路由；会话状态在主图 Checkpointer，切换 Agent 不丢上下文；A2A 仅边界使用。
- **执行模型**：默认 A+（整张主图作为一个 Celery task）；Product 批量抓取/ComfyUI 用 B + 专用队列；审批 `interrupt` + `resume`，不占 Worker。
- **域 Agent 定位**：逻辑边界 + 薄代码（Router/Validator/AgentCard）；默认同进程，不是独立服务，也不为每层生成 task。
- **Agent Runtime**：LangGraph 图执行，Postgres 检查点，支持中断/恢复。
- **Tool Gateway**：Agent 与业务域的唯一出口；工具 schema、权限、风险、幂等、限流、审计。
- **风险分级**：R0 只读 / R1 草稿 / R2 受控外部写 / R3 资金与不可逆。
- **R3 永不自动**：开广告、采购下单、退款/赔偿不进入可执行工具集合。
- **Approval Service**：R2/R3 人工门禁，审批后恢复图执行。
- **LLM Gateway**：LiteLLM 统一路由、配额、成本、降级。
- **Prompt Registry**：版本化，变更必须过评估集。
- **RAG/语义层**：pgvector + 语义层；AI 不直连业务库。
- **Sandbox**：microsandbox 执行 AI 生成的抓取/解析代码，无 DB/密钥/内网。
- **ComfyUI**：GPU Worker + 工作流注册表 + 节点白名单。
- **观测/评估**：Langfuse + OTel；每图有评估集与回归。

---

## 5. 关键决策记录（ADR）

### ADR-001 架构：模块化单体 + 部署单元

- **决策**：一个代码库、7 域模块；拆 `api/worker/agent-runtime/chat-gateway` + `sandbox/gpu`。
- **备选**：微服务、Serverless。
- **理由**：团队规模与事务一致性优先；保留按域拆分路径。
- **弊端**：共享仓库与发布耦合，长期可能边界腐化。
- **对策**：import-linter、schema 边界、契约测试、按需拆部署单元。
- **后果**：运维单元多于纯单体，但远少于微服务。

### ADR-002 主库：PostgreSQL 16

- **决策**：Postgres，一域一 schema，`store_id` 过滤 + RLS 兜底。
- **备选**：MySQL、MongoDB。
- **理由**：事务、JSONB、RLS、pgvector、FTS、分析能力。
- **弊端**：单库垂直扩展上限；分析查询与 OLTP 争资源。
- **对策**：只读副本、分区、连接池、慢查询预算。
- **后果**：需要 DBA/调优能力；换来一致性与扩展生态。

### ADR-003 队列/事件：RabbitMQ + Outbox

- **决策**：RabbitMQ 作 Celery broker；Redis 只做缓存/锁/PubSub；Outbox 保证一致。
- **备选**：Redis 作 broker、Kafka、Redis Streams。
- **理由**：可靠性、职责分离、当前规模足够。
- **弊端**：多一个中间件；Outbox 需自建重放与监控。
- **对策**：托管 RabbitMQ、统一 outbox 库、lag 告警。
- **后果**：组件数 +1，可靠性显著提升。

### ADR-004 沙箱：microsandbox 主 + Docker/gVisor 回退

- **决策**：`SandboxExecutor` 抽象；microsandbox 主实现；Docker+gVisor 回退。
- **备选**：Firecracker 自建、E2B、RestrictedPython。
- **理由**：microVM 隔离 + SDK + 网络白名单 + 资源限额。
- **弊端**：项目较新、依赖 KVM/WHP、冷启动需压测。
- **对策**：PoC、锁版本、接口隔离、回退实现。
- **后果**：获得强隔离；需维护两套执行实现。

### ADR-005 Agent：LangGraph + Tool Gateway

- **决策**：LangGraph 编排；所有业务能力经 Tool Gateway。
- **备选**：自研状态机、CrewAI、Temporal+LLM。
- **理由**：状态图、检查点、人工介入、生态成熟。
- **弊端**：API 演进快；图复杂后难调试。
- **对策**：锁版本、小图拆分、契约测试、Runtime 抽象。
- **后果**：治理能力强；需持续跟进版本。

### ADR-006 LLM：LiteLLM 内部网关

- **决策**：LiteLLM 作为内部服务，统一路由/配额/成本/降级。
- **备选**：OpenRouter、业务直连、自研。
- **理由**：多模型、成本可控、业务解耦。
- **弊端**：多一跳延迟；配置复杂。
- **对策**：内部网关、fallback、延迟监控。
- **后果**：统一治理；增加一个服务。

### ADR-007 语义层：dbt + 指标注册表

- **决策**：dbt 建模 + 指标注册表 + 查询 API；AI 只读语义层。
- **备选**：Cube、自研指标服务。
- **理由**：SQL 化、版本化、与数仓一致。
- **弊端**：数据工程开销；口径漂移风险。
- **对策**：指标 owner、版本化、CI。
- **后果**：指标可信；需要数据治理投入。

### ADR-008 OLAP：Postgres 副本起步

- **决策**：只读副本 + 物化视图；ClickHouse 后置。
- **备选**：一开始 ClickHouse、DuckDB、BigQuery。
- **理由**：当前数据量可控，减少组件。
- **弊端**：分析与 OLTP 争资源；大查询慢。
- **对策**：副本、物化视图、查询预算；达阈值迁移。
- **后果**：短期简单；后期需迁移。

### ADR-009 IAM：Keycloak

- **决策**：Keycloak（OIDC + RBAC + 站点范围）；Casdoor 为备选。
- **备选**：Casdoor、Auth0、自研。
- **理由**：企业 SSO、RBAC、可自建、生态成熟。
- **弊端**：Java 运维重、升级与定制成本。
- **对策**：容器化、最小定制、托管/专人运维。
- **后果**：安全能力完整；运维成本上升。

### ADR-010 部署：Docker + 托管；K8s 后置

- **决策**：Docker + 托管 PG/Redis/RabbitMQ；GPU/沙箱独立节点池；K8s 后置。
- **备选**：一开始 K8s、ECS、Compose。
- **理由**：团队规模与交付速度优先。
- **弊端**：手动编排、无自动伸缩、环境漂移。
- **对策**：IaC、健康检查、备份、演练。
- **后果**：短期简单；规模化时需迁移。

### ADR-011 Skill 管理：独立注册表 + 治理型 Agent

- **决策**：Skill 定义/版本/评测/发布在 Skill Registry（Capability 层）；Skill Management Agent 只做 R1 起草/建议；发布/修改由小组负责人审批；绑定 R3 工具或改权限需小组负责人 + 平台管理员双审批。
- **备选**：放进 Intelligence 域；做成 Platform 模块；让自主 Manager Agent 管理。
- **理由**：分析与能力管理的生命周期、用户、权限不同；发布权不能交给 LLM；审批与执行必须分离。
- **弊端**：多一层治理与审批开销；Skill 容易膨胀。
- **对策**：明确 owner、模板化、评测门槛、版本/灰度、定期清理。
- **后果**：治理更安全；需要指定审批人与维护流程。

### ADR-012 Agent 调用与路由：统一入口 + direct 直跳 + auto 路由

- **决策**：所有请求经 Manager 统一入口；会话状态在主图 Checkpointer；`route.mode=direct` 在服务端校验后跳过 LLM 路由直接派发子图，`route.mode=auto` 走 Supervisor LLM 路由；域 Agent 不直接暴露给 UI；A2A 仅外部/独立部署边界。
- **备选**：全部 LLM 路由；UI 直调域 Agent；全部 A2A。
- **理由**：上下文天然连续、低延迟、统一治理；direct 失败可回退 auto。
- **弊端**：主图 state 膨胀；direct 可被伪造；子图状态耦合。
- **对策**：消息摘要/大对象外置/命名空间；服务端校验 page→agent/权限/实体；conversation 级串行；仍走 Tool Gateway/审批。
- **后果**：路由可控且低延迟；需要维护状态治理与映射配置。

### ADR-013 执行模型：A+ 默认，Product 长任务 B + 专用队列

- **决策**：大多数任务用 A+（API 入队，Celery Worker 执行整张主图，返回 `task_id`）；Product 批量抓取/ComfyUI 用 B（Manager 只输出 `DomainTask`，父任务 fan-out 子任务到 `product.crawl`/`product.parse`/`product.media`）；审批用 `interrupt` + `resume`。
- **备选**：全同步 A；全局外部编排 B；全用 Temporal。
- **理由**：重任务集中在 Product；全局 B 过度设计；A+ 保留主图唯一编排者，简单且非阻塞。
- **弊端**：Celery 重试可能重复执行；队列饥饿；GPU/抓取成本；审批恢复需额外任务。
- **对策**：幂等键 + 任务表 + 会话锁；队列隔离与并发配额；`interrupt` 不占 Worker；成本预算。
- **后果**：默认简单；Product 长任务需要父/子任务与进度管理。

### ADR-014 域 Agent 定位：逻辑边界 + 薄代码，任务不按层拆

- **决策**：域 Agent 是按域划分能力的逻辑边界，代码上是 Router/Validator/AgentCard + 可选 orchestrator；默认同进程，不是独立服务，不是每次必调的 LLM，也不是任务中转站。
- **备选**：一域一独立服务；一域一个大 Agent；只做目录 tag。
- **理由**：需要权限/工具/校验/版本边界，但当前规模不需要独立部署；独立服务/大 Agent 会放大延迟与运维。
- **弊端**：边界可能被绕过；单能力路径过薄时容易把业务逻辑塞进主 Agent。
- **对策**：import-linter + AgentCard + Tool Gateway；域内多能力时才启用 orchestrator；评审检查业务逻辑归属。
- **后果**：结构清晰、默认轻量；未来按域拆服务时边界已就绪。

---

## 6. 最终选型弊端与对策

> 每个最终选型至少一条弊端；详细清单见 `technical-design.md` 的 C-01～C-35。

| 层/选型 | 弊端 | 对策 | 处置 |
|---|---|---|---|
| 模块化单体 | 发布耦合、边界易腐化 | import-linter、schema、契约测试 | 接受 |
| Python 3.12 | GIL、CPU 密集弱 | 异步/多进程；必要时 Go 服务 | 接受 |
| FastAPI | 缺 Admin/ORM/Auth 全家桶 | 统一模板 + SQLAdmin | 缓解 |
| SQLAlchemy/Alembic | 抽象复杂、N+1 | Repository + 查询评审 | 缓解 |
| PostgreSQL | 垂直扩展上限、分析争资源 | 副本、分区、预算 | 缓解 |
| 一域一 schema | 跨 schema 绕过风险 | DB 权限 + 只读账号 + lint | 缓解 |
| Redis | 内存成本、单点 | 集群、持久化策略 | 接受 |
| RabbitMQ | 多一个中间件 | 托管、监控 | 接受 |
| Celery | 长流程弱、可观测一般 | 状态机、指标；Temporal 后置 | 缓解 |
| Outbox | 自建重放/死信 | 统一库 + lag 告警 | 缓解 |
| React + AntD | 包体积、设计锁定 | 按需加载、设计 token | 接受 |
| FastAPI WebSocket | 连接扩展难 | Redis Pub/Sub；Centrifugo 后置 | 缓解 |
| Playwright | 资源重、反爬 | 代理池、按需使用 | 接受 |
| Scrapy | JS 弱 | Playwright 分工 | 缓解 |
| microsandbox | 新项目、KVM 依赖 | PoC、锁版本、回退 | 条件接受 |
| LangGraph | 演进快、调试难 | 锁版本、小图、评估 | 接受 |
| LiteLLM | 多一跳、配置复杂 | 内部网关、fallback | 接受 |
| Langfuse | 运维、存储增长 | 采样、保留策略 | 缓解 |
| pgvector | 大规模召回有限 | 预留 Qdrant 适配 | 接受 |
| ComfyUI | GPU 成本、稳定性 | 独立池、工作流注册 | 接受 |
| MCP | 协议年轻、质量参差 | Tool Gateway、契约测试 | 缓解 |
| dbt/语义层 | 治理成本、口径漂移 | owner、版本、CI | 缓解 |
| S3/CDN | 权限、出网成本 | 生命周期、IAM | 缓解 |
| Postgres FTS | 中文分词弱 | zhparser/pg_bigm | 缓解 |
| Keycloak | 运维重 | 容器化、最小定制 | 接受 |
| SES | 送达率、域名认证 | 预热、多通道、监控 | 缓解 |
| OTel/Grafana 栈 | 组件多、成本 | 采样、托管、SLO | 缓解 |
| Docker+托管 | 手动编排、漂移 | IaC、备份、演练 | 接受 |
| GitHub Actions | 平台锁定 | 抽象 pipeline、自托管 runner | 接受 |
| 测试栈 | CI 慢、flaky | 分层、并行、稳定数据 | 缓解 |
| import-linter | 仅静态 | DB 权限 + 运行时告警 | 缓解 |

---

## 7. 条件敲定与后置项

### 7.1 条件敲定

| 项 | 条件 | 不满足时 |
|---|---|---|
| microsandbox | 目标环境 KVM/WHP 可用；冷启动/并发 PoC 达标 | 退回 Docker + gVisor |
| Keycloak | 有运维能力或可用托管 | 改用 Casdoor |
| React 18 + AntD Pro | AntD Pro 与 React 18 兼容稳定 | 锁定兼容版本；暂不升 React 19 |
| 云厂商/区域 | 满足数据驻留与合规 | 重新评估部署方案 |
| GPU 规模 | 满足 ComfyUI 吞吐与预算 | 缩小生成范围或改用托管生成 |

### 7.2 后置项与触发条件

| 项 | 触发条件（建议阈值，待实测） |
|---|---|
| ClickHouse | 看板/漏斗 p95 > 3s，或分析数据 > 1 亿行，或 PG CPU 长期 > 70% |
| Temporal | 跨域长流程 > 5 步，或补偿逻辑难以维护 |
| K8s | 部署单元/节点池 > 3，或需要自动伸缩与多环境隔离 |
| Centrifugo | 聊天并发连接 > 5,000，或 WebSocket 扩展成为瓶颈 |
| Qdrant | 向量 > 100 万，或 pgvector 召回/延迟不达标 |
| Meilisearch | 搜索 p95 > 500ms，或相关性投诉明显 |
| Kafka | 事件量 > 1,000 万/天，或多团队多消费者 |
| Milvus | 明确的大规模向量检索需求（当前不需要） |

---

## 8. 质量门禁

### 8.1 必须通过

- Constitution Check：每个 `plan` 必须通过，未通过需 Complexity Tracking。
- PoC：P-01～P-08（microsandbox、Playwright、MCP、ComfyUI、LangGraph/LiteLLM、聊天并发、Postgres 分析、迁移样本）。
- 安全门禁：R3 不可自动；沙箱无 DB/密钥/内网；站点隔离审计。
- 测试门禁：lint + typecheck + unit + contract + 关键 E2E。
- 迁移门禁：字段映射、对账、并行、回滚。

### 8.2 SLO（初版）

| 指标 | 目标 |
|---|---|
| API 可用性 | ≥ 99.5% |
| 订单接收 | 不丢不重，峰值 3–5 倍可处理 |
| 聊天消息 | 实时、断线可恢复、不重复 |
| Agent 运行 | 可追溯，预算内完成 |
| 沙箱 | 无越权访问，超限终止 |
| 财务结算 | 月结按时，口径可追溯 |

---

## 9. PRD 功能 → 技术组件映射

| PRD | 技术组件 |
|---|---|
| F1 选品采集 | Playwright/Scrapy、Sandbox、AI 解析、候选库 |
| F2 商品尽调 | Agent Runtime、DueDiligence 图、LLM Gateway |
| F3 商品库/直传 | Product 域、审计 |
| F4 详情页/素材 | Content 图、ComfyUI、对象存储/CDN |
| F5 多店铺上架 | Platform 连接、Product 域 |
| F6 广告发布 | AdLaunch 图、MCP、Approval |
| F7 广告复盘 | AdReview 图、指标入库、语义层 |
| F8 邮件营销 | Email 图、SES、抑制名单 |
| F9 订单履约 | Trade 域、Outbox、物流适配 |
| F10 采购/库存 | Trade 域、Approval、库存单点 |
| F11 售后退款 | Trade 域、Approval |
| F12 客服 | Chat Gateway、Service 域、AI 草稿 |
| F13 财务提成 | Finance 批处理、语义层、对账 |
| F14 看板 | Postgres 副本、物化视图、前端图表 |
| F15 平台基础 | IAM、审批、调度、对象存储、迁移 |
| F16 语义层 | dbt、指标注册表、查询 API |

---

## 10. 风险登记

| ID | 风险 | 对策 |
|---|---|---|
| T-01 | 沙箱依赖 KVM 不可用 | PoC + Docker/gVisor 回退 |
| T-02 | Agent 越权 | Tool Gateway + R3 禁用 + 审批 |
| T-03 | 模型/框架升级破坏 | 锁版本 + 评估集 + 契约测试 |
| T-04 | 语义层口径漂移 | owner + 版本 + CI |
| T-05 | 组件过多 | 后置项 + 托管优先 + 组件清单 |
| T-06 | 迁移不一致 | 映射 + 对账 + 并行 + 回滚 |
| T-07 | GPU 成本 | 预算 + 队列 + 分级生成 |
| T-08 | 聊天并发 | 压测 + Redis Pub/Sub + Centrifugo 预留 |
| T-09 | Skill 泛滥/审批瓶颈 | owner + 模板 + 评测门槛 + 定期清理 |
| T-10 | direct 路由被伪造/越权 | 服务端校验 page→agent + IAM + 实体匹配 |
| T-11 | 主图 state 膨胀/checkpoint 变慢 | 摘要 + 裁剪 + 大对象外置 + TTL |
| T-12 | Celery 重试导致重复抓取/发布 | 幂等键 + 任务表 + 会话锁 |
| T-13 | 队列饥饿/GPU 成本 | 队列隔离 + 并发配额 + 预算 |
| T-14 | 域 Agent 退化为 task relay / 业务逻辑上移 | 任务边界规则 + 评审 + import-linter |

---

## 11. 里程碑

| 阶段 | 内容 |
|---|---|
| Phase 0 | 平台地基、PoC、Agent 骨架（Runtime/Tool Gateway/Approval/Trace/Sandbox 接口） |
| Phase 1（MVP） | 商品、内容、广告、基础看板 + Agent 核心图 |
| Phase 2 | 交易履约、客服、迁移并行 |
| Phase 3 | 财务核算与提成、邮件营销、语义层 |
| Phase 4 | 跨域 AI、分析深化、按阈值引入后置组件 |

---

## 12. 结论

本项目最终采用**模块化单体 + 独立执行平面**，以 PostgreSQL 为系统记录、RabbitMQ 为可靠队列、LangGraph + Tool Gateway 为 Agent 编排核心、microsandbox 为不可信代码执行边界、dbt 语义层为指标唯一口径。

所有选型均有明确弊端与对策；高风险动作永远人工审批；依赖环境的项以「条件敲定 + 触发阈值」管理，避免过早引入复杂组件。下一步进入 Phase 0 `/speckit.plan`，按 PoC 结果固化版本与环境参数。
