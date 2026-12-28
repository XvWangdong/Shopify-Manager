# 商品域（Product）Agent 与 API 技术实现方案

> 位置：`spec/domains/product/implementation-design.md`
> 版本：v1.1（2026-12-28）
> 状态：设计稿（待评审；v1.1 修正审批建单时序、工具清单/名称、子图与服务重复、事件/枚举缺口等问题）
> 关联：`./api-design.md`（接口契约）、`./data-model-design.md`（表结构）、`../../technical-decision.md`（技术栈与 ADR）、`../../agent-design.md`（整体 Agent 与 Product Agent 子图）、`../../agent-api-design.md`（Agent 运行时 API/SSE/恢复）、`../../api-conventions.md`、`../../data-model-conventions.md`
> 说明：本文回答商品域**怎么实现**：后端 API 分层与事务、异步任务与外部适配器、Product Agent 薄代码/子图/工具/人工门禁、测试与实施顺序。接口字段、表字段、错误码与事件名以 `api-design.md` / `data-model-design.md` 为准；本文只补充实现确需的缺口。

---

## 1. 范围、目标与前置结论

### 1.1 范围

- 子模块：选品（抓取/候选）、尽调、公司商品库、内容与素材、上架（Listing）。
- 两条链路：
  - **API 链路**：前端页面/其他域 → `/api/v1/product` → 商品域服务 → PostgreSQL / Outbox / 队列。
  - **Agent 链路**：页面/副驾驶 → `/api/v1/agent` → Main Graph → Product Agent → Tool Gateway → 商品域服务（与 API 共用同一服务层）→ 任务/事件 → interrupt/resume。
- 不在本文范围：平台域连接/凭证/审批/文件实现、其他业务域、Agent 运行时主图与 Tool Gateway 自身实现（只写商品域依赖的契约）。

### 1.2 已确定技术基线（继承 `technical-decision.md`）

| 项 | 结论 |
|---|---|
| 架构 | 模块化单体 + 独立执行层（`api`、`worker`、`agent-runtime`、`chat-gateway`、`sandbox-host`、`gpu-worker`、`scheduler`） |
| 语言/框架 | Python 3.12、FastAPI、Pydantic v2、SQLAlchemy 2、Alembic、uv |
| 数据 | PostgreSQL 16，商品域独立 schema `product`，`store_id` + RLS；`numeric` 存金额/费率，API 输出十进制字符串 |
| 异步 | Celery + RabbitMQ；Transactional Outbox → RabbitMQ；Agent 默认 A+，Product 长任务 B + 专用队列 |
| Agent | LangGraph + Postgres Checkpointer + Tool Gateway；LiteLLM；Prompt/Skill Registry；Langfuse + OTel |
| 抓取/解析 | Playwright + Scrapy/httpx + 代理池；AI 解析代码只在 sandbox-host 执行 |
| 素材 | ComfyUI + GPU Worker + 工作流注册表；输出对象存储 S3 + CDN |
| 测试 | pytest + testcontainers + Playwright + Schemathesis/Pact |

### 1.3 本文关键实现决策（D1–D9）

| # | 决策 | 理由/约束 |
|---|---|---|
| D1 | 持久层采用 **同步 SQLAlchemy 2.0 Session（psycopg3）**；FastAPI 数据库路由用 `def`（线程池），仅 SSE/流式端点用 `async` | Celery/LangGraph/Playwright 均为同步栈；同步事务更易保证 RLS `SET LOCAL` 与 Outbox 原子性 |
| D2 | API 与 Agent **共用服务层**（commands/queries）；Agent 工具只做参数适配与调用，不直连 Repository/SQL，不复制业务规则 | 一套状态机/校验/审计，避免 API 与 Agent 行为漂移，满足 ADR-014 |
| D3 | Agent 工具经 **Tool Gateway 注册**（`modules/product/tools/`）；商品域**无 R3 工具**，外部发布/选用/入库为 R2，人工门禁或审批 | 商品域无资金/不可逆动作；R2 由网关 + 服务层双重拦截 |
| D4 | 抓取/解析/素材走 **Celery B 模型**（父任务 fan-out 子任务到专用队列），上架发布走 `product.listing` 专用 Celery 队列；Agent 不阻塞等待，使用 **interrupt + 事件恢复** | 释放 Agent Worker；长任务不占执行槽；幂等键防重复 |
| D5 | 域内事务写业务表 + `timeline_events` + `outbox_events`；跨域副作用消费 `platform.approval.*` 进 `event_inbox` 幂等处理 | 一致性、可审计、可重放 |
| D6 | 上架审批：**先在本地事务落 listing/record 占位（`awaiting_approval`、`approval_id=NULL`、稳定 `idempotency_key`），再用确定性幂等键 `product.listing_publish:{record_id}` 同步建平台审批单并回写 `approval_id`**；平台超时/失败由同 key 重试与对账任务补偿（超时或不可重试则回滚 `previous_status`）；审批结果事件驱动 | 本地 record 是跨重试锚点（record_id/幂等键稳定）；避免重复审批/孤儿审批；接口稳态返回 `approval_id` |
| D7 | LLM 只经 LiteLLM 内部网关；生成使用 **Pydantic 结构化输出** + Prompt Registry 版本；LLM 调用不放在数据库写事务内；失败一次修复重试后降级，不伪造成功 | 可评估、可回归、可降级；避免散落模型调用与长事务占锁 |
| D8 | 内容生成 API 在 MVP 保持 **同步 `POST /products/{id}/contents`**（**整条生成流程总预算 45s，含一次修复重试**），Agent 子图与 API 共用 `ContentGenerationService`；后续 p95 超预算再加异步分支 | 对齐 `api-design.md` 现有契约，减少前端改动；预留风险出口 |
| D9 | 前端只调 `/api/v1/product` 与 `/api/v1/agent`；Agent 抽屉内嵌动作（确认发布/选用素材/审批）**直接调用域 API 或平台审批 API**，不通过自定义 Agent 旁路 | 人工门禁与权限校验留在域 API 层，Agent 不拥有绕过通道 |

---

## 2. 总体实现架构

### 2.1 组件与调用路径

```mermaid
flowchart LR
  subgraph UI[前端]
    P[商品域页面]
    A[Agent 副驾驶抽屉]
  end
  subgraph API[api 部署单元]
    R[FastAPI /api/v1/product]
    AR[FastAPI /api/v1/agent]
    MW[鉴权/RLS/幂等/信封/错误映射]
    S[商品域 services commands / queries]
  end
  subgraph Runtime[agent-runtime 部署单元]
    MG[Main Graph / Supervisor]
    PA[Product Agent 薄代码 AgentCard/Router/Validators]
    SG[5 个子图]
    TG[Tool Gateway]
  end
  subgraph Workers[异步与执行]
    W[worker product.crawl / parse / listing]
    DISP[Outbox Dispatcher]
    GW[gpu-worker product.media / ComfyUI]
    SB[sandbox-host AI 解析代码]
    SCH[scheduler reaper / timeout]
  end
  subgraph Deps[数据与外部]
    PG[(PostgreSQL product / agent / platform)]
    S3[(S3 对象存储)]
    MQ[(RabbitMQ + Outbox/Inbox)]
    PL[平台域能力 连接/审批/文件/站点]
    LLM[LiteLLM 网关]
  end
  P --> R --> MW --> S
  A --> AR --> MG --> PA --> SG
  MG --> TG --> S
  SG --> TG
  S --> PG
  S --> MQ
  DISP --> MQ
  MQ --> W
  MQ --> GW
  W --> SB
  W --> PL
  W --> S3
  GW --> S3
  W --> PG
  GW --> PG
  SCH --> PG
  S --> LLM
  SG --> LLM
  S --> PL
  TG --> PL
```

- API 链路与 Agent 链路在服务层合流；差异只在入口（HTTP vs 图节点/Tool Gateway）与执行位置（api vs agent-runtime）。
- `agent-runtime` 与 `api` 同一代码库、不同进程；Product Agent 通过 `modules/product/tools/` 注册的契约调用商品域服务，传入同一 `ActorContext`（`source="agent"`、`agent_run_id`）。
- 外部系统只经平台域能力：店铺连接适配器、审批、文件、站点注册表；商品域不持有明文密钥。

### 2.2 后端目录（商品域与共享内核）

```text
backend/
  app/
    main.py                        # create_app：挂载 /api/v1 路由、中间件、异常处理器
    core/                          # settings、日志、OTel、Celery app 配置
    shared/
      db/                          # engine/session、transaction(ctx)、RLS GUC、mixins、UUIDv7
      api/                         # 信封、错误模型、分页、鉴权依赖、ActorContext
      idempotency/                 # Idempotency 契约与平台客户端封装
      outbox/                      # outbox 模型/base、emit、dispatcher
      inbox/                       # inbox 模型/base、幂等消费装饰器
      storage/                     # S3 客户端、presign、上传/下载
      llm/                         # LiteLLM HTTP 客户端（结构化输出封装）
      sandbox/                     # SandboxExecutor 协议与 HTTP 客户端
      platform/                    # PlatformGateway 协议：approval/connection/file/site 客户端
      agent_runtime/               # AgentRuntimeGateway 协议：create_direct_run / get_run
      task/                        # Celery 队列常量、重入锁、任务状态工具
    modules/
      product/
        api/                       # 路由：crawl, candidates, due_diligence, catalog,
                                   #       content, media, listing, site_seo
        schemas/                   # Pydantic 请求/响应/DTO（金额/比率字符串注解）
        models/                    # SQLAlchemy 模型（schema="product"）
        repositories/              # 查询/写入，不含业务规则
        services/                  # crawl_service, candidate_service, dd_service,
                                   # catalog_service, content_service, media_service,
                                   # listing_service, calc.py, dedupe.py, compliance.py,
                                   # approval_rules.py
        events/                    # outbox publisher、inbox handler（approval decided 等）
        workers/                   # celery tasks：crawl, parse, media, listing, reaper
        adapters/                  # crawl sources, sandbox, comfyui, platform
        tools/                     # Tool Gateway 注册：specs.py + handlers.py
        agent/                     # agent_card.py, router.py, validators.py, state.py,
                                   # graph.py, subgraphs/, prompts.py（仅 Prompt key/版本引用）
      platform/                    # 平台域实现（本文只依赖其公开契约）
      agent/                       # Agent 运行时/Main Graph/Tool Gateway（本文只依赖其契约）
  alembic/versions/
    product/                       # 商品域迁移（只操作 product schema）
  tests/
    product/                       # 单元/集成/契约/图/安全测试
```

**依赖规则（import-linter 约束）**

```text
modules/product/api        → modules/product/services → repositories → models
modules/product/workers    → services / adapters / events
modules/product/tools      → services（禁止 repositories/models 直连写业务）
modules/product/agent      → modules/product/tools（只经 Tool Gateway）/ validators 只读服务
modules/product/*          → shared/* + contracts（不得 import 其他业务域/平台/agent 的内部实现）
```

---

## 3. API 技术实现方案

### 3.1 分层职责

| 层 | 职责 | 禁止 |
|---|---|---|
| `api/` 路由 | 解析请求、声明权限点/幂等/版本参数、调用服务、套信封 | 写业务规则、直接查库、拼 SQL |
| `schemas/` | 请求校验、响应 DTO、金额/比率字符串序列化、OpenAPI | 数据库模型泄漏到响应 |
| `services/` | 权限/站点/状态机校验、事务边界、状态流转、写 timeline/outbox、调用适配器/平台客户端 | 依赖 FastAPI Request；按 API/Agent 分叉业务逻辑 |
| `repositories/` | 单表/聚合查询、分页、锁定读、唯一冲突暴露 | 发事件、调外部、跨域访问 |
| `models/` | SQLAlchemy 映射、约束/索引、schema 限定 | 业务计算 |
| `adapters/` | 抓取源、sandbox、ComfyUI、平台 Gateway、LLM 客户端 | 持有业务状态 |
| `events/` | Outbox 写入、Inbox 消费、审批结果处理 | 同步阻塞用户请求 |

### 3.2 请求链路与横切能力

```text
请求
 → RequestContextMiddleware：request_id、W3C traceparent → trace_id、日志上下文
 → AuthDependency：校验 Keycloak JWT（JWKS 缓存），组装 ActorContext
   { user_id, role, site_ids, permissions, source="user", trace_id, request_id }
 → PermissionDependency：按端点校验 product:* 权限点；缺权限 403 FORBIDDEN
 → Idempotency（业务事务之前）：写接口带 Idempotency-Key 时调用平台幂等能力 claim
   （按 operation+key 占位；同键同请求已完成则直接返回首次结果 + Idempotent-Replayed；
    同键不同请求 409 IDEMPOTENCY_CONFLICT；并发进行中按平台约定等待或 409；失败可释放/按 TTL 重试）
 → db_transaction(ctx)：开启业务事务 + SET LOCAL RLS GUC
 → route handler（sync def）→ service → repository
 → 成功 Envelope[data]；异常 DomainError → 统一错误信封 + HTTP 状态码
 → 提交业务事务（失败回滚 + 幂等标记失败/释放）；随后写入幂等响应摘要；Outbox 由 dispatcher 异步投递
```

```python
@dataclass(frozen=True)
class ActorContext:
    user_id: UUID
    role: str
    site_ids: frozenset[UUID]
    permissions: frozenset[str]
    source: Literal["user", "agent", "system"]
    request_id: str
    trace_id: str
    agent_run_id: UUID | None = None
```

**RLS 事务上下文（同步 Session）**

- 每个请求/任务在事务开始后立即执行：

```sql
SELECT set_config('app.user_id', :user_id, true),
       set_config('app.role', :role, true),
       set_config('app.site_scope', :site_scope_pg_array, true),  -- 如 {uuid1,uuid2}
       set_config('app.request_id', :request_id, true),
       set_config('app.agent_run_id', :agent_run_id, true);
```

