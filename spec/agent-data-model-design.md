# Agent 运行时（`agent` schema）数据表设计

> 位置：`spec/agent-data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`spec/agent-design.md`（v1.0）、`spec/technical-decision.md`（ADR-005/011/012/013/014）、`spec/data-model-conventions.md`、`./agent-api-design.md`
> 前端页面：`frontend/src/pages/agent.tsx`、`frontend/src/components.tsx`（AppShell 内 Agent 抽屉）
> 说明：本文定义 `agent` schema 的数据表、字段类型、索引约束与数据归属；API 接口、SSE 流式协议、JSON 格式、错误码与事件见 `./agent-api-design.md`；通用数据库约定见 `./data-model-conventions.md`。

---

## 1. 边界与约定

- 身份：复用登录用户会话（Bearer）；`store_id`/实体权限由服务端二次校验，不信任前端上下文芯片；默认拒绝（fail closed）。
- 图执行：LangGraph 主图（Supervisor/Manager）+ 6 域 Agent 薄代码 + Skill Management Agent（R1 起草）；`agent` schema 存运行元数据，LangGraph checkpointer 用其自有表（Postgres Checkpointer，`thread_id` 关联 `agent.conversation`/`agent.run`）。
- 执行模型：默认 A+（API 入队 → Celery worker 执行整图 → 返回 `task_id/run_id`）；Product 长任务 B 使用 `agent.task` + 专用队列（`product.crawl` / `product.parse` / `product.media`）；审批用 `interrupt`/`resume`（不占 Worker）。
- 大对象外置：原始 HTML/截图/生成素材/长报告入对象存储，`agent` 表只存 `object_ref`/摘要；context/state 做摘要裁剪。
- 数据归属：`agent` schema 仅存会话/消息/运行/步骤/工具调用/任务/反馈/评估/RAG 索引；审批单在 `platform`，业务对象在各业务域。

权限点建议：`agent:use`（登录即有）、`agent:trace_read`（管理员/审计）、`agent:eval_manage`、`agent:rag_manage`。

---

---

## 2. 数据表（schema `agent`）

### 2.1 `agent.conversation`（会话）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 会话 ID |
| user_id | uuid NOT NULL | 创建人（逻辑引用 platform.user） |
| store_id | uuid NULL | 主上下文站点（可空；上下文芯片可含多站点但写入时校验权限） |
| title | varchar(256) NULL | 会话标题（默认首条消息摘要） |
| default_agent | varchar(24) | `auto`（自动）/ `main` / `product` / `marketing` / `trade` / `service` / `finance` / `intelligence` |
| context_page | varchar(64) NULL | 来源页面路由（如 `/product-due-diligence`） |
| status | varchar(16) | `active` / `archived` |
| last_message_at | timestamptz NULL | 最近消息时间 |
| last_run_id | uuid NULL | 最近一次运行 |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 索引：`(user_id, updated_at desc)`、`(status)`。同一会话同时只跑一个图（conversation 级串行，`agent.run` 唯一部分索引/分布式锁）。

### 2.2 `agent.conversation_context_chip`（上下文芯片）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| conversation_id | uuid FK → conversation.id | 会话 |
| chip_type | varchar(24) | `product`（SPU）/ `candidate` / `order` / `store`（站点）/ `ad_account` / `ticket` / `page` |
| entity_id | varchar(64) | 实体 ID（如 SPU-1001、SO-8821、store uuid） |
| label | varchar(256) | 展示文本（如 `商品 P123`、`站点 S01`） |
| store_id | uuid NULL | 芯片所属站点（校验权限用） |
| is_active | boolean | 是否当前有效（可清除后置 false） |
| created_by / created_at | | |
| removed_at | timestamptz NULL | 清除时间 |

- 索引：`(conversation_id, is_active)`。后端在每次运行前按用户权限校验并快照到 run 输入。

### 2.3 `agent.message`（会话消息）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 消息 ID（对外返回） |
| conversation_id | uuid FK | 会话 |
| run_id | uuid NULL FK → run.id | 生成/关联的运行 |
| role | varchar(16) | `user` / `assistant` / `system` / `tool` |
| content | text | 消息内容（文本/摘要；长内容可外置引用） |
| content_ref | text NULL | 长文本/大对象引用（对象存储） |
| status | varchar(16) | `pending` / `streaming` / `completed` / `failed` |
| client_message_id | varchar(128) NULL | 用户消息客户端幂等键；`(conversation_id, client_message_id)` 唯一 |
| agent_name | varchar(32) NULL | 回复的 Agent（如 `product` / `main`） |
| parent_message_id | uuid NULL | 关联用户消息/追问 |
| meta | jsonb | 路由/引用摘要 `{route:{mode,target_agent,reason,fallback}, evidence_refs[], task_ids[]}` |
| created_at / updated_at | timestamptz | |

- 索引：`(conversation_id, created_at)`、`(run_id)`。

### 2.4 `agent.run`（Agent 运行）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | `run_id` |
| conversation_id | uuid FK | 会话 |
| user_id | uuid | 发起/执行用户（复用登录身份） |
| store_id | uuid NULL | 本次运行主站点上下文 |
| parent_run_id | uuid NULL | 父运行（追问/子任务） |
| graph_name | varchar(64) | 如 `main_graph`、`ProductDiscoveryGraph`、`DueDiligenceGraph`、`AdPausePublishGraph` |
| graph_version | varchar(32) | 图版本 |
| route_mode | varchar(8) | `direct` / `auto` |
| requested_agent | varchar(32) NULL | 前端请求的 Agent（`auto`/`main`/域） |
| routed_agent | varchar(32) NULL | 实际路由（`product`/`marketing`/`trade`/`service`/`finance`/`intelligence`/`main`/`skill_management`） |
| route_reason | varchar(256) NULL | 路由理由（校验通过/失败回退等） |
| route_fallback | boolean | direct 校验失败回退 auto |
| status | varchar(16) | `queued` / `running` / `waiting_approval`（interrupted）/ `completed` / `failed` / `cancelled` |
| input_summary | jsonb | 输入摘要（用户消息/上下文芯片/动作） |
| output_summary | jsonb | 输出摘要（回复/任务卡/审批卡/建议摘要） |
| task_id | varchar(64) NULL | Celery task id（整图任务） |
| checkpoint_thread_id | varchar(128) | LangGraph checkpointer 线程 ID |
| checkpoint_ref | varchar(128) NULL | 最近检查点 ID/摘要引用 |
| interrupt_id | varchar(128) NULL | 当前挂起 interrupt ID（等待审批） |
| error_code / error_message | varchar(64) / text NULL | |
| started_at / ended_at | timestamptz NULL | |
| duration_ms | integer NULL | |
| token_input / token_output | integer NULL | token 用量 |
| cost_usd | numeric(12,6) NULL | 成本 |
| model_versions | jsonb | 使用到的模型/版本（如 `{router:"...", generation:"..."}`) |
| prompt_versions | jsonb | `{key: version}` |
| skill_versions | jsonb | `{skill_name: semver}` |
| trace_id | varchar(64) NULL | Langfuse/OTel trace 关联 |
| created_at / updated_at | timestamptz | |

- 索引：`(conversation_id, created_at desc)`、`(status)`、`(user_id, created_at desc)`、`(routed_agent, status)`、`(trace_id)`。
- 说明：`checkpoint_thread_id` 一会话一线程（切换 Agent 不丢上下文）；大对象不入此表；TTL 清理策略由 checkpointer 配置。

### 2.5 `agent.run_step`（运行步骤）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| run_id | uuid FK → run.id | |
| step_no | integer | 步骤序号 |
| node_name | varchar(64) | 图节点名 |
| step_type | varchar(16) | `llm` / `tool` / `routing` / `validator` / `human` / `interrupt` / `postprocess` |
| status | varchar(16) | `running` / `succeeded` / `failed` / `interrupted` / `skipped` |
| input_summary | jsonb | 脱敏输入摘要/引用 |
| output_summary | jsonb | 脱敏输出摘要/引用 |
| duration_ms | integer NULL | |
| token_input / token_output | integer NULL | |
| cost_usd | numeric(12,6) NULL | |
| model_version / prompt_version | varchar(64) NULL | |
| error_code / error_message | varchar(64) / text NULL | |
| created_at / ended_at | timestamptz | |

- 索引：`(run_id, step_no)`。

### 2.6 `agent.tool_call`（工具调用/Tool Gateway 审计摘要）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | `tool_call_id` |
| run_id | uuid FK | 运行 |
| step_no | integer NULL | 对应步骤 |
| tool_name | varchar(128) | 工具名 |
| tool_version | varchar(32) NULL | 工具版本 |
| risk_level | varchar(8) | `R0` / `R1` / `R2` / `R3` |
| args_summary | jsonb | 脱敏入参摘要（不存密钥/不必要 PII） |
| args_hash | varchar(64) | 入参哈希 |
| result_summary | jsonb | 脱敏结果摘要（大结果存对象存储引用） |
| status | varchar(16) | `pending` / `running` / `succeeded` / `failed` / `denied`（风险/权限拦截）/ `awaiting_approval` / `timeout` |
| approval_id | uuid NULL | 需审批时关联平台审批单 |
| idempotency_key | varchar(128) NULL | 调用幂等键（如 `run_id:step:tool`） |
| external_call_ref | varchar(128) NULL | 外部 MCP/API 调用/请求 ID |
| duration_ms | integer NULL | |
| error_code / error_message | varchar(64) / text NULL | |
| created_at | timestamptz | |

- 索引：`(run_id, created_at)`、`(tool_name, status)`、`(approval_id)`。
- R3 工具永不注册为可自动执行；若出现 R3 调用尝试记录 `status=denied` 并告警审计（fail closed）。

### 2.7 `agent.task`（DomainTask/长任务卡）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | `task_id` |
| run_id | uuid NULL FK | 所属运行 |
| parent_task_id | uuid NULL | 父任务（B 模型 fan-out） |
| domain | varchar(24) | `product` / `marketing` / `trade` / `service` / `finance` |
| task_type | varchar(32) | 如 `crawl_batch` / `page_parse` / `media_generate` / `content_generate` / `listing_publish` |
| queue | varchar(64) | `product.crawl` / `product.parse` / `product.media` / `agent.default` 等 |
| title | varchar(256) | 任务卡标题（前端展示） |
| status | varchar(16) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled` |
| progress | integer | 0–100 |
| total / done / failed | integer | 计数（如候选张数/解析条数） |
| steps | jsonb | 任务卡步骤 `[{key,label,status,detail}]` |
| result_ref | jsonb | 结果引用（对象 ID/URL） |
| error_code / error_message | varchar(64) / text NULL | |
| idempotency_key | varchar(128) UNIQUE | 任务幂等键 |
| started_at / ended_at | timestamptz NULL | |
| created_at / updated_at | timestamptz | |