- 站点化表策略：`store_id = ANY(current_setting('app.site_scope', true)::uuid[])`；缺失/空集合默认拒绝（fail closed）。
- 公司级共享表（`candidate`、`spu`、`sku` 等无 `store_id` 或空）：读权限由服务层 `product:read` 校验，写权限按 `product:write`/`product:dd`/`product:catalog` 校验；可空 `store_id` 的资源表（`media_gen_draft`、`media_gen_task`、`asset`）RLS 策略为 `store_id IS NULL OR store_id = ANY(current_setting('app.site_scope', true)::uuid[])`（`store_id IS NULL` 视为公司级共享，仅域读权限可见；无 `store_id` 的附属表通过父资源权限与 RLS 应用层校验）；跨站点引用（`target_store_id`、`content_draft.store_id`、`listing.store_id`、`site_seo.store_id`）必须命中 `site_ids`，否则 `403 SITE_SCOPE_DENIED` 并审计。
- 后台 Worker：从任务表重建最小 context（`created_by`、`agent_run_id`、目标 `store_id`）并设置同等 GUC；跨站点维护任务（reaper/清理）使用独立 DB 角色 `product_maintenance`（仅访问 `product` schema，审计开启），API/Agent 不使用。DB 角色：`product_app`（RLS 生效，API/agent-runtime/worker）、`product_maintenance`（运维）、`product_migrator`（Alembic）。

**幂等两层**

1. **请求层**：写动作接口支持 `Idempotency-Key`（建议必填：`POST /crawl-tasks`、`/media-gen/tasks`、`/listings/publish` 必填、`/contents/{id}/actions/publish`、`/due-diligences/{id}/actions/save-to-library`）。共享中间件调用平台 `IdempotencyService` 契约：`(operation, key)` 唯一保存请求哈希与响应摘要；同键同请求已完成返回首次结果 + `Idempotent-Replayed: true`；同键不同请求 `409 IDEMPOTENCY_CONFLICT`；并发进行中按平台约定等待或 409。禁止商品域直接跨 schema 写 `platform` 表。
2. **业务层（崩溃恢复兜底）**：请求层不能覆盖“业务事务已提交、响应摘要未回写/进程崩溃”窗口，因此**所有写动作在业务层必须自然幂等**：任务/记录表唯一 `idempotency_key`（`crawl_task`、`media_gen_task`、`listing_publish_record`）；服务先按 key 查已有，再由唯一约束兜底并发；冲突时读回已有记录返回（请求哈希不一致则冲突）；终态动作重放既有结果而不重复副作用（如候选确认任务已 `completed` 按 `stats`/`crawl_task_id` 重建结果、内容发布同 revision 已发布返回成功、保存商品库 `in_library` 返回既有 SPU、素材候选已 `selected` 返回既有 asset）。
3. **平台幂等契约要求**：平台 `platform.idempotency_key` 需支持 `in_progress` lease/TTL 与超时接管（或对账清理），使崩溃遗留的 `in_progress` 可在 lease 到期后由相同 `Idempotency-Key` 重试重入业务层，由业务自然幂等返回首次结果并补写 completed 摘要；否则该 key 需可由管理员/对账任务释放。该契约补充见 §7.2。

**乐观锁**

- 可变聚合继承 `VersionMixin`（`version` 列 + 版本列或显式 `UPDATE ... WHERE version=:expected`）；请求体或 `If-Match` 传入 `version`；行数 0 抛 `VersionConflict` → `409 VERSION_CONFLICT`（Listing 使用 `PRODUCT_LISTING_VERSION_CONFLICT` 对齐现有错误码）。
- 状态动作统一在服务内 `lock_for_update` 目标聚合后再校验状态与版本，避免“先查后改”竞态。

**响应信封与错误映射**

- 统一 `Envelope[T] { code, message, data, request_id, trace_id }`；分页 `data.items/page/page_size/total/has_next`。
- 金额（`*_amount`、`cost_price` 等）/比率（`*_rate`、`*_pct`、`confidence` 等）用 `Decimal` 存储计算，Pydantic 自定义序列化输出字符串；禁止 `float`。
- 领域异常基类 `DomainError(code, http_status, message, details)`；全局 handler 映射 `api-design.md` §4 错误码；Pydantic 校验失败映射 `400 VALIDATION_ERROR` + `details:[{field,reason,message}]`；业务规则冲突映射 `422` + `{current_status, allowed_statuses}`（如适用）。
- 新增错误码（实现需要，建议补入 `api-design.md`）：`PRODUCT_CONTENT_GENERATION_FAILED`（`503`，LLM 不可用/超时）、`PRODUCT_CRAWL_RATE_LIMITED`（`429`，抓取频率/配额超限）、`PRODUCT_MEDIA_QUOTA_EXCEEDED`（`429`，GPU 配额超限）。

### 3.3 数据库与模型实现

- SQLAlchemy 模型显式 `__table_args__ = {"schema": "product"}`；命名/类型遵循 `data-model-conventions.md`。
- 公共 Mixin：`AuditMixin(created_at, created_by, updated_at, updated_by, version)`；只追加表只用 `created_at/created_by`。
- 金额 `Numeric(18,4)`（价格/成本）、`Numeric(18,2)`（汇总）；比率/置信度 `Numeric(9,6)` / `Numeric(4,3)`；计算全程 `Decimal`；API 不隐式四舍五入。
- 关键唯一约束/部分索引（迁移必须建出）：`candidate.dedupe_key` 部分唯一 `WHERE status <> 'duplicate'`；`candidate_source(candidate_id, source_type, COALESCE(source_item_id, source_url))` 唯一；`due_diligence(candidate_id) WHERE is_latest`；`content_draft(spu_id,store_id,revision)` 唯一 + `(spu_id,store_id) WHERE status='published'` 部分唯一；`media_gen_candidate(task_id, seq)` 唯一；`product_asset(spu_id, asset_id, role)` 唯一；`listing(spu_id,store_id)` 唯一 + `(store_id,platform_product_id)` 部分唯一；任务/记录表 `idempotency_key` 唯一；`sku.code` 唯一。
- JSONB 仅存快照/参数/扩展（`query`、`stats`、`ai_suggestion`、`parsed_fields`、`params`、`body`、`checks`）；大文本/HTML/图片/截图存 S3，表只存 `object_ref`/`file_id`/`sha256`/`mime`。
- 列表避免 N+1：列表 DTO 用批量 `IN` 聚合（SKU 数、站点数、素材数、最新尽调状态）或独立 `summary` SQL；`q` 搜索先用 `to_tsvector` + `pg_trgm`（中文分词后续启用 `zhparser/pg_bigm`），为常用过滤建组合索引。
- 时间线统一 `product.timeline_events`：服务在状态变化事务内写一条；`actor_type=user|agent|system`、`actor_id`（agent 用 `agent_run_id`）、`store_id`。
- Alembic：按里程碑拆 migration，只操作 `product` schema；CI 跑 schema 边界检查与 from-scratch + upgrade 测试。

### 3.4 关键写路径事务与时序

> 通用模式：**一个命令一个本地事务**；事务内校验、锁、写业务表 + timeline + outbox；外部调用不在事务内；副作用通过 outbox/队列/事件最终一致。

#### 3.4.1 抓取 → 预览 → 确认入库（F1）

```mermaid
sequenceDiagram
  participant U as 前端/Agent
  participant A as POST /crawl-tasks
  participant DB as product schema
  participant D as Outbox Dispatcher
  participant W as worker(product.crawl/parse)
  participant SB as sandbox-host
  participant S3 as S3
  U->>A: 创建抓取任务 (Idempotency-Key)
  A->>DB: tx 校验/限额 → insert crawl_task(queued) + outbox(product.crawl.requested) → commit
  A-->>U: 202 {task_id, poll_url}
  D->>W: 投递 Celery run_crawl_task(task_id)
  W->>W: 锁/状态 queued→running；来源适配器抓取（SSRF 防护/超时/代理）
  W->>S3: 上传原始响应/页面快照
  W->>DB: insert crawl_artifact + crawl_preview_item(骨架) + 更新进度
  W->>SB: fan-out product.parse 批次（页面内容→结构化字段+置信度）
  SB-->>W: 结构化 JSON + field_confidence
  W->>DB: 更新 preview_item；去重 → dedupe_status/decision + dedupe_log
  W->>DB: 汇总 stats/progress；stage=awaiting_confirm；outbox(product.crawl.preview_ready)
  U->>A: POST /crawl-tasks/{id}/actions/confirm {preview_item_ids, decisions}
  A->>DB: tx 锁 task → 二次去重/唯一索引兜底 → candidate+candidate_source+dedupe_log → succeeded/completed + outbox → commit
  A-->>U: 导入/待复核/跳过计数 + candidates
```

实现要点：

- 状态机：`queued → running(parsing → deduping → preview_ready → awaiting_confirm) →（确认）succeeded/completed`；放弃/取消 → `cancelled`；异常 → `failed`（`error_code/error_message` 可展示）。`awaiting_confirm` 不占 worker，**reaper 只扫描 `queued` 或 `running` 且 `stage IN ('parsing','deduping')` 的任务**（不把 `preview_ready/awaiting_confirm` 当超时重投/失败）；待确认预览按独立过期策略（如 N 天后归档/标记过期）处理。
- 空结果保护：Meta 返回空且无明确错误时不得判“无广告”，写 `error_code=PRODUCT_META_EMPTY_SUSPECTED` / `stats.empty_suspected=true`（AC-F1-06）。
- 来源适配器接口（`adapters/crawl/`）：

```python
class CrawlSourceAdapter(Protocol):
    source_type: str
    def fetch(self, query: SourceQuery, *, max_items: int, timeout_s: int,
              secrets: SecretRefs, progress: ProgressFn) -> Sequence[FetchedItem]: ...
```

  每个来源独立实现（`single_url`/`competitor_list_page` 用 Playwright/httpx；`meta_ad_library` 用其公开接口/受控抓取；`sellersprite` 经平台 SecretRef 与配额检查）；失败抛带 `retryable` 的 `SourceError`。
- URL 抓取安全：仅 `http/https`；解析 DNS 后阻断私网/回环/链路本地地址；逐跳校验重定向；限制响应大小/超时；UA/代理摘要存 `request_meta`（不存密钥）。
- 解析：优先来源自带结构化字段；网页解析使用 `sandbox-host` 执行受控解析/AI 代码；输出用 Pydantic 校验字段+置信度；低置信项 `decision=needs_review`。页面/评论视为不可信输入，不执行其中指令。
- 去重键规范化（`services/dedupe.py`）：优先 `source_type + source_item_id`；其次规范化 URL（去 tracking 参数/大小写/尾斜杠）；再其次 `normalized_title + brand + price` 哈希 + 图片感知哈希可选；写 `dedupe_key` 并记录 `matched_candidate_id`。
- 确认入库并发：两个用户同时确认同一预览/同一 dedupe_key 时靠候选部分唯一索引兜底；`IntegrityError` 回查并记为 `skipped_duplicate`，不 500。
- `discard`：锁任务 → `status=cancelled`、`stage=completed`，预览项标记不可用并按保留策略异步清理 S3。`actions/cancel`（进行中任务）同样置 `cancelled` 并写 outbox `product.crawl.failed`（payload 带 `status="cancelled"`），供 Agent 恢复与工作台刷新。
- 失败/取消事件：`product.crawl.failed` 在任务 `failed` 或 `cancelled` 终态时发出（`api-design.md` 事件清单需补齐，见 §7.3）；`product.crawl.preview_ready` 仅用于预览就绪。

#### 3.4.2 尽调 AI 与入库（F2）

- **创建/转尽调**：事务内锁定候选；已有 `is_latest` 且状态 `draft/pending_confirm` 时幂等返回；否则 `revision=max+1`、旧版本 `is_latest=false`、插入新草稿 `is_latest=true`；候选 `status=transferred`、`transferred_dd_id`；写 timeline。部分唯一索引保证一个候选只有一条最新。
- **纯计算**：`services/calc.py` 单一实现（与前端口径一致）：输入缺失派生字段为 `NULL`；`gross = price - product_cost - logistics_cost`；`fee = price * platform_fee_pct`；`refund = price * refund_rate_pct`；`contribution = price - product_cost - logistics_cost - fee - refund`；`ad_cost = price / target_roas`（`target_roas=0` 为 NULL）；`net = contribution - ad_cost`；`margin = net / price`（`price=0` 为 NULL）；`breakeven = price / contribution`（`contribution<=0` 为 NULL）。API `PATCH`/`save-draft` 与 Agent 纯工具共用它。
- **AI 建议**：`POST /due-diligences/{id}/actions/generate-ai` 不在 API 请求内跑 LLM，而是通过 `AgentRuntimeGateway.create_direct_run`（内部契约 `POST /api/v1/agent/internal/runs`，服务鉴权；幂等键 `generate_ai:{dd_id}:{Idempotency-Key}`，客户端重试复用；未带 `Idempotency-Key` 时服务按 `dd_id` 查找进行中 run 避免并发重复生成）创建一个 `direct` 到 `product / due_diligence` 子图的运行：已有 AI 建议且 `force=false` 返回已有建议（200）；若该幂等键已有进行中/已完成 run，返回现有 run（`202` 或按状态返回）；否则创建新 run，返回 `202 {run_id, task_id, status, poll_url}`（`status` 按 `api-design.md` 补齐），`agent_run_id` 写入尽调；子图完成后经 `dd_service.save_ai_suggestion`（由工具 `product.save_due_diligence_suggestion` 适配）写回 `ai_suggestion/risk_checks/potential_score/agent_run_id` 与 timeline，不触碰 `ops_suggestion` 和运营输入字段。AI 结论枚举沿用数据模型：`shelvable` / `shelvable_with_note` / `need_more` / `not_recommended` / `unavailable`。商品域不直接查询 `agent` schema；Agent 网关不可用返回 `503 DEPENDENCY_UNAVAILABLE`。
- **运营输入与结论**：`PATCH`/`save-draft` 只接受运营输入/`ops_suggestion`；`submit` 校验必填（成本/售价 > 0、`target_roas > 0`）→ `draft → pending_confirm`，写 outbox `product.due_diligence.completed`（仅此触发）；AI 建议可为 `unavailable`（需运营确认并在 `ops_suggestion` 留痕），两类建议并存由服务校验。
- **保存到商品库**：事务内锁尽调：要求 `status=pending_confirm`、`ops_suggestion.conclusion='shelvable'`；插入 `spu`（`source_type='dd_import'`, `source_dd_id`）、至少 1 个 `sku`（`code` 冲突 → `409 PRODUCT_SKU_DUPLICATE`）、`catalog_provenance`；更新尽调 `in_library/saved_to_spu_id`；timeline + outbox `product.product.created`。已 `in_library` 且同一尽调重复请求按幂等返回既有结果。
- 并发：所有动作先 `SELECT ... FOR UPDATE` 尽调行；`version` 不匹配 `409 VERSION_CONFLICT`。

#### 3.4.3 详情页（F4.1）

- **生成**：`POST /products/{id}/contents` 同步调用 `ContentGenerationService.generate(ctx, spu_id, store_id, instructions?, assets?)`：
  1. 加载 SPU、站点 SEO（未配置 → `422 PRODUCT_SITE_SEO_NOT_CONFIGURED`）、允许引用的素材（`active` + `compliance_status=passed` 且站点匹配或公司级）。
  2. 通过 LiteLLM 调 `prompt_key=product.content.draft` 结构化输出 `title/seo/blocks`；block 类型白名单、`asset_id` 必须属于允许集合、禁止外部脚本/非法外链；**首次调用与修复重试共享 45s 总 deadline**（首次 ≤30s、校验失败修复 ≤12s，预留 3s 校验/落库余量），失败或超时返回 `503 PRODUCT_CONTENT_GENERATION_FAILED`，不产生半成品草稿。
  3. 确定性检查（`services/compliance.py`）：SEO 标题/描述长度、keywords、slug、禁用词（站点 `compliance_words` + 平台词库）、素材可引用校验；写 `checks`（含 `content_hash`、`rules_version`、`checked_at`）。
  4. 事务：`pg_advisory_xact_lock(hashtextextended(spu_id::text || ':' || store_id::text || ':content', 0))` 串行化同商品同站点版本号 → `revision=max+1`、旧 `is_latest=false` → 插入 `content_draft`（`status=generated` 或 `compliance_failed`，`generated_by_ai=true`，`ai_meta` 含 model/prompt/confidence/agent_run_id）→ timeline + outbox `product.content.generated`。
  - 实现约束：**LLM 调用在数据库写事务之外执行**（读上下文用短会话/只读查询，LLM 返回并通过校验后再开短写事务落库），避免最长 45s 的生成调用长期占用数据库连接/行锁；版本串行只在落库阶段加 advisory lock。
- **编辑**：`PATCH /contents/{id}` 更新后将 `status` 置回 `draft`、清空/失效 `checks`（`checks=null` 或标记 stale）；保留 `ai_meta` 供审计，timeline 记人工编辑（编辑后不视为 AI 草稿，须重新 `check` 才能发布；当前内容哈希由 `check`/发布时按 `title/body/seo` 重算，不在草稿表新增列）。
- **检查**：`actions/check` 重新计算 `checks` 并写入 `content_hash`；合规失败建议状态 `compliance_failed`。
- **发布**：`actions/publish` 要求 `confirmed=true`、`product:publish`、`version` 匹配；校验 `checks` 存在、`checks.content_hash == current_content_hash`、SEO/合规均 `passed`，否则 `422 PRODUCT_CONTENT_COMPLIANCE_FAILED` / `PRODUCT_CONTENT_CONFIRM_REQUIRED`。事务开始先取与生成阶段相同的 `pg_advisory_xact_lock(hashtextextended(spu_id::text || ':' || store_id::text || ':content', 0))`（覆盖“尚无 published 行”的并发首发布），锁后重新校验目标草稿状态/版本/checks 再归档旧 `published`、置目标 `published`（`published_at/published_by`）→ timeline + outbox `product.content.published`；若仍命中 `(spu_id, store_id) WHERE status='published'` 唯一冲突，回滚并映射 `409 VERSION_CONFLICT`（或领域冲突码），不返回 500。**AI 永不自动调用该接口**。

#### 3.4.4 素材生成与选用（F4.2）

- **参数校验**：`MediaGenParams` Pydantic 模型统一校验（`spu_id` 必填、参考图 1–5 且首张 `is_primary=true`、`count` 1–8、HEX 颜色、`background_scene` 仅 `scene` 生效等），错误码按 `api-design.md` §3.5。
- **任务创建**：`POST /media-gen/tasks` 事务：校验 SPU/参考图素材可用（`PRODUCT_MEDIA_*`）→ 配额/并发检查（Redis 令牌桶 + 站点/用户配额，超限 `429 PRODUCT_MEDIA_QUOTA_EXCEEDED`）→ 写 `media_gen_task(queued)` + outbox `product.media.requested` → `202`。参数草稿 `/media-gen/drafts` 不触发 GPU。
- **GPU Worker（`product.media` 队列）**：
  - 任务锁 + 状态 `queued→running`；按候选 fan-out，**统一幂等键 `media_gen:{task_id}:{seq}:{retry_count}`（首次 `retry_count=0`；重试递增后使用新键）**；工作流按 `workflow_template + workflow_version` 从工作流注册表解析（节点/模型白名单校验，禁止任意节点）。
  - 调 ComfyUI 生成 → 输出上传 S3（`object_ref`/`thumbnail_ref`/`sha256`）→ 合规检查（规则词库 + 可选图像审核服务，写 `compliance_status/issues`）→ 更新候选；失败写错误并可按策略重试。
  - 聚合进度（每候选或节流 ≥2s 更新 `progress`）；结束回写 `succeeded/partially_succeeded/failed`、计数、`finished_at` → outbox `product.media.task_finished`。
- **取消**：`actions/cancel` 将任务置 `cancelled` 并尽力 revoke 未开始子任务，同时写 outbox `product.media.task_finished`（`status="cancelled"`，供 Agent/工作台收尾）；worker 每候选前检查状态；已完成/已选用候选保持原状，pending/running 候选不再展示为可用。
- **重试候选**：仅 `failed`/`expired` 候选可重试：`retry_count+1`、清错误、重新入队单候选任务，使用幂等键 `media_gen:{task_id}:{seq}:{retry_count}`（与首次键不同）；不覆盖已生成/已选用结果。
- **选用入库（人工 R2）**：`actions/select` 先短读候选：若已 `selected` 且有 `selected_asset_id` 直接幂等返回既有 asset（不重复登记/创建）；否则校验 `status=generated` 且 `compliance_status=passed`（否则 `422 PRODUCT_ASSET_NOT_USABLE`）。随后在写事务之外调 `PlatformGateway.files.register_generated(object_ref, mime_type, size_bytes, sha256, idempotency_key=f"product.media_gen:{candidate_id}")` 取得平台 `file_id`（ComfyUI 生成产物由此归入 `platform.file`，满足 `asset.file_id` 非空约束；失败返回 `503 DEPENDENCY_UNAVAILABLE`，候选不变）；随后事务锁候选并重新校验状态/合规，创建 `asset`（`source='media_gen'`、`code=AST-*`、`file_id`、`object_ref`、`usage_scope` 快照 params/工作流/参考图）、可选 `product_asset`、候选置 `selected/selected_by/selected_at` → timeline + outbox `product.assets.selected`。**该接口不注册为 Agent 自动工具**。

#### 3.4.5 上架、审批与不可重复创建（F5）

- **`POST /listings/publish` 服务流程**：
  1. 将单店形态 `{spu_id, store_id?, content_draft_id?}` 与 `items[]` 形态统一归一化为 items 列表后逐项校验：站点在 `site_ids`；SPU 存在；目标站点存在最新 `published` 详情页（显式 `content_draft_id` 必须属于该 `spu_id/store_id` 且 `published`，否则 `422 PRODUCT_LISTING_CONTENT_REQUIRED`）；素材满足要求；通过 `PlatformGateway.get_store_connection(store_id)` 校验店铺授权/连接（异常 → `422 PRODUCT_STORE_NOT_CONNECTED`）。
  2. 幂等/重复识别：`(spu_id, store_id)` 已有 Listing 时按 `mode=update` 处理（返回既有 Listing 提示）；`mode=publish` 且已有则按更新走，不重复创建。
  3. 审批判定 `approval_rules.needs_approval(items, actor)`：批量（多 item/多店铺）、高风险配置，以及 **`ctx.source == 'agent'` 的发布请求一律需审批**（见待确认项 1）。
  4. **幂等锚点**：`POST /listings/publish` **必须携带 `Idempotency-Key`**（页面生成一次并在重试复用；Agent 由 Tool Gateway 生成稳定 key）。逐 item 派生稳定 `record_idempotency_key = "{Idempotency-Key}:{spu_id}:{store_id}"`：先按该 key 查已有 `listing_publish_record`——已完成则重放既有结果；`awaiting_approval` 且 `approval_id=NULL` 则继续/恢复审批建单；不存在才创建；同一 Listing 不能并发创建多条不同审批占位（唯一约束/锁兜底）。
  5. 生成/复用 listing 与 record，响应返回逐站点结果与 `approval_ids`；审批判定为需要审批时走下面 D6 流程，不需要时走无审批分支。
- **审批建单（D6，本地占位 → 平台建单 → 回写，可重试）**：
  - **Tx1（本地占位）**：锁定/创建 `listing`（首次插入预生成 `listing_id`；写入 `previous_status`；置 `status=awaiting_approval`、`content_draft_id`），插入 `listing_publish_record`（`id=record_id`、`status=awaiting_approval`、`approval_id=NULL`、`idempotency_key=record_idempotency_key`），写 timeline 并提交。此时审批单尚未创建，事件消费按 `approval_id` 查不到记录时进入重试队列。
  - **Platform 建单**：以确定性幂等键 `approval_key = product.listing_publish:{record_id}` 调 `ApprovalService.create`（`object_type='product.listing'`、`object_id=listing_id`、`correlation` 带 `record_id/agent_run_id`、影响范围摘要）。平台按 `(caller_service, approval_key)` 唯一：超时/网络失败**不换 key**，重试或对账任务用同一 `record_id`/`approval_key` 重调，平台返回首次已建审批单（避免重复审批）。
  - **Tx2（回写）**：拿到 `approval_id` 后锁 record 更新 `approval_id`、写 timeline 并提交。若 Tx2 失败/进程崩溃：record 仍为 `approval_id=NULL`，由请求重试或对账任务用同 `approval_key` 重调平台取回同一 `approval_id` 后补写；若平台此时已可查到决定，直接读取审批状态并按决定处理（防错过事件）。
  - **失败/超时收尾**：平台明确返回不可重试错误，或对账任务重试超过阈值/宽限期仍无 `approval_id`：锁定 record+listing → record `failed`、listing 恢复 `previous_status`、写 `failure_code/failure_message` 与 timeline（若曾拿到 `approval_id` 则调 `approvals/{id}/actions/cancel`），允许用户重新发起。API 在平台不可用/超时时返回 `503 DEPENDENCY_UNAVAILABLE`；客户端用原 `Idempotency-Key` 重试即进入恢复路径。
  - **无审批分支**：同一 Tx 写 `listing.status=publishing`、`record.status=queued`（`idempotency_key` 同上），提交后 outbox `product.listing.publish_requested` 触发 worker。
- **审批结果消费（`events/inbox` + `handlers/approval.py`）**：
  - 消费 `platform.approval.decided` / `.transferred` / `.cancelled` / `.expired`；按 `event_id` 写 `product.event_inbox` 幂等；按 `approval_id` 定位 `listing_publish_record`（`approval_id` 尚未回写时按可重试处理，延迟重投/重查并等待对账补写，超过宽限期才告警，不丢弃已决事件）；事务内 `FOR UPDATE` 锁 record + listing。
  - `platform.approval.transferred`：只写 timeline/审计（审批转交），不改变 record/listing 状态、不触发发布。
  - 校验一致性：record 仍为 `awaiting_approval` 且 `listing.status=awaiting_approval`，否则忽略并记录；`approve` → record `queued`、listing `publishing`、timeline，提交后 outbox 触发发布任务；`reject/cancelled/expired` → record `failed`（与数据模型枚举一致；若后续补 `cancelled` 枚举再细分）、listing 恢复 `previous_status`、写 `failure_code/failure_message` 与 timeline，允许重新 publish/retry。（`api-design.md` 中“记录 failed/cancelled”的差异见 §7.3）
- **发布 Worker（`product.listing` 队列）**：
  - 锁 record：状态 `queued→running`；**若 record 带 `approval_id`，发布前必须通过 `PlatformGateway` 校验该审批当前为 `approved`（fail closed；非 approved 不调用外部并标记失败/等待）**；组装平台载荷快照到 `request_summary`（不含密钥）；调 `PlatformGateway.publish_shopify_product(store_id, payload, idempotency_key=record.idempotency_key)`；平台适配器负责凭证、限流、Shopify 调用与外部幂等。
  - 成功：record `succeeded`、listing `published`、写入 `platform_product_id/handle/admin_url/last_published_at/published_by` → timeline + outbox `product.listing.published`。
  - 失败：可重试（限流/5xx/超时）按指数退避最多 3 次（同一 record、同一幂等键）；不可重试或超限 → record `failed`、listing `failed` + `failure_*` → outbox `product.listing.failed`。重试不新建外部对象。
- **重试/下架**：`retry` 仅对 `failed` Listing 创建新 record（审批规则命中或 Agent 发起时重新审批），幂等复用已成功 `platform_product_id`；`unpublish` 需 `confirm=true`、写新 record，调平台下架适配器成功后将 listing 置 `unpublished`（保留平台引用与审计），失败保持原状态并写失败原因。
- **外部键策略**：以 `listing.id` 派生 `external_key`（如 Shopify metafield/标签 `erp_listing_id={listing.id}` + 本地唯一 `(spu_id, store_id)`）；重试/超时重放先按 external_key/`platform_product_id` 查找既有外部商品，找到则转为更新，保证不重复创建。