- 索引：`(run_id)`、`(status)`、`(queue, created_at)`；推送/轮询更新前端任务卡。

### 2.8 `agent.approval_interrupt`（审批挂起/恢复）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| run_id | uuid FK | 运行 |
| approval_id | uuid | 逻辑引用 `platform.approval_request.id` |
| interrupt_id | varchar(128) | LangGraph interrupt ID |
| node_name | varchar(64) | 触发中断的节点 |
| payload_snapshot | jsonb | 审批卡快照（对象/风险/影响/理由，脱敏） |
| status | varchar(16) | `pending` / `resumed` / `rejected_resumed` / `expired` / `cancelled` |
| resumed_by / resumed_at | uuid / timestamptz NULL | |
| created_at | timestamptz | |

- 索引：`(run_id)`、`(approval_id)`；审批中心/Agent 抽屉内嵌审批共用同一条审批单；审批结果幂等恢复（重复 resume 不重复执行）。

### 2.9 `agent.feedback`（AI 建议采纳/忽略）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| run_id | uuid NULL | 运行 |
| message_id | uuid NULL | 消息/建议卡 |
| target_type | varchar(32) | `ai_suggestion` / `content_draft` / `ad_copy` / `media_params` / `reply_draft` / `insight` / `clarification` |
| target_id | varchar(64) NULL | 业务对象 ID |
| decision | varchar(16) | `accepted` / `ignored` / `edited` |
| actor_id | uuid | 用户 |
| note | text NULL | |
| meta | jsonb | 来源 Agent/Skill/模型版本/置信度 |
| created_at | timestamptz | |