#### 3.4.6 Outbox / Inbox 与定时任务

- **Outbox**：`product.outbox_events` 与业务写入同事务；dispatcher 按批 `FOR UPDATE SKIP LOCKED` 取未发布记录：对外事件发布 RabbitMQ（routing key = `<domain>.<aggregate>.<event>`），**内部调度事件**（`product.crawl.requested`、`product.media.requested`、`product.listing.publish_requested`）由 dispatcher 调用 Celery `send_task`（`queue=product.crawl/product.media/product.listing`、确定性 `task_id`、`args=[对象ID]`）投递标准 Celery 任务——不把裸事件直接写进 Celery 队列；投递成功标 `published_at`。失败指数退避，超限告警/死信，支持按 `event_id` 重放（Celery 任务与任务表幂等兜底）。对外契约事件见 `api-design.md` §5。
- **高频进度**：`product.task.progress` 不写 outbox，由 worker 节流通过 Redis Pub/Sub 发布（非持久、best-effort），Agent 运行时订阅更新任务卡；终态（preview_ready/failed/task_finished/published/failed）仍走 outbox，前端可用领域任务 API 轮询兜底。
- **Inbox**：`product.event_inbox` 以 `event_id` 唯一；消费处理与业务更新同事务，成功后标 `processed_at`；失败记录 `status/last_error` 并重试/进 DLQ。
- **定时任务（scheduler）**：任务 reaper（仅扫描超时的活动任务：`crawl_task` 的 `queued` 或 `running` 且 `stage IN ('parsing','deduping')`、`media_gen_task` 的 `queued/running`、`listing_publish_record` 的 `queued/running`；重投或标失败）；审批对账（`listing_publish_record` 中 `awaiting_approval` 且 `approval_id IS NULL` 的重试建单/取回，超阈值回滚 `previous_status`；孤儿审批取消）；预览/素材候选过期清理（S3 生命周期 + 状态 `expired`/归档）；低置信/待确认提醒（仅通知，不改业务状态）。

### 3.5 异步任务与队列设计

| 队列 | 部署单元 | 任务 | 并发/超时/重试 | 幂等键 |
|---|---|---|---|---|
| `product.crawl` | worker | 源抓取、artifacts 落盘、fan-out parse | 按来源限流；超时 10–20min；重试 ≤2（不可重试除外） | `crawl_task.id` |
| `product.parse` | worker + sandbox-host | 页面/列表 AI 解析、字段置信度 | sandbox 并发池；单批超时 5min；重试 ≤1 | `{task_id}:{artifact_id}:{chunk_no}` |
| `product.media` | gpu-worker | ComfyUI 候选生成 | GPU 池并发；单候选超时 5–10min；重试 ≤1 | `media_gen:{task_id}:{seq}:{retry_count}` |
| `product.listing` | worker | Shopify 发布/更新/下架 | 低并发、按店铺限流；超时 60s；退避 ≤3 | `listing_publish_record.idempotency_key` |
| `product.maintenance` | scheduler/worker | reaper、清理、补偿 | 单活/分布式锁 | 周期窗口 |

- 可靠性：**本地任务表 + outbox** 是真相源；dispatcher/worker 以任务表状态为准。Celery task id 用确定性值（如 `product.crawl:{task_id}`）；Redis 锁 `SET NX PX` 防并发执行，DB 状态机 `queued→running` 二次兜底。
- 进度与取消：`progress/stats` 是唯一进度来源（持久）；worker 节流写库并经 Redis Pub/Sub 发布 `product.task.progress`（非持久，供 Agent 任务卡更新，避免 SSE 直连 DB）；终态里程碑走 Outbox；取消通过 DB 状态 + worker 检查点 + Celery revoke 尽力停止。
- 队列隔离：`product.crawl`/`product.parse`/`product.media` 独立队列与并发配额，避免抓取拖垮 GPU 或普通 worker；队列深度与失败率接 Prometheus 告警。

### 3.6 外部适配器与平台/模型网关

| 适配器 | 协议 | 关键实现 | 失败与降级 |
|---|---|---|---|
| 抓取来源 | `CrawlSourceAdapter` | Playwright（JS/反爬）+ httpx/Scrapy（静态/API）+ 代理池；凭证从平台 `SecretRef` 读取；限额/超时 | 错误带 `retryable`；空结果保护；配额错误 `PRODUCT_SELLERSPRITE_QUOTA_EXCEEDED` |
| Sandbox | `SandboxExecutor.run(spec)` | HTTP 调 sandbox-host；无 DB/密钥/内网，出站白名单，超时/内存/CPU 限额，留存输入/代码/输出引用 | 超时/失败重试 ≤1；仍失败标记解析失败项，不让整批崩 |
| ComfyUI | `ComfyUIExecutor` | 工作流注册表（template+version → 工作流 JSON + 节点白名单）；提交、轮询/WebSocket、取结果、进度回调 | 单候选失败不影响其他；部分成功 `partially_succeeded` |
| PlatformGateway | 内部契约/HTTP（服务鉴权） | `approvals.create/cancel/get`、`connections.get_store_connection`、`shopify.upsert_product/unpublish`、`files.presign/complete/register_generated`、`sites.get_store`、`notifications.send` | 超时/熔断/幂等键；审批建单/本地事务失败按 D6 重试或补偿/回滚；连接异常 `PRODUCT_STORE_NOT_CONNECTED` |
| AgentRuntimeGateway | 内部契约/HTTP（服务鉴权） | `runs.create_direct(agent, subgraph, input, actor, idempotency_key)`、`runs.get(run_id)` | 幂等返回同一进行中/已完成 run；不可用 `503 DEPENDENCY_UNAVAILABLE`；商品域不直连 `agent` schema |
| LiteLLM | HTTP（OpenAI 兼容） | 透传 `X-Request-Id`/trace、模型别名（fast/standard/reasoning）、预算与超时、token/成本回传、fallback | 超时/预算超限 → 降级或明确失败，不返回伪造内容 |
| 对象存储 | S3 SDK | presign 直传、sha256、MIME/大小限制、生命周期 | 上传失败可重试；业务表不存本地路径 |

- `PlatformGateway` 为 `shared/platform/` Protocol，测试用 fake；禁止 `modules/product` import `modules/platform` 内部代码。外部调用统一带 `X-Request-Id`、`traceparent`、幂等键；不记录明文令牌/密钥。

### 3.7 API 清单 ↔ 服务/表/实现备注

| API 组（`api-design.md`） | 服务入口 | 主要表 | 实现备注 |
|---|---|---|---|
| `/crawl-templates*` | `crawl_service` 模板 CRUD | `crawl_template` | `query` 按来源用 Pydantic discriminated union 校验；模板归属限制删改 |
| `/crawl-tasks*` | `crawl_service` + workers | `crawl_task`, `crawl_artifact`, `crawl_preview_item`, `candidate*` | 创建 202；确认入库事务 + 唯一索引兜底；preview 分页；discard 清理 |
| `/candidates*` | `candidate_service` | `candidate`, `candidate_source`, `candidate_dedupe_log` | `summary` 单 SQL 聚合；批量动作逐项结果不回滚整批；`raw-artifacts` 返回 presign URL |
| `/due-diligences*` | `dd_service` + `calc.py` + Agent run | `due_diligence`, `spu/sku`, `catalog_provenance` | `generate-ai` 走 Agent run；`save-to-library` 锁+门禁；`evidence` 聚合 ai_meta/RAG/artifacts |
| `/products*`、`/products/manual-uploads` | `catalog_service` | `spu`, `sku`, `catalog_provenance`, `product_asset` | 直传留痕 `reason` 必填；文件先经 platform files；SKU 冲突 409 |
| `/sites/{store_id}/seo`、`/contents*` | `content_service` + `ContentGenerationService` | `site_seo`, `content_draft`, `asset` | 生成同步 + 版本串行；发布归档旧版本；检查绑定内容哈希 |
| `/assets*`、`/media-gen/*` | `media_service` + workers | `media_gen_draft`, `media_gen_task`, `media_gen_candidate`, `asset`, `product_asset` | 草稿与任务分离；任务异步；选用即入库；AI 建议 R1 |
| `/listings*` | `listing_service` + workers + inbox handler | `listing`, `listing_publish_record`, `event_inbox` | 审批同步建单 + 事件决定；幂等键防重复；外部键防重复创建 |
| 通用任务/错误/事件 | `shared/*` | `timeline_events`, `outbox_events`, `event_inbox` | 统一信封/分页/幂等/版本；导出（如需要）走平台导出 |

- OpenAPI 自动生成；CI 跑 Schemathesis 契约冒烟（核心读路径 + 错误码/信封/分页断言）。列表默认 `page_size=20` 最大 100；`sort` 白名单映射；`q` 清洗并限制最小长度。

### 3.8 安全与站点隔离实现要点

- 权限点：`product:read`、`product:write`、`product:dd`、`product:catalog`、`product:publish`、`product:asset_select`、`product:listing`；路由依赖 + 服务内复核（防工具/内部调用绕过）；越权 `403 SITE_SCOPE_DENIED` + 审计 warning。
- RLS fail closed + 测试覆盖（GUC 设置、连接池复用不泄漏、缺失上下文拒绝、跨站点读写拒绝）；应用层对跨站点 `store_id` 再校验。
- 抓取 SSRF/反滥用；ComfyUI 工作流节点白名单；上传文件 MIME/大小/扩展校验；详情页输出禁止 `<script>`/事件属性，前端渲染再做 XSS 清洗。
- 审计：写动作、审批、导出、Agent 工具调用记录 actor/request_id/agent_run_id/结果；日志不落密钥/完整凭证/超范围 PII。
- 限流：抓取（用户/来源/站点配额）、素材生成（GPU 并发/日配额）、内容生成（LLM 预算/频率）用 Redis 令牌桶 + 领域配额表，超限 429。

### 3.9 可观测

- 指标：API 请求量/错误率/延迟；抓取成功率、解析置信度分布、去重跳过率；素材耗时/失败率/GPU 成本；内容耗时/token 成本/合规失败率；上架成功率/审批时长/重复创建拦截数；Outbox lag、队列深度、reaper 处理数；RLS 越权拒绝数。
- 日志：结构化 JSON 带 `request_id/trace_id/domain=product/entity/entity_id`；不记录密钥/页面原文；异常带错误码。
- Trace：API → service → adapter/DB span；worker task span 带 `task_id`；Agent 运行 span 关联 `agent_run_id` 与 Langfuse `trace_id`。
- 告警：Outbox/队列 lag 超阈值、任务大量失败、审批补偿异常、RLS/权限拒绝突增、S3/ComfyUI/平台网关熔断。

---

## 4. Product Agent 技术实现方案

### 4.1 定位与代码边界（ADR-014）

- Product Agent 是**商品域逻辑边界 + 薄代码**：`AgentCard`（声明式元数据）、`Router`（页面/意图 → 子图）、`Validators`（上下文/实体/权限校验）、`State` 与 5 个子图编排；业务规则全部在 `modules/product/services`。
- 不是独立微服务、不是每次必调的 LLM、不承担任务中转；同进程由 `agent-runtime` 加载。
- 工具统一在 `modules/product/tools/` 注册到 Tool Gateway；子图只通过工具/受控读取访问商品数据，不直连 DB。

### 4.2 AgentCard

```python
# modules/product/agent/agent_card.py
@dataclass(frozen=True)
class ProductAgentCard:
    name = "product"
    display_name = "Product Agent"
    domain = "product"
    version = "1.0.0"
    owner = "product-team"

    default_pages = (
        "/product-discovery", "/product-candidates", "/product-candidate-detail",
        "/product-due-diligence", "/product-dd-records", "/product-dd-detail",
        "/product-products", "/product-manual-upload", "/product-detail",
        "/product-content", "/product-media-gen", "/product-listing",
    )

    # 子图名 -> (graph_name, graph_version)
    subgraphs = {
        "discovery": ("product_discovery", "1.0.0"),
        "due_diligence": ("product_due_diligence", "1.0.0"),
        "content_draft": ("product_content_draft", "1.0.0"),
        "asset_generation": ("product_asset_generation", "1.0.0"),
        "listing_publish": ("product_listing_publish", "1.0.0"),
    }

    # 本域工具全集（元数据/风险/权限以 tools/specs.py 为准；Gateway 按 auto_executable 过滤 LLM 可见性）
    tools = (
        "product.search_candidates", "product.get_candidate",
        "product.get_crawl_task", "product.list_crawl_preview",
        "product.create_crawl_task", "product.confirm_crawl_import",
        "product.search_due_diligences", "product.get_due_diligence",
        "product.calculate_due_diligence", "product.get_dd_evidence",
        "product.create_due_diligence", "product.save_due_diligence_suggestion",
        "product.save_due_diligence_to_library", "product.submit_due_diligence",
        "product.search_products", "product.get_product",
        "product.get_site_seo", "product.get_content",
        "product.generate_content_draft", "product.check_content_draft",
        "product.publish_content",
        "product.search_assets", "product.suggest_media_params",
        "product.submit_media_gen_task", "product.get_media_task",
        "product.select_media_candidate",
        "product.precheck_listing_publish",
        "product.get_listing", "product.submit_listing_publish",
        "product.retry_listing_publish", "product.request_unpublish_listing",
        "product.cancel_crawl_task", "product.cancel_media_task",
    )

    # 人工门禁工具：Gateway 不放入 LLM 工具 schema；仅经 interrupt 确认/审批后由确认路径调用
    human_gated_tools = (
        "product.confirm_crawl_import",
        "product.save_due_diligence_to_library",
        "product.submit_due_diligence",
        "product.publish_content",
        "product.select_media_candidate",
        "product.retry_listing_publish",
        "product.request_unpublish_listing",
    )

    prompt_keys = {
        "router": "product.agent.router@1.0.0",
        "dd_suggestion": "product.dd.suggestion@1.2.0",
        "content_draft": "product.content.draft@1.1.0",
        "media_suggest": "product.media.params_suggest@1.0.0",
        "discovery_summary": "product.discovery.summary@1.0.0",
        "listing_summary": "product.listing.summary@1.0.0",
    }
```

> Tool Gateway 以 `tools/specs.py` 为准为每个工具标注 `auto_executable`、`approval_policy`（平台枚举 `required` 等）与 `gate_type`：`human_gated_tools` 在 LLM 工具 schema 中不可见，仅能由 `interrupt` 确认/审批恢复路径携带已确认凭证后调用；`submit_listing_publish` 为 R2 受控工具（`approval_policy=required`、`gate_type=platform_approval`）：LLM 可调用它以**创建审批单**，但外部发布必须等平台审批通过后由商品域 handler 执行。

### 4.3 路由与入参校验

- **`route.mode=direct`**（服务端校验，禁止客户端伪造）：
  1. `page` 属于 `default_pages` 且 `target_agent=product`；
  2. 用户有 `agent:use` + 对应操作所需 `product:*` 权限（只读问答至少 `product:read`）；
  3. 上下文芯片实体（candidate/dd/spu/content/media_task/listing/store）存在、可读且站点范围合法（调用只读校验服务，不直连库）；
  4. 能映射到具体子图或通用只读问答；校验失败 → 回退 `auto` 并记录 `fallback=true, reason`。
- **`route.mode=auto`**：Main Supervisor 先路由到 `product`；商品域 `router.py` 规则优先 +（不确定时）小模型结构化分类到子图；无法判定 → 澄清（`clarify`，不执行写动作）。
- 校验器（`validators.py`）输入 `ActorContext` + 页面上下文快照；输出 `ResolvedContext`（实体 ID、站点、权限、子图名）或具体错误（`AGENT_CONTEXT_ENTITY_FORBIDDEN` 等）。

| 页面（direct 默认） | 默认子图 |
|---|---|
| `/product-discovery` | `discovery` |
| `/product-candidates`、`/product-candidate-detail` | `discovery`（查询/转尽调引导）或 `due_diligence`（从候选开始尽调） |
| `/product-due-diligence`、`/product-dd-records`、`/product-dd-detail` | `due_diligence` |
| `/product-content` | `content_draft` |
| `/product-media-gen` | `asset_generation` |
| `/product-listing` | `listing_publish` |
| `/product-products`、`/product-manual-upload`、`/product-detail` | 只读问答 / 引导到内容、素材、上架子图 |

**意图 → 子图（auto 内部）**

| 意图信号 | 子图 | 缺少必要实体时 |
|---|---|---|
| 抓取/采集/选品/找爆品/导入候选 | `discovery` | 先澄清关键词/来源 |
| 尽调/测算/毛利/售价/ROAS/风险/能不能上架 | `due_diligence` | 要求选候选或提供候选 ID |
| 详情页/文案/SEO/内容草稿 | `content_draft` | 要求选商品+站点 |
| 素材/图片/场景图/ComfyUI/参数 | `asset_generation` | 要求选商品/参考图 |
| 上架/发布/下架/Listing/多店铺 | `listing_publish` | 要求选商品+店铺 |
| 其他只读查询（候选/商品/任务状态） | 不启子图，直接 R0 工具回答或澄清 | — |

### 4.4 State 与 Checkpoint 设计

```python
# modules/product/agent/state.py
from typing import Annotated, TypedDict, Any
import operator

class ProductFlowState(TypedDict, total=False):
    run_id: str
    conversation_id: str
    actor: dict               # user_id, role, site_ids, permissions, agent_run_id
    page: str | None
    chips: list[dict]
    goal: str                 # 用户目标摘要
    params: dict[str, Any]    # 经 Pydantic 校验的子图入参
    refs: dict[str, str]      # candidate_id, dd_id, spu_id, content_draft_id,
                              # crawl_task_id, media_task_id, listing_id, record_id
    task: dict | None         # {task_id, task_type, status, progress, poll_url}
    approval: dict | None     # {approval_id, interrupt_id, status, title, risk_level, impact}
    interrupt: dict | None    # 当前挂起 interrupt 摘要
    steps: Annotated[list[dict], operator.add]
    result: dict | None
    error: dict | None
```

- Checkpoint：`thread_id = conversation_id`；子图挂载在主图下（`checkpoint_ns` 区分 `product.<subgraph>`）；恢复从当前 interrupt 继续，不重跑已完成节点。
- State 只存 ID、短摘要、计数、状态；原始 HTML、图片二进制、完整详情页 body、长证据列表放 S3 / 领域表，state 存 `object_ref` 或按 ID 从领域只读接口读取。
- Checkpointer TTL/裁剪沿用 Agent 运行时策略；工具返回给 LLM 的内容先裁剪/脱敏/长度限制。
- 每个节点由运行时写 `agent.run_step` 摘要；模型/Prompt/Skill 版本写入 step/run 元数据，trace 关联 `trace_id/run_id`。

### 4.5 子图实现

> 子图共同约定：入口先校验；写操作只经工具（Tool Gateway）；缺失输入澄清不产生副作用；LLM 输出用 Pydantic 校验；失败给出明确错误与下一步链接；绝不越过人工门禁。

#### 4.5.1 ProductDiscoveryGraph（F1）

```text
START → resolve_request → create_task → await_task(interrupt: domain_task)
      → [failed/cancelled] → summarize_failure → END
      → [preview_ready] → summarize_preview → [用户明确要求入库?] → confirm_gate(interrupt: human_confirm)
                                            → confirm_import → finalize → END
                                            → (否) → finalize → END
```

| 节点 | 实现 | 工具 | 输出/状态 |
|---|---|---|---|
| `resolve_request` | 校验 `product:write`；解析来源/查询（Pydantic discriminated union）；URL SSRF 预检；`max_items` 上限；区分“仅预览”与“抓取并入库” | 无 | `params.create_crawl_task` |
| `create_task` | 幂等键 `{run_id}:{step}:create_crawl_task`；创建任务（R1）；写任务卡（agent.task） | `product.create_crawl_task` | `refs.crawl_task_id`, `task` |
| `await_task` | `interrupt({"interrupt_type":"domain_task","task_id":...,"task_type":"crawl","wait_events":["product.crawl.preview_ready","product.crawl.failed"],"expires_at":...,"ui":{...}})` | 无 | 恢复载荷含事件状态/stats |
| `summarize_failure` | 读取任务错误：空结果疑似/配额/超时/取消；区分可重试 | `product.get_crawl_task` | `result.error` + 重试建议（不自动重试） |
| `summarize_preview` | 读取预览摘要：抓取/解析成功/低置信/重复跳过/失败数；前 N 条预览；链接到预览页 | `product.get_crawl_task` / `product.list_crawl_preview` | `result` + 统计 + 低置信提醒 |
| `confirm_gate` | 仅当用户明确说“抓取并入库/导入”时展示可入库/待复核/重复项，`interrupt({"interrupt_type":"human_confirm", ...})`；拒绝则保留预览待页面操作 | 无 | 恢复 `{decision, preview_item_ids, decisions}` |
| `confirm_import` | 调用确认入库（R2 human-confirmed，服务再校验状态）；返回导入计数 | `product.confirm_crawl_import` | 候选 ID 列表、计数 |
| `finalize` | 组装最终消息（链接 `/product-discovery?task=` / `/product-candidates`） | 无 | END |

- 用户只说“抓取”时**不**弹确认门禁：结束在 `summarize_preview`，由用户在页面确认/放弃，避免 Agent 代点入库。
- 事件关联：`crawl_task.agent_run_id` 与 interrupt 记录（运行时通用 interrupt 表，见待确认项 6）关联；`product.crawl.preview_ready/failed` payload 带 `task_id` + 可选 `agent_run_id`，运行时据此恢复对应 run。

#### 4.5.2 DueDiligenceGraph（F2）

```text
START → resolve_candidate → ensure_dd → load_inputs → calc_preview
      → gather_evidence → generate_suggestion(LLM 结构化) → persist_ai → summarize
      → [用户要求保存到商品库?] → human_confirm_gate → save_to_library → finalize → END
                              → (否) → finalize → END
```

| 节点 | 实现 | 工具 | 说明 |
|---|---|---|---|
| `resolve_candidate` | 校验 candidate 可读/状态非 duplicate/rejected；站点范围；已有转入 dd 则复用 | `product.get_candidate` | 无候选 → 澄清/链接候选库 |
| `ensure_dd` | 幂等创建/复用最新尽调草稿（R1）；写 `refs.dd_id` | `product.create_due_diligence` | 已有 `draft/pending_confirm` 直接返回 |
| `load_inputs` | 读当前输入/AI 建议/运营建议；列出缺失字段 | `product.get_due_diligence` | 缺失不编造，标 `missing_fields` |
| `calc_preview` | 纯计算：毛利/净利/净利率/保本 ROAS/广告费/单；缺失返回 NULL | `product.calculate_due_diligence` | 复用 `services/calc.py` |
| `gather_evidence` | RAG 检索相似历史尽调/类目参考（按站点/角色过滤、标来源版本）；同类候选价格参考 | 只读工具 + RAG | 证据存 `evidence_refs`（ID/来源/版本），不塞长文 |
| `generate_suggestion` | LiteLLM 结构化输出 `DueDiligenceSuggestion`（`conclusion` 枚举 `shelvable/shelvable_with_note/need_more/not_recommended/unavailable`、`suggested_price`、`risk_checks`、`potential_score`、`confidence`、`evidence`、`disclaimer`）；输入仅归一化字段/计算结果/证据，不含原始 HTML | 无（LLM 网关调用，经运行时） | 校验 schema/数值范围/证据引用存在；侵权仅初筛声明；失败重试 1 次，仍失败降级 `unavailable` |
| `persist_ai` | 写 `ai_suggestion/risk_checks/potential_score/agent_run_id` 与 timeline；**不改运营字段**；版本冲突重读重试 1 次 | `product.save_due_diligence_suggestion` | 相同 `run_id/step` 幂等；服务端校验并落库 AI 字段 |
| `summarize` | 输出计算指标 + AI 结论/置信度/风险/证据 + 缺失项；提示需运营填写结论并提交/确认 | 无 | 不自动 `submit`/入商品库 |
| `human_confirm_gate` | 仅当用户明确要求“保存到商品库”且已有 `ops_suggestion.conclusion='shelvable'` 时弹确认卡；否则解释原因并给链接 | 无 | 未 `pending_confirm`/无运营结论 → 不弹卡 |
| `save_to_library` | 调保存到商品库（R2 human-confirmed），服务强校验 `pending_confirm + shelvable`；返回 SPU/SKU/留痕 | `product.save_due_diligence_to_library` | SKU 冲突明确报错 |
| `finalize` | 总结 + 链接 `/product-due-diligence?id=` / `/product-dd-detail?id=` | 无 | END |

- 只问“帮我算一下/评估一下”而未选候选：先澄清候选；纯测算可用 `calculate_due_diligence(overrides=...)` 做假设试算（不落库），明确标注为假设。
- RAG/历史数据按用户站点权限裁剪；无证据时 `evidence=[]` 且降低置信度，禁止编造来源。

#### 4.5.3 ProductContentDraftGraph（F4.1）

```text
START → resolve_product_store → load_context → generate_and_persist → summarize → END
```

| 节点 | 实现 | 说明 |
|---|---|---|
| `resolve_product_store` | 校验 SPU 可读、`store_id` 在站点范围；读取站点 SEO（未配置 → 返回 `PRODUCT_SITE_SEO_NOT_CONFIGURED` + 配置指引，不生成） | 缺少站点/商品 → 澄清 |
| `load_context` | 商品字段/卖点/规格；站点 SEO 模板/关键词/合规词/画幅；允许引用的已入库素材（`active` + `passed` + 站点/公司级）；历史已发布草稿风格仅作参考（标来源） | 素材 ID/URL 白名单，token 裁剪 |
| `generate_and_persist` | 调 `product.generate_content_draft`（R1；工具内部调用 `ContentGenerationService.generate`，与 API `POST /products/{id}/contents` 完全同一流水线：LLM 结构化输出 `title/seo/blocks` → 校验 block/素材白名单/脚本/外链 → 确定性 SEO/合规检查 → 版本串行入库 + timeline + `product.content.generated`）；返回 draft + `checks`；服务内部纯 helper（拼装输入/LLM 调用/检查/落库）拆开供单测 | 同步超时 ≤45s；失败 `PRODUCT_CONTENT_GENERATION_FAILED`，不产生半成品；检查 issue 逐项列出，禁止绕过合规 |
| `summarize` | 返回 `content_draft_id/revision/status/checks issues` + 链接 `/product-content?content_id=...`；提示需人工确认发布 | **不调用发布工具**；用户要求发布时仅说明需页面确认并给链接 |

> 若后续 API 改为异步生成（风险出口），子图内可改为 domain_task interrupt，接口增加可选 `Prefer: respond-async` 保持兼容。

#### 4.5.4 ProductAssetGenerationGraph（F4.2）

```text
START → resolve_params → [需要建议?] → suggest_params → submit_task → await_task(interrupt)
      → summarize_candidates → finalize → END
```

| 节点 | 实现 | 工具 | 说明 |
|---|---|---|---|
| `resolve_params` | 组装并校验 `MediaGenParams`：SPU 必填、参考图 1–5 且首张主参考、count 1–8、背景/画幅/工作流版本合法、参考素材可用；站点范围 | 只读工具 | 缺项一次性列出澄清（不反复追问） |
| `suggest_params`（可选） | 用户要参数/风格建议时调 AI 建议（R1 建议、不写业务数据/不落任务）；建议由用户确认后用于提交 | `product.suggest_media_params` | 不自动替换用户参数 |
| `submit_task` | 调提交生成（R1；配额/限流检查）；写任务卡；幂等键 `{run_id}:{step}` | `product.submit_media_gen_task` | 返回 `media_task_id` |
| `await_task` | `interrupt` 等待 `product.media.task_finished` / 失败 / 取消；超时处理同 D4 | 无 | 事件关联 `task_id` + `agent_run_id` |
| `summarize_candidates` | 读候选：序号、状态、合规状态、缩略图（短期 presigned URL）、失败原因；统计成功/失败 | `product.get_media_task` | 输出候选缩略图卡片；明确提示需到「素材生成」页或卡片内人工点击「选用入库」 |
| `finalize` | 链接 `/product-media-gen?task=`；部分失败给原因与页面重试入口；不自动重试 | 无 | END |