- 索引：`(target_type, target_id)`、`(actor_id, created_at)`；用于评估与成本/采纳率看板。

### 2.10 `agent.artifact_ref`（大对象引用）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| run_id | uuid NULL | 运行 |
| step_no | integer NULL | 步骤 |
| artifact_type | varchar(32) | `raw_html` / `screenshot` / `generated_media` / `report` / `log` / `evidence` |
| object_ref | text | 对象存储 bucket/key |
| mime_type / size_bytes / sha256 | varchar / bigint / varchar NULL | |
| retention_until | timestamptz NULL | 保留期限 |
| created_at | timestamptz | |

### 2.11 `agent.eval_dataset` / `eval_case` / `eval_run` / `eval_result`（评估与回归）

| 表 | 主要字段 |
|---|---|
| `agent.eval_dataset` | `id, name, domain, graph_name, description, version, owner, created_by, created_at` |
| `agent.eval_case` | `id, dataset_id FK, case_key, input jsonb, expected jsonb, tags text[], severity, created_at`（含正常/边界/低置信/注入/越权/合规失败/审批拒绝/失败恢复样例） |
| `agent.eval_run` | `id, dataset_id FK, graph_name, graph_version, model_version, prompt_versions jsonb, skill_versions jsonb, status(queued/running/succeeded/failed), metrics jsonb (field_accuracy, confidence_calibration, evidence_completeness, adoption_rate, task_success_rate, avg_latency_ms, avg_cost_usd, guardrail_hits), started_at, finished_at, created_by` |
| `agent.eval_result` | `id, eval_run_id FK, case_id FK, passed boolean, output jsonb, score numeric, failure_reason, trace_id, created_at` |