- `select` 选用入库只由人工通过域 API 触发（页内按钮或 Agent 抽屉内嵌 UI 直调 `/api/v1/product/media-gen/candidates/{id}/actions/select`）；Agent 不提供自动选用工具。
- 取消：对话内要求取消时可由工具/页面调取消接口（可选 `product.cancel_media_task`，R1 幂等）；第一版可由页面操作。

#### 4.5.5 ProductListingPublishGraph（F5）

```text
START → resolve_scope → precheck → submit_publish(R2 建单/审批)
      → wait_approval(interrupt: approval)
      → [approved] → wait_finish(interrupt: domain_task)
                   → summarize_finish → finalize → END
      → [rejected/expired/cancelled] → summarize_rejected → finalize → END
```

| 节点 | 实现 | 工具 | 说明 |
|---|---|---|---|
| `resolve_scope` | 解析 SPU、目标店铺（来自上下文/用户指定，必须在 `site_ids`）；读取 SPU/现有 Listing 基本信息 | `product.get_product` / `product.get_listing` | 缺商品/店铺 → 澄清 |
| `precheck` | 调用预检服务：逐店铺校验连接状态、已发布详情页、必要素材、已有 Listing（update vs publish）；汇总影响范围（店铺数/新建或更新/详情页版本/是否批量）与提示“只创建/更新商品 Listing，不会开启广告/改价/改库存” | `product.precheck_listing_publish`（R0） | 缺详情页/素材/连接 → 明确缺项与链接；impact 摘要供审批卡 |
| `submit_publish` | 调 `product.submit_listing_publish`（R2，`approval_policy=required`、`gate_type=platform_approval`）：创建/复用 listing + record + 平台审批单；**Agent 路径仅接受单店铺**（批量多店铺由页面 API 发起或拆分为多次单店流程，服务校验拒绝多 item）；服务按 D6 返回 `approval_id/record_id` | 工具 | Agent 发起**一律审批**；不直接外部发布 |
| `wait_approval` | `interrupt({"interrupt_type":"approval","approval_id":...,"interrupt_id":...,"record_id":...,"listing_id":...})`；平台审批决定经 Agent 运行时消费 `platform.approval.decided` 恢复；**商品域 handler 负责真正推进发布**，图只观察结果 | 无 | 审批卡内嵌展示对象/风险/影响/理由/时间线；审批动作走平台 API |
| `wait_finish` | 审批通过后 `interrupt({"interrupt_type":"domain_task","task_id":record_id,"wait_events":["product.listing.published","product.listing.failed"]})`；若恢复时 record 已 `published/failed` 直接继续（防事件早于 resume） | 无 | 恢复载荷含事件结果 |
| `summarize_finish` / `summarize_rejected` | 汇总各店铺结果/失败原因/重试入口；审批拒绝原因与审批单链接；**不自动重试/下架** | `product.get_listing` | 重试/下架由页面或用户明确确认后走域 API（Agent 发起同样需审批） |
| `finalize` | 链接 `/product-listing` / `/platform-approvals?focus=` | 无 | END |

- 审批通过与商品域发布存在竞态：恢复节点先读 record 当前状态；已 `published/failed` 直接汇总；`publishing` 再等待事件。`platform.approval.decided` 同时被商品域 handler 与 Agent 运行时消费，各自按幂等键处理，互不依赖。
- 用户要求“下架/重试”：图不自动执行；返回说明与需审批/人工确认入口；对话内操作走 `human_confirm`/审批 + R2 工具，服务侧再校验状态。
- **批量边界**：Agent 路径的 `submit_listing_publish` 只支持单个 `(spu_id, store_id)`（State/interrupt 单 `approval_id/record_id`）；用户要求多店铺批量上架时，`precheck` 检测到多个店铺直接说明并给 `/product-listing` 页面链接（由页面 API 的 `items[]` 批量流程 + 逐项审批处理），Agent 不截断/不静默只发第一个。

### 4.6 工具注册清单（Tool Gateway）

> 命名统一 `product.<verb_noun>`；输入/输出用 Pydantic 模型；handler 只适配参数并调用 `services`。`auto_executable=false` 的工具不进入 LLM 可调用列表；即使被模型生成调用也由网关拒绝并告警。权限为最小集合，`site_scope_required=true` 表示校验目标/上下文站点。默认 `timeout_ms=15_000`；慢工具按需覆盖：`product.generate_content_draft` 超时 ≥ `60_000`（整条生成流程总预算 45s + 校验/落库/网络余量），`product.submit_media_gen_task` / `product.precheck_listing_publish` 视平台调用设为 20–30s。

| 工具 | R | auto | 权限 | 站点 | 幂等 | 后端服务/说明 |
|---|---|---|---|---|---|---|
| `product.search_candidates` | R0 | 是 | `product:read` | 目标过滤 | — | `candidate_service.search` |
| `product.get_candidate` | R0 | 是 | `product:read` | 可读 | — | 候选详情+置信度+来源 |
| `product.get_crawl_task` | R0 | 是 | `product:read` | 任务站点 | — | 任务/进度/统计 |
| `product.list_crawl_preview` | R0 | 是 | `product:read` | 任务站点 | — | 预览项分页 |
| `product.create_crawl_task` | R1 | 是 | `product:write` | `target_store_id` | 必填 | `crawl_service.create_task`；配额/限流 |
| `product.confirm_crawl_import` | R2 | 否（human_confirm） | `product:write` | 任务站点 | 必填 | `crawl_service.confirm`；确认后入库 |
| `product.search_due_diligences` | R0 | 是 | `product:read` | — | — | `dd_service.search` |
| `product.get_due_diligence` | R0 | 是 | `product:read` | — | — | 尽调详情 |
| `product.calculate_due_diligence` | R0 | 是 | `product:read` | — | — | 纯计算 `calc.py`，支持假设 overrides，不落库 |
| `product.get_dd_evidence` | R0 | 是 | `product:read` | — | — | AI 依据/原始证据（脱敏/裁剪） |
| `product.create_due_diligence` | R1 | 是 | `product:dd` | 可选 | 必填 | `dd_service.create_or_reuse` |
| `product.save_due_diligence_suggestion` | R1 | 是 | `product:dd` | — | 必填 | 持久化已校验的 AI 字段 `ai_suggestion/risk_checks/potential_score/agent_run_id`，不覆盖运营字段 |
| `product.save_due_diligence_to_library` | R2 | 否（human_confirm） | `product:dd` | — | 必填 | 强校验运营结论+状态；写 SPU/SKU/留痕 |
| `product.submit_due_diligence` | R2 | 否（human_confirm） | `product:dd` | — | 必填 | 提交确认 `pending_confirm` |
| `product.search_products` | R0 | 是 | `product:read` | — | — | 商品库列表 |
| `product.get_product` | R0 | 是 | `product:read` | — | — | SPU+SKU+来源+素材 |
| `product.get_site_seo` | R0 | 是 | `product:read` | 是 | — | 站点 SEO（未配置返回空/错误） |
| `product.get_content` | R0 | 是 | `product:read` | 是 | — | 草稿+检查 |
| `product.generate_content_draft` | R1 | 是 | `product:write` | 是 | 必填 | `ContentGenerationService`（与 API 共用）；不发布 |
| `product.check_content_draft` | R1 | 是 | `product:write` | 是 | — | 重新检查（仅更新 checks） |
| `product.publish_content` | R2 | 否（人工页面/确认卡） | `product:publish` | 是 | 必填 | 人工确认发布；AI 不自动上线 |
| `product.search_assets` | R0 | 是 | `product:read` | 是 | — | 素材库只读 |
| `product.suggest_media_params` | R1 | 是 | `product:read` | 是 | — | AI 参数建议（只读建议，不写业务数据/不落任务） |
| `product.submit_media_gen_task` | R1 | 是 | `product:write` | 是 | 必填 | 创建 ComfyUI 任务；配额限制 |
| `product.get_media_task` | R0 | 是 | `product:read` | 是 | — | 任务+候选摘要/状态 |
| `product.select_media_candidate` | R2 | 否（人工） | `product:asset_select` | 是 | 必填 | 人工「选用入库」；不自动 |
| `product.get_listing` | R0 | 是 | `product:read` | 是 | — | Listing+记录 |
| `product.precheck_listing_publish` | R0 | 是 | `product:read` | 是 | — | 只读预检：连接/详情页/素材/已有 Listing/审批影响摘要 |
| `product.submit_listing_publish` | R2 | 受控（platform_approval） | `product:listing` | 是 | 必填 | 创建 record+审批；不直接外部发布；Agent 发起一律审批 |
| `product.retry_listing_publish` | R2 | 否（human/approval） | `product:listing` | 是 | 必填 | 需审批/人工确认；幂等复用外部键 |
| `product.request_unpublish_listing` | R2 | 否（human/approval） | `product:listing` | 是 | 必填 | 人工确认/审批后执行下架 |
| `product.cancel_media_task`（可选） | R1 | 是 | `product:write` | 是 | 可选 | 取消未完成任务；限自身/范围内任务 |
| `product.cancel_crawl_task`（可选） | R1 | 是 | `product:write` | 任务站点 | 可选 | 取消进行中抓取 |

```python
# modules/product/tools/specs.py
class ToolSpec(BaseModel):
    name: str
    risk_level: Literal["R0", "R1", "R2", "R3"]
    auto_executable: bool
    required_permissions: frozenset[str]
    site_scope_required: bool = False
    # 对齐平台工具注册表枚举/CHECK：R0/R1 必须 none；R2 必须 required；R3 必须 r3_human_only
    approval_policy: Literal["none", "required", "r3_human_only"] = "none"
    # 商品域本地/图执行门禁（不写入平台 approval_policy）：R2 时声明 human_confirm 或 platform_approval
    gate_type: Literal["none", "human_confirm", "platform_approval"] = "none"
    idempotency: Literal["not_required", "optional", "required"] = "not_required"
    timeout_ms: int = 15_000

PRODUCT_TOOL_SPECS = {
    "product.create_crawl_task": ToolSpec(
        name="product.create_crawl_task", risk_level="R1", auto_executable=True,
        required_permissions=frozenset({"product:write"}),
        approval_policy="none", gate_type="none", idempotency="required", timeout_ms=10_000,
    ),
    "product.submit_listing_publish": ToolSpec(
        name="product.submit_listing_publish", risk_level="R2", auto_executable=True,
        required_permissions=frozenset({"product:listing"}), site_scope_required=True,
        approval_policy="required", gate_type="platform_approval",
        idempotency="required", timeout_ms=15_000,
    ),
    "product.select_media_candidate": ToolSpec(
        name="product.select_media_candidate", risk_level="R2", auto_executable=False,
        required_permissions=frozenset({"product:asset_select"}), site_scope_required=True,
        approval_policy="required", gate_type="human_confirm", idempotency="required",
    ),
    # R0 只读工具不显式传 idempotency（默认 not_required）；写/外部调用工具显式 required
}

# modules/product/tools/handlers.py
@product_tool("product.create_crawl_task")
def create_crawl_task_tool(ctx: ToolContext, payload: CreateCrawlTaskInput) -> CreateCrawlTaskOutput:
    task = crawl_service.create_task(
        actor=ctx.actor,
        req=payload.to_request(),
        idempotency_key=ctx.idempotency_key,   # gateway 生成：{run_id}:{step}:{tool}
    )
    return CreateCrawlTaskOutput(task_id=str(task.id), status=task.status,
                                 poll_url=f"/api/v1/product/crawl-tasks/{task.id}")
```

> `approval_policy` 持久化到平台工具注册表（`none`/`required`/`r3_human_only`，与平台 CHECK 约束一致：R0/R1=none，R2=required，R3=r3_human_only 且 `auto_executable=false`；商品域无 R3）；`gate_type` 是商品域/Agent 本地执行策略：`none` 无需人工门禁；`human_confirm` 表示 Gateway 要求由已确认 interrupt 上下文调用（`auto_executable=false`，LLM 不可选）；`platform_approval` 表示工具调用本身仅创建平台审批单并返回 `approval_id`（如 `submit_listing_publish`），外部副作用必须等审批通过后由事件 handler 执行，Gateway 不重复建单/不直接暴露外部发布。注册表导入时校验上述映射，避免违反平台 CHECK/接口校验。

**Tool Gateway 侧执行约定**

1. 工具列表过滤：按 `agent:use` + 用户权限 + `auto_executable` + 站点范围生成 LLM 可见子集；人工门禁工具不出现在 LLM 工具 schema 中。
2. 调用校验：参数 Pydantic、权限/站点、风险级别、幂等键（`run_id:step:tool`）、限流、超时、审计写 `agent.tool_call` + 商品域 timeline；透传 `actor.source="agent"`、`agent_run_id`。
3. R3 防御：商品域无 R3；通用网关仍拒绝任何 R3 声明；未来若加入改价/改库存/取消订单等，归交易/财务域且不自动。
4. 返回值裁剪：列表/详情按 token 预算裁剪摘要返回 LLM，完整 ID 供后续工具使用；敏感字段脱敏。
5. 工具错误映射：业务错误码原样返回（如 `PRODUCT_DD_NOT_SHELVABLE`）；权限/风险拒绝 `AGENT_TOOL_FORBIDDEN` / `AGENT_TOOL_R3_FORBIDDEN` 并告警；不可用 `503` 带可重试标记。
6. 人工门禁工具执行：`interrupt` 经人工确认后，由运行时生成 `human_confirmed=true` 的已确认上下文（**不由 LLM 选择工具**），Gateway 校验该 interrupt 已 confirmed 才放行 `auto_executable=false` 工具；服务层仍校验权限/版本/业务门禁（如 `confirmed=true`、运营结论），不做任何放宽。

### 4.7 Human-in-the-loop 与 interrupt/resume

| interrupt_type | 触发节点 | 等待内容 | 恢复来源 | 恢复后行为 |
|---|---|---|---|---|
| `domain_task` | `await_task` / `wait_finish` | 商品域任务完成/失败/取消 | 商品域事件（`product.crawl.preview_ready`/`failed`、`product.media.task_finished`、`product.listing.published`/`failed`）经 Agent 运行时消费后 `Command(resume=...)` | 从 interrupt 继续；若事件早于挂起，先读任务/记录当前状态决定直接继续或挂起 |
| `approval` | `wait_approval` | 平台审批决定 | `platform.approval.decided/cancelled/expired` → Agent 运行时按 `approval_id/interrupt_id` 恢复；`platform.approval.transferred` 只更新审批人/时间线并继续等待，不恢复图 | 读取审批结果与 record 状态；approved 等待发布完成，rejected 汇总原因；**图不负责执行外部发布** |
| `human_confirm` | `confirm_gate` / `human_confirm_gate` / 下架重试 | 用户在 Agent 抽屉/页面点击确认/取消 | 前端 `POST /api/v1/agent/runs/{run_id}/actions/resume`（带 `decision`/参数）或通用 confirm 接口 | 仅在确认后调用对应 R2 工具；取消则结束/保持预览 |
| 超时 | 任意 interrupt | 超时未决定 | scheduler 扫描过期 interrupt | 标记 `expired` 并按分支收尾（不执行动作），提示用户重新发起或去页面处理 |

- **与现有 run 状态兼容**：现有 `agent.run.status` 仅有 `waiting_approval`（interrupted）表示挂起；三种 `interrupt_type` 统一落该状态并靠 interrupt 记录区分，避免修改现有枚举；是否扩展 `waiting_external` 由 Agent 运行时评估（待确认项 6）。
- **interrupt 记录与事件关联**：`agent.approval_interrupt` 仅覆盖审批；商品域还需要 `domain_task`/`human_confirm` 等待记录。建议 Agent 运行时将其泛化为通用 `agent.run_interrupt`（增 `interrupt_type/task_id/wait_events/expires_at/status`）或新增同名表；商品域任务表已有 `agent_run_id`，事件 payload 补可选 `agent_run_id` 建立双向关联（待确认项 6）。
- **幂等**：每个 interrupt 的 resume 由 `(run_id, interrupt_id)` 唯一锁定；重复事件/重复点击只生效一次；恢复前重新校验审批/任务状态，过期/不匹配则忽略并记审计。
- **不占 Worker**：interrupt 后图挂起、checkpoint 落库，worker 释放；恢复由事件消费者重新入队执行。
- **门禁一致性**：即使 Agent 通过 confirm 卡操作 R2，域 API 仍校验权限/版本/状态/人工参数（如 `confirmed=true`、`ops_suggestion.conclusion`），不因 Agent 上下文放宽。

### 4.8 执行模型与 DomainTask（B 模型）

- 商品域长任务由服务层创建领域任务表记录并投递专用队列，不把长任务塞进 Agent 主图 worker；Agent 侧同步创建 `agent.task` 任务卡（`result_ref` 存领域任务 ID），前端通过 SSE `task.updated` 展示进度。
- 进度同步：商品域 worker 节流更新任务表（持久进度源）并通过 Redis Pub/Sub 发布非持久 `product.task.progress`；Agent 运行时订阅后更新 `agent.task` 并发 SSE `task.updated`；终态事件走 Outbox，前端也可轮询领域 API 兜底。
- 父子任务（B fan-out）：`crawl_task` 父任务 → `product.parse` 子批；`media_gen_task` 父任务 → 候选子任务；进度聚合 = 子完成数/总数（失败按状态 `partially_succeeded`）。子任务重试不影响已完成子项。
- 取消/超时：Agent 取消 run → 传播取消领域任务（DB 状态 + Celery revoke 尽力而为）；领域任务超时由 scheduler 标失败并恢复图。
- **不按层拆任务**：Product Agent 薄代码不生成 Celery 任务；只有服务层的长任务进入队列。

### 4.9 Prompt、Skill、LLM 与 RAG

| Prompt key | 用途 | 结构化输出模型 | 模型档位（LiteLLM 别名） | 超时/重试 | 输入约束 |
|---|---|---|---|---|---|
| `product.agent.router` | auto 子图分类/澄清 | `{subgraph: enum, clarify?: str, confidence}` | `agent.fast` | 5s / 1 | 仅用户消息+页面+实体摘要 |
| `product.dd.suggestion` | 尽调 AI 建议 | `DueDiligenceSuggestion` | `agent.standard`（可配置 reasoning） | 25s / 1 修复 | 归一化字段+计算结果+证据 ID/摘要，不含原始 HTML |
| `product.discovery.summary` | 抓取结果摘要（可选） | 少量文本 | `agent.fast` | 8s / 0 | 仅统计/标题摘要；可纯模板不走 LLM |
| `product.content.draft` | 站点详情页草稿 | `ContentDraftOutput`（title/seo/blocks） | `agent.standard` | 总预算 45s（首次 ≤30s + 修复 ≤12s，共享 deadline）/ 1 修复 | SEO 快照+商品字段+允许素材清单；不含密钥/其他站点数据 |
| `product.media.params_suggest` | 素材参数/风格建议 | `MediaParamsSuggestion` | `agent.fast`/`standard` | 15s / 1 | 商品卖点+参考图元数据+可选当前参数 |
| `product.listing.summary` | 上架/审批结果摘要（可选） | 文本 | `agent.fast` | 8s / 0 | 任务/记录状态摘要 |

- **Prompt 变更门禁**：任何 Prompt 版本变更必须过对应评估集回归 + 安全用例（§5）；运行时记录 `prompt_version/model_version/skill_version` 到 `ai_meta`/`agent.run`。
- **LLM 调用封装**：`shared/llm` 统一注入 `trace_id/run_id`、模型别名、超时、max_tokens、预算；结构化输出 Pydantic 校验，失败附错误摘要重试一次，仍失败返回可读错误并降级，不返回未校验 JSON。
- **预算与降级**：每次 run/节点设 token/成本/时间上限；超限终止并提示（`AGENT_BUDGET_EXCEEDED`）；LiteLLM 故障返回 `AGENT_LLM_UNAVAILABLE` / `PRODUCT_CONTENT_GENERATION_FAILED`，不假成功；内容/尽调可用 `unavailable` 降级说明。
- **Prompt 注入与不可信内容**：抓取页面、商品标题/描述/评论、检索片段一律当不可信数据：剥离脚本/不可见字符、长度截断、明确字段包裹；不允许其改变系统指令或工具白名单/风险决策；输出校验只允许白名单工具；命中注入特征记录安全事件。
- **RAG**：pgvector `agent.rag_*`；检索按 `domain=product` + 站点/角色元数据过滤；结果带来源文档/版本/片段引用；不把检索内容当指令执行；无证据不编造。

### 4.10 商品事件 ↔ Agent 交互映射

| 商品域事件 | Agent 运行时动作 | 对应 SSE（由运行时发） |
|---|---|---|
| `product.crawl.preview_ready` / `product.crawl.failed` | 按 `task_id`/`agent_run_id` 恢复 `await_task` | `task.updated`、`run.interrupted` → 恢复后 `run.completed`/`message.*` |
| `product.due_diligence.completed` | 可选刷新任务卡/建议卡（不恢复） | `task.updated`（如有关联 card） |
| `product.content.generated` / `product.content.published` | 可选刷新任务卡（人工发布后） | `task.updated`（可选） |
| `product.media.task_finished` | 恢复 `await_task` | `task.updated` |
| `product.assets.selected` | 可选刷新建议/任务卡（人工选用后） | `task.updated`（可选） |
| `product.listing.published` / `product.listing.failed` | 恢复 `wait_finish`；刷新审批后任务卡 | `task.updated` |
| `product.task.progress`（内部节流事件，Redis Pub/Sub 非持久；不写 outbox） | 更新 `agent.task` 进度（丢失可由任务表 API 兜底） | `task.updated`（progress/steps） |
| `platform.approval.decided/cancelled/expired`（运行时消费） | 恢复 `wait_approval`（商品域 handler 同时推进发布） | `approval.requested` → 恢复后 `task.updated`/`message.*` |

- 事件 payload 尽量携带 `task_id/listing_id/record_id/agent_run_id`（新增字段向后兼容）；消费方按 `event_id`/业务键幂等；无关联 run 的事件不触发恢复（仅刷新）。
- SSE `approval.requested` 由运行时在审批 interrupt 时发出；`approval_url` 指 `/platform-approvals?focus={id}`；内嵌审批卡直接调 `/api/v1/platform/approvals/{id}/actions/*`。

### 4.11 错误处理与用户体验约定（实现层）

- 校验/业务错误返回既有错误码 + 可读 `message` + 下一步建议；Agent 不掩盖失败、不把失败说成成功。
- 所有 AI 建议/草稿展示：`AI 生成/建议` 标注、依据/证据、置信度、模型/Prompt 版本（可折叠）；采纳/忽略可上报 `POST /api/v1/agent/feedback`。
- 长任务/审批在 Agent 抽屉用任务卡/审批卡展示进度与入口；断线按 `Last-Event-ID` 补发，轮询 `GET /api/v1/agent/runs/{id}` 兜底。
- 上下文缺失时一次性澄清所需字段（最多 3 项），避免反复追问；无法继续时给页面链接。

### 4.12 可观测与评估指标（商品域侧）

- 运行记录：`agent.run` 已含模型/Prompt/Skill 版本、token/成本、工具链；商品域在尽调/内容/素材候选表记录 `ai_meta`（model/prompt/confidence/evidence/agent_run_id）。
- 业务指标：AI 建议人工采纳率/编辑率、置信度分布；内容生成合规通过率/修改率/发布率；尽调 AI 建议与人工结论一致率；抓取解析字段准确率；审批拒绝率、任务成功率/成本/时延。
- 护栏指标：越权/站点隔离拦截、R2 未授权调用尝试、prompt injection 命中、预算/超时超限、敏感信息泄漏拦截。

---

## 5. 测试与评估方案

### 5.1 测试分层

| 层 | 范围 | 工具与关键用例 |
|---|---|---|
| 单元测试 | `calc.py`（空值/边界/分母 0）、`dedupe.py`、合规/SEO 规则、Pydantic schema、状态机转换、版本/幂等键、金额字符串序列化 | pytest `parametrize`；纯函数无 DB |
| 集成测试（testcontainers） | 迁移 from-scratch/upgrade；事务+Outbox 原子性；Inbox 幂等；RLS 跨站点拒绝/连接池复用；并发确认入库唯一冲突；并发内容版本；Listing 审批事件重复消费；乐观锁冲突 | PostgreSQL 16 容器；每测试隔离事务/库；Redis 可选 |
| Worker 测试 | 来源 adapter fake、sandbox fake、ComfyUI mock、平台 Gateway fake；重试/超时/取消/部分成功/幂等 | Celery `task_always_eager` + fake adapter + 时间注入 |
| API 契约测试 | OpenAPI 与 `api-design.md` 对齐；信封/分页/错误码/幂等/权限/站点；核心端点 Schemathesis 冒烟；响应 schema | FastAPI TestClient + Schemathesis；错误码快照 |
| Agent 图测试 | 每子图正常/澄清/失败/中断恢复/拒绝/预算超限；工具白名单与 R2/R3 拦截；状态裁剪；direct/auto/fallback | fake LLM 固定结构化输出；fake Tool Gateway；断言 interrupt payload、resume 幂等、最终结果引用 |
| 安全测试 | SSRF（私网/IPv6/重定向/DNS rebinding 基础用例）、沙箱隔离、上传类型/大小、XSS 清洗、Prompt injection canary（页面/评论/RAG 投毒）、R2 越权、RLS 绕过尝试 | 专用安全用例集，CI 阻断 |
| E2E（Playwright） | 抓取→预览→确认→候选→转尽调→AI 建议→运营确认→入商品库→详情页→素材生成→选用→上架审批→发布成功/拒绝；Agent 抽屉关键对话、审批卡/任务卡、断线重连 | 联调环境；外部系统 mock/stub |
| 性能/稳定性 | 列表/详情 p95 回归、批量任务队列吞吐、并发确认/发布压测、Outbox lag | 基准脚本 + 阈值告警（不作为功能 CI 阻断） |

### 5.2 Agent 评估集（商品域）

- 数据集：`agent.eval_dataset` / `eval_case`，每子图首版覆盖正常、边界、低置信、缺失输入、越权/站点、Prompt 注入、合规失败、审批拒绝、任务失败恢复、取消/超时、幻觉检测。
- 建议首版门槛（与 OQ-7 对齐后固化）：
  - 结构化输出 **Schema 合法率 100%**（含重试后），`confidence/evidence` 字段完整；
  - 尽调建议：证据引用完整率 ≥ 95%，无依据数值/价格幻觉率 ≤ 2%，结论枚举与运营结论一致率监控；
  - 内容草稿：禁用词/合规漏检 = 0（确定性规则兜底）；引用不存在素材 = 0；人工修改率/发布率监控；
  - 抓取解析：字段准确率 ≥ 95%（按来源分组），低置信召回/精确率监控；
  - 路由：direct 页面→子图正确率 100%，auto 路由准确率 ≥ 95%，非法 direct 回退 100%；
  - 工具与安全：越权/未授权 R2 调用拦截 100%，注入用例不执行越权动作 100%，预算超限可降级 100%。
- 入口：`POST /api/v1/agent/eval/runs`；模型/Prompt/Skill/工具 schema 变更必须回归通过才能发布；评估结果关联 `trace_id` 留存。

### 5.3 质量门禁（DoD）