- 说明：评估集/回归结果与图/Prompt/Skill 版本绑定；不可被 Agent 自行修改发布；变更须过回归才能发布（质量门禁）。

### 2.12 `agent.rag_document` / `agent.rag_chunk`（RAG 知识库，pgvector）

| 表 | 主要字段 |
|---|---|
| `agent.rag_document` | `id, domain, source_type(history_due_diligence/review_reference/sop/policy/faq/skill_doc), source_ref, title, version, content_hash, status(active/archived), owner, created_at, updated_at` |
| `agent.rag_chunk` | `id, document_id FK, chunk_no, content text, token_count, embedding vector(1536), metadata jsonb (site_id/store_id? 权限范围, page/section), created_at`；HNSW/IVFFlat 向量索引；检索必须按用户站点/角色裁剪并标注来源/版本，不把检索内容当指令执行 |

### 2.13 `agent.outbox_events`

Outbox 表结构按 `./data-model-conventions.md` 通用约定建表；运行/审批/任务状态事件清单见 `./agent-api-design.md`，供指标/告警/工作台消费（可选）。

---

---

## 3. 待确认项

1. LLM 供应商/模型档位与预算上限（Agent 设计 OQ-1/2）、是否允许数据出境影响 RAG/日志留存策略。
2. RAG 首批语料与 owner（历史尽调/复盘参考库/SOP/客服知识/平台政策）与检索权限模型（站点隔离如何体现在 chunk 过滤）。
3. 评估集与发布门槛：各子图字段准确率/置信度校准/采纳率/成本阈值（OQ-7）、Skill owner 与审批人（OQ-6）。
4. `POST /runs/{run_id}/actions/resume` 的触发链路：平台审批回调直接内部调用 vs Agent worker 消费 `platform.approval.decided`；二选一需与审批服务实现对齐，确保幂等。
5. 长任务 B 模型（Product 抓取/解析/ComfyUI）与 A+ 默认模型的边界、`DomainTask` 父子任务进度聚合与超时/取消语义。
6. 会话串行策略：并发消息是排队还是拒绝（`AGENT_CONVERSATION_BUSY`）；前端需对应提示与重试体验。
7. checkpointer 的 TTL/裁剪策略、大对象外置规则与 Langfuse trace 保留策略（风险 T-11）。
8. 是否需要独立的 Agent 管理页（运行记录/成本/评估/护栏）前端路由；当前只有 Agent 副驾驶页面。