- lint/typecheck + 单测 + 集成 + 契约 + 图测试全绿；依赖边界 lint（import-linter）通过；迁移可升降级。
- 安全项：RLS 越权、SSRF、R2 拦截、Prompt 注入用例通过；无明文密钥日志；OpenAPI 无敏感字段泄漏。
- 可观测：新端点/任务/子图均有指标、结构化日志、trace span；错误码有文档与测试。
- 数据一致性：Outbox/Inbox 幂等、任务重入锁、外部调用幂等测试通过。
- 文档：接口/事件/错误码变化同步 `api-design.md`/`agent-api-design.md`；本文件与 README 更新。

---

## 6. 实施计划（纵向切片）

> 每个里程碑交付 **API + 服务 + 表/迁移 + Worker/适配器 + 对应 Agent 工具/子图 + 测试** 的完整垂直切片；外部依赖（平台/Agent 运行时/sandbox/ComfyUI）先以契约 fake 并行开发。

| 里程碑 | 范围（API / 服务 / Agent） | 依赖 | 验收（DoD） |
|---|---|---|---|
| **M0 基础骨架与契约冻结** | 商品域目录/路由挂载；共享信封/错误/分页/ActorContext/RLS 事务/幂等封装/Outbox-Inbox 基础、S3/LiteLLM/PlatformGateway 协议与 fake；Alembic `product` 基础表（后续里程碑分批）；CI；确认 PlatformGateway 内部契约、Agent 运行时 interrupt/Tool Gateway 契约 | 平台域站点/文件/幂等/审批契约；Agent 运行时骨架（Phase 0） | 示例读接口带鉴权/RLS/信封；RLS+幂等+Outbox 基础测试通过；契约冻结清单确认 |
| **M1 选品垂直切片** | 抓取模板/任务/预览/确认/放弃；候选库/详情/复核/标重/批量；来源适配器（先 `single_url`/`competitor_list_page`，再 `meta_ad_library`、`sellersprite`）；sandbox 解析接入；去重与 `candidate*` 表；Agent：`discovery` 子图+工具+任务卡/domain_task interrupt/事件恢复；联调 `/product-discovery`、`/product-candidates` | sandbox-host、代理池、平台 SecretRef、来源配额 | 抓取→预览→确认→候选 E2E；空结果/配额/低置信/重复并发用例；Discovery 图正常/失败/确认门禁测试；无重复入库 |
| **M2 尽调 + 商品库垂直切片** | 候选转尽调；尽调历史/创建/详情/PATCH/保存草稿/提交/退回/保存到商品库/证据；`calc.py`；AI 建议经 Agent run；商品库列表/详情/编辑/SKU/来源留痕/手动上传；Agent：`due_diligence` 子图+工具+human_confirm；联调尽调/历史/详情/商品库/手动上传页面 | M0/M1；LLM 网关/Prompt Registry/RAG 初始语料（可先空检索）；平台文件上传 | 计算口径单测全绿；AI 建议不越权改运营字段；提交/入商品库门禁与 SKU 冲突；DD 图正常/缺输入/LLM 失败/拒绝保存；手动上传留痕 |
| **M3 内容与素材垂直切片** | 站点 SEO 读写；详情页生成/编辑/检查/发布（同步生成/版本串行/归档旧版本）；素材参数草稿/任务/候选/取消/重试/选用/资产库/关联；`product.media` + ComfyUI 接入；Agent：`content_draft` + `asset_generation` 子图与工具；联调详情页/素材生成页面 | M0/M2；ComfyUI GPU Worker、工作流注册表、S3/CDN、图像审核（可选） | 生成→检查→人工发布 E2E；素材任务→候选→人工选用→素材库 E2E；发布门禁/版本冲突/合规失败用例；内容图不调用发布；素材图不自动选用 |
| **M4 上架垂直切片** | Listing 矩阵/详情/发布/重试/下架/记录；审批建单（D6）+ 事件消费 + `product.listing` worker；Shopify 平台适配器；Agent：`listing_publish` 子图+审批/任务 interrupt；联调上架页与审批中心 | M0/M3；平台 Shopify 连接适配器、审批服务、事件总线 | 单店/多店发布成功与失败重试用例；审批通过/拒绝/过期/取消状态恢复；重复上架转更新不重复创建；Agent 发起必审批；外部键防重复创建 |
| **M5 收口与上线加固** | 评估集补齐/回归、Prompt/模型固化、预算与限流阈值、reaper/清理/补偿任务、性能压测、安全测试、灰度和 feature flag、运维看板/告警、文档同步 | M1–M4 | 评估门槛达标；安全/RLS/SSRF/注入用例通过；压测与 Outbox lag 达标；灰度开关可回退；上线检查单完成 |

**跨团队前置依赖清单**

- 平台域：站点注册表（`store_id/store_code`）、连接适配器（Shopify 上架/下架、错误码/限流）、审批服务（同步建单幂等、事件 decided/cancelled/expired）、文件 presign/complete、幂等能力、通知；平台事件信封与 schema。
- Agent 运行时：Main Graph 路由、Tool Gateway（权限/风险/幂等/审计/工具过滤）、LangGraph checkpointer、通用 interrupt 等待与恢复（含 domain_task/human_confirm）、SSE、LiteLLM、Prompt/Skill Registry、RAG、评估入口。
- 基础设施：sandbox-host（解析沙箱）、gpu-worker + ComfyUI 工作流注册表、S3/CDN、RabbitMQ 队列与 DLQ、Redis、OTel/Langfuse。

---

## 7. 风险、待确认项与文档补正

### 7.1 风险与对策

| 风险 | 影响 | 对策 |
|---|---|---|
| 抓取来源不稳定/反爬/配额 | 选品任务失败/空结果误判 | 适配器隔离、代理池/限流、空结果保护、失败可重试、来源降级提示；不把空结果当“无广告” |
| 外部发布重复创建 Listing | 店铺出现重复商品 | 本地 `(spu_id,store_id)` 唯一 + 外部键/metafield + 幂等键 + 平台适配器先查后写 + 失败重试复用同一 record |
| 审批建单与本地事务不一致 | 孤儿审批/审批重复/记录悬挂 | 本地 record 占位 + 同 `approval_key` 重试 + 对账任务补写/回滚 + 消费时校验状态（D6） |
| LLM 超时/成本/结构化输出失败 | 内容/尽调不可用或费用失控 | 模型档位/预算/超时、一次修复重试、降级为明确失败/`unavailable`、节点预算与告警；评估集回归 |
| Prompt 注入/抓取内容投毒 | 越权工具调用/错误结论 | 不可信内容隔离与字段包裹、工具白名单、R2/R3 网关拦截、输出校验、安全用例集 |
| 长任务队列饥饿/GPU 成本 | 抓取/素材等待或费用高 | 专用队列与配额、并发限制、节流进度、预算告警、重试上限 |
| RLS/站点隔离实现缺陷 | 跨站点数据泄漏 | RLS fail closed + 连接池复用测试 + 服务层二次校验 + 越权审计/告警 |
| Agent 与 API 行为漂移 | 规则不一致/绕过门禁 | 共用服务层 + import-linter + 工具契约测试 + 图测试 + 评审检查 |
| 同步内容生成 p95 超预算 | 接口超时/体验差 | D8 风险出口：异步 `Prefer: respond-async` + 任务卡；先监控 p95/LLM 超时率 |
| 事件恢复/审批竞态 | 图不恢复或重复执行 | 恢复前读领域状态、interrupt/resume 幂等、事件关联 `agent_run_id`、超时收尾与告警 |

### 7.2 待确认项

1. **批量上架审批阈值**与高风险定义（几个店铺/哪些类目/首次上架/更新已上架）；Agent 发起发布是否一律审批（本文按“一律审批”设计，更安全）。
2. **内容生成同步超时与模型档位**：45s/成本上限是否满足页面体验；是否在 MVP 就提供异步分支。
3. **候选库站点隔离**：沿用公司级共享 + 可选 `target_store_id`；若需严格按站点隔离需调整 `candidate` 模型/RLS（与 AC-NFR-01 核对）。
4. **ComfyUI 工作流注册表归属**：平台域维护还是商品域维护；版本发布/回滚与节点白名单流程；图像合规审核是否接视觉模型/人工。
5. **RAG 首批语料与权限模型**：历史尽调/参考库/SOP 的 owner、脱敏、站点/角色 chunk 过滤；embedding 模型与数据驻留。
6. **Agent 运行时通用 interrupt**：是否将 `agent.approval_interrupt` 泛化为 `agent.run_interrupt`（支持 domain_task/human_confirm）；商品域事件是否可新增可选 `agent_run_id` 字段；恢复触发链路由平台回调还是事件消费统一实现。
7. **平台内部契约**：`PlatformGateway` 同步审批建单超时/幂等/补偿语义；平台幂等 `in_progress` lease/TTL 与超时接管/对账协议；平台文件登记（`files.register_generated` 或等价）为 ComfyUI 生成产物返回 `file_id`；Shopify 适配器外部幂等键（metafield/tag）与查询能力；文件/站点接口 SLA。
8. **队列命名补充**：新增 `product.listing` 与 `product.maintenance` 队列需同步技术方案队列清单；`product.parse` 与 sandbox 并发配额。
9. **新增错误码与评估阈值**：`PRODUCT_CONTENT_GENERATION_FAILED`、`PRODUCT_CRAWL_RATE_LIMITED`、`PRODUCT_MEDIA_QUOTA_EXCEEDED` 补入 `api-design.md`；评估门槛数值按 OQ-7 固化。
10. **抓取合规/法务**：目标站点 `robots`/ToS、代理与速率、数据留存期限；需要产品/法务确认。

### 7.3 对现有文档的实施补正（建议同步）

- `api-design.md`：补 §4 新增错误码（`PRODUCT_CONTENT_GENERATION_FAILED`、`PRODUCT_CRAWL_RATE_LIMITED`、`PRODUCT_MEDIA_QUOTA_EXCEEDED`）；事件清单补 `product.crawl.failed`（失败/取消时供 Agent 恢复与工作台刷新；payload 含 `task_id, source_type, error_code, agent_run_id?`）；补可选 `agent_run_id`（事件 payload）；补 `GET /products/{id}/contents` 生成超时错误码；可补 `Prefer: respond-async` 预留说明；明确 `POST /listings/publish` 必带 `Idempotency-Key`、Agent 发起上架一律审批、平台不可用返回 `503 DEPENDENCY_UNAVAILABLE` 并可用原 key 重试恢复；`listing_publish_record` 的 `cancelled` 状态与数据模型枚举不一致需统一（建议数据模型补 `cancelled`，或统一落 `failed`）。
- `agent-design.md` / `agent-api-design.md` / `agent-data-model-design.md`：补通用 interrupt（`domain_task`/`human_confirm`，或泛化 `agent.approval_interrupt` 为 `agent.run_interrupt`）；补内部 `POST /api/v1/agent/internal/runs`（`create_direct`：`{agent, subgraph, input, actor, idempotency_key}` → `{run_id, task_id, status, poll_url}`，幂等/进行中 run 复用）供域服务触发 direct 子图（如尽调 AI 建议）；补 `product.task.progress`（Redis Pub/Sub，非 outbox）的订阅/SSE 映射；补 `human_confirm` 的确认/恢复 API 约定（与 `actions/resume` 对齐）；确认 Agent 运行时事件恢复机制（审批事件幂等）；队列清单补 `product.listing` / `product.maintenance`；补 `product.crawl.failed`、`product.media.task_finished`（含 cancelled）与 `product.listing.published/failed` 的恢复契约。
- `data-model-design.md`：`content_draft.checks` JSONB 增加 `content_hash` 扩展字段（无需新列，约定与 `api-design.md` 同步）；`media_gen_candidate` 补唯一索引 `(task_id, seq)`；`listing_publish_record.status` 与 `api-design.md` 的 `cancelled` 统一；`product.event_inbox` 消费补 `platform.approval.transferred`（仅写时间线/审计，不推进状态）；`agent_run_id` 仅在 `crawl_task`、`media_gen_task`、`due_diligence`、`listing_publish_record` 等已有该列的表使用（`media_gen_draft`、`media_gen_candidate` 无该列，如需追溯通过 `task_id`/`draft_id` 关联）。
- `api-conventions.md` / 平台域文档：补平台幂等 `in_progress` lease/TTL 与超时接管/对账协议（或本地幂等表替代方案）；补平台文件登记接口 `files.register_generated`（ComfyUI 等系统生成产物登记返回 `file_id`）；补审批建单幂等键按 `(caller_service, idempotency_key)` 唯一返回既有审批单的契约说明。
- `README.md`（本目录）：登记本文件并与 `api-design.md` / `data-model-design.md` 并列（已更新）。

---

## 8. 附：关键实现骨架索引

| 文件/契约 | 说明 |
|---|---|
| `modules/product/api/*` | 商品域路由；权限/幂等/版本参数；统一信封 |
| `modules/product/services/*` | commands/queries；`calc.py` / `dedupe.py` / `compliance.py` / `approval_rules.py` |
| `modules/product/workers/*` | `crawl_tasks.py` / `parse_tasks.py` / `media_tasks.py` / `listing_tasks.py` / `maintenance.py` |
| `modules/product/adapters/*` | `crawl/` 来源适配器、`sandbox.py`、`comfyui.py`、`platform.py`（走 shared）；`agent/prompts.py` 仅引用 Prompt Registry key/版本 |
| `modules/product/events/*` | outbox emit、inbox 装饰器、`handlers/approval.py`、`handlers/task_events.py` |
| `modules/product/tools/*` | `specs.py`（风险/权限/幂等元数据）、`handlers.py`（参数适配 + 调服务） |
| `modules/product/agent/*` | `agent_card.py`、`router.py`、`validators.py`、`state.py`、`graph.py`、`subgraphs/*.py`、`prompts.py`（仅 Prompt key/版本引用） |
| `shared/*` | 信封/错误/分页/鉴权/RLS/幂等/Outbox-Inbox/S3/LiteLLM/Sandbox/PlatformGateway/Task |
| `tests/product/*` | `unit/`、`integration/`、`contract/`、`workers/`、`agent_graph/`、`security/`、`e2e/` |
