# Agent 运行时（`agent` schema）API 设计

> 位置：`spec/agent-api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`spec/agent-design.md`（v1.0）、`spec/technical-decision.md`（ADR-005/011/012/013/014）、`spec/api-conventions.md`、`./agent-data-model-design.md`
> 前端页面：`frontend/src/pages/agent.tsx`、`frontend/src/components.tsx`（AppShell 内 Agent 抽屉）
> 说明：本文定义 `/api/v1/agent` API 接口、SSE 流式协议、JSON 数据格式、错误码、事件与前端映射；表结构见 `./agent-data-model-design.md`；通用 API 约定见 `./api-conventions.md`。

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

## 2. 流式事件、路由与审批契约

### 2.1 路由规则（服务端校验）

- 请求体 `route`：`{ "mode": "direct" | "auto", "target_agent": "product" | "marketing" | ... | "main" }`。
- `direct` 校验：`page`（context_page）→ 目标 Agent 映射 + 用户权限/站点范围 + 实体存在/归属；校验失败回退 `auto` 并记录 `route_fallback=true`/`route_reason`，不返回误导性的「已路由到」。
- `auto`：Supervisor LLM 路由，结果写 `routed_agent`；默认页面映射：商品→product、营销→marketing、交易→trade、客服→service、财务→finance、数据→intelligence、工作台/平台/Agent 页→main。
- 会话状态在主图 checkpointer，切换 Agent/主 Agent 不丢消息与任务卡；同一会话串行执行（并发请求返回 `409 AGENT_CONVERSATION_BUSY` 或排队提示）。

### 2.2 SSE 流式事件（`GET /api/v1/agent/runs/{run_id}/events`）

- 响应 `Content-Type: text/event-stream`；事件格式 `event: <type>\ndata: <json>\n\n`；支持 `Last-Event-ID` 重连补发（按 run 的事件序号），结束发送 `event: done`。
- 事件类型：

| 事件 `event` | `data` 示例/字段 |
|---|---|
| `run.started` | `{run_id, conversation_id, status:"running", graph_name, graph_version}` |
| `route.resolved` | `{run_id, mode, routed_agent, agent_name, reason, fallback}` |
| `message.started` | `{message_id, role:"assistant", agent_name}` |
| `message.delta` | `{message_id, delta:"..."} `（增量文本） |
| `message.completed` | `{message_id, content, meta:{evidence_refs, task_ids, approval_ids}}` |
| `tool.started` | `{tool_call_id, tool_name, risk_level, step_no}` |
| `tool.completed` | `{tool_call_id, tool_name, status:"succeeded"|"failed"|"denied", summary}` |
| `task.updated` | `{task_id, task_type, status, progress, steps, error?}` |
| `approval.requested` | `{approval_id, interrupt_id, type, title, risk_level, impact, reason, approval_url}` |
| `suggestion.created` | `{suggestion_id, target_type, target_id, conclusion, evidence, confidence, model_version, prompt_version}` |
| `run.interrupted` | `{run_id, status:"waiting_approval", interrupt_id, approval_id}` |
| `run.completed` | `{run_id, status:"completed", usage:{token_input, token_output, cost_usd}, artifacts[]}` |
| `run.failed` | `{run_id, status:"failed", error_code, error_message, retryable}` |
| `run.cancelled` | `{run_id, status:"cancelled"}` |
| `ping` | `{ts}` 心跳（约 15s） |

- 示例帧：
  ```
  event: route.resolved
  data: {"run_id":"uuid-run","mode":"direct","routed_agent":"product","agent_name":"Product Agent","reason":"page->product validated","fallback":false}

  event: message.delta
  data: {"message_id":"uuid-msg","delta":"建议售价 $21.99"}

  event: approval.requested
  data: {"approval_id":"uuid-ap-1","interrupt_id":"int-1","type":"listing_publish","title":"上架 Example A → S01","risk_level":"R2","impact":"仅在 S01 创建 Listing；不自动开启广告","reason":"批量上架需审批","approval_url":"/platform-approvals?focus=uuid-ap-1"}
  ```
- SSE 断线：客户端携带 `Last-Event-ID` 重连补发；不可用时轮询 `GET /runs/{id}`。

### 2.3 审批中断与恢复

- 图节点触发审批：创建 `platform.approval_request`（`correlation` 带 `agent_run_id/interrupt_id`），写 `agent.approval_interrupt`，`run.status=waiting_approval`，返回 `approval.requested`/`run.interrupted`，释放 Worker。
- 审批决定：平台审批通过/拒绝后发 `platform.approval.decided`；Agent 运行时消费或由内部接口 `POST /runs/{run_id}/actions/resume` 恢复图（携带审批结果/审批人/意见/时间）；恢复幂等（重复事件不重复执行）；拒绝则恢复图走拒绝分支并记录。
- R3（开广告/采购下单/退款/赔偿等）永不自动执行；审批通过后由对应业务域执行，Agent 只负责编排与恢复。

---

---

## 3. API 接口（`/api/v1/agent`）

### 3.1 会话与消息

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| POST | `/conversations` | 新建会话（可带上下文） | `agent:use` | `{default_agent?:"auto", context_page?, store_id?, chips?:[{chip_type,entity_id,label,store_id?}]}` | `201 {conversation, chips[]}` |
| GET | `/conversations` | 当前用户会话列表 | `agent:use` | `status,page` | 分页会话（标题/默认 Agent/最近消息/时间） |
| GET | `/conversations/{id}` | 会话详情/历史消息/任务卡/审批 | `agent:use`（仅本人/授权） | `page,page_size` | 会话 + chips + 最近消息 + 进行中 run/task/approval 摘要 |
| PATCH | `/conversations/{id}` | 更新默认 Agent/标题/上下文芯片 | `agent:use` | `{default_agent?, title?, chips?:[...], version?}` | 会话；切换 Agent 保留消息/任务卡 |
| DELETE | `/conversations/{id}` | 归档会话 | `agent:use` | — | 204（软归档） |
| POST | `/conversations/{id}/messages` | 发送消息并发起运行（异步） | `agent:use` | `{content, client_message_id, route?:{mode:"direct"|"auto", target_agent?}, context?:{page?, chips?}, attachments?:[file_id]}` | `202 {message_id, run_id, status:"queued", task_id?, stream_url}` |
| POST | `/conversations/{id}/actions/new` | 新会话重置（可选） | `agent:use` | — | 建议前端直接 `POST /conversations`；本接口可省 |
| POST | `/conversations/{id}/chips` | 添加/清除上下文芯片 | `agent:use` | `{chips:[...]}` 或 `{remove_chip_ids:[...]}` | 更新后的 chips；服务端校验实体权限 |

**`POST /conversations` 请求/响应示例**

```json
// Request
{
  "default_agent": "auto",
  "context_page": "/product-due-diligence",
  "store_id": "uuid-s01",
  "chips": [
    { "chip_type": "product", "entity_id": "SPU-1001", "label": "商品 P123", "store_id": "uuid-s01" },
    { "chip_type": "store", "entity_id": "uuid-s01", "label": "站点 S01" }
  ]
}
// Response data
{
  "conversation": {
    "id": "uuid-conv-agent-1",
    "user_id": "uuid-user",
    "store_id": "uuid-s01",
    "default_agent": "auto",
    "context_page": "/product-due-diligence",
    "status": "active",
    "created_at": "2026-11-18T10:00:00Z",
    "updated_at": "2026-11-18T10:00:00Z"
  },
  "chips": [
    { "id": "uuid-chip-1", "chip_type": "product", "entity_id": "SPU-1001", "label": "商品 P123", "store_id": "uuid-s01", "is_active": true },
    { "id": "uuid-chip-2", "chip_type": "store", "entity_id": "uuid-s01", "label": "站点 S01", "is_active": true }
  ]
}
```

**`POST /conversations/{id}/messages` 请求/响应示例**

```json
// Request
{
  "content": "把这个商品做尽调并上架到 S01",
  "client_message_id": "msg-client-8f1a",
  "route": { "mode": "direct", "target_agent": "product" }
}
// Response data (202)
{
  "message_id": "uuid-msg-user-1",
  "run_id": "uuid-run-1",
  "status": "queued",
  "task_id": "celery-task-abc",
  "stream_url": "/api/v1/agent/runs/uuid-run-1/events"
}
```

### 3.2 运行、轨迹与恢复

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/runs/{run_id}` | 运行状态/结果/任务卡/审批卡 | `agent:use`（本人/授权）或 `agent:trace_read` | — | run 状态、route、routed_agent、output_summary、tasks[]、approvals[]、messages[]、cost/token、trace_id |
| GET | `/runs/{run_id}/events` | SSE 流式事件 | 同上 | `Last-Event-ID?` | `text/event-stream`（见 §2.2） |
| POST | `/runs/{run_id}/actions/cancel` | 取消运行/长任务 | `agent:use` | `{reason?}` | `202` 状态 `cancelled`；幂等 |
| POST | `/runs/{run_id}/actions/resume` | 审批结果恢复（内部/审批回调使用） | 内部服务/审批人 | `{interrupt_id, approval_id, decision:"approved"|"rejected", decided_by, note?}` | `202 {run_id,status:"running"}`；幂等（重复不重复执行）；如该审批由平台回调触发，前端无需调用 |
| GET | `/runs/{run_id}/trace` | 运行轨迹/步骤/工具调用/成本（管理员/审计） | `agent:trace_read` | — | steps[]、tool_calls[]（脱敏）、cost/token、model/prompt/skill versions、trace_id |
| GET | `/runs/{run_id}/artifacts` | 大对象引用/下载 | `agent:use` | — | artifact_refs + 签名下载 URL（权限校验） |
| GET | `/tasks/{task_id}` | 长任务卡详情/轮询 | `agent:use` | — | task 状态/progress/steps/result_ref/error |
| POST | `/tasks/{task_id}/actions/cancel` | 取消长任务 | `agent:use` | — | task `cancelled` |
| POST | `/tasks/{task_id}/actions/retry` | 重试长任务（幂等） | `agent:use` | `{idempotency_key?}` | 新 task/run 引用；不重复创建业务对象 |

**`GET /runs/{run_id}` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-run-1",
    "conversation_id": "uuid-conv-agent-1",
    "status": "waiting_approval",
    "graph_name": "main_graph",
    "graph_version": "main@1.0.0",
    "route": {
      "mode": "direct",
      "requested_agent": "product",
      "routed_agent": "product",
      "agent_name": "Product Agent",
      "reason": "page->product validated; entity SPU-1001 within site scope",
      "fallback": false
    },
    "output_summary": {
      "message_id": "uuid-msg-assistant-1",
      "summary": "尽调建议已生成；详情页草稿待确认；上架已提交审批",
      "task_ids": ["uuid-task-dd", "uuid-task-content"],
      "approval_ids": ["uuid-ap-1"]
    },
    "tasks": [
      {
        "id": "uuid-task-dd",
        "task_type": "due_diligence",
        "title": "尽调完成",
        "status": "succeeded",
        "progress": 100,
        "steps": [
          { "key": "calc", "label": "测算", "status": "succeeded" },
          { "key": "ai", "label": "AI 建议", "status": "succeeded" }
        ]
      }
    ],
    "approvals": [
      {
        "approval_id": "uuid-ap-1",
        "interrupt_id": "int-1",
        "type": "listing_publish",
        "title": "上架 Example A → S01",
        "risk_level": "R2",
        "status": "pending",
        "impact": "仅在 S01 创建 Listing；不自动开启广告",
        "approval_url": "/platform-approvals?focus=uuid-ap-1"
      }
    ],
    "usage": { "token_input": 1820, "token_output": 640, "cost_usd": "0.012300" },
    "model_versions": { "router": "gpt-x-mini-2026-11", "generation": "gpt-x-2026-11" },
    "prompt_versions": { "main_router": "1.0.0", "due_diligence": "1.2.0" },
    "skill_versions": { "due_diligence": "1.2.0" },
    "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
    "created_at": "2026-11-18T10:00:10Z",
    "ended_at": null
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.3 反馈与评估（治理接口）

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| POST | `/feedback` | 记录 AI 建议采纳/忽略/编辑 | `agent:use` | `{run_id?, message_id?, target_type, target_id?, decision:"accepted"|"ignored"|"edited", note?}` | `201 feedback` |
| GET | `/eval/datasets` | 评估集列表 | 管理员/`agent:eval_manage` | `graph_name,domain,page` | 评估集列表 |
| POST | `/eval/datasets` | 新建评估集/样例（治理） | `agent:eval_manage` | 数据集 + cases | `201` |
| POST | `/eval/runs` | 触发评估/回归运行 | `agent:eval_manage` | `{dataset_id, graph_name, graph_version?, model_version?, prompt_versions?, skill_versions?}` | `202 {eval_run_id,status}` |
| GET | `/eval/runs/{id}` | 评估结果/指标 | 管理员 | — | metrics/结果摘要/不通过用例 |
| GET | `/rag/documents` | 知识库文档列表 | `agent:rag_manage` | `domain,source_type,status,page` | 文档/版本/切片数/owner |
| POST | `/rag/documents` | 同步/上传知识文档（切片+向量化） | `agent:rag_manage` | `{domain, source_type, source_ref, title, version, content/file_id, metadata?}` | `202 {document_id, job_id}` |

**`POST /feedback` 请求/响应示例**

```json
// Request
{ "run_id": "uuid-run-1", "target_type": "due_diligence", "target_id": "uuid-dd-2001", "decision": "accepted", "note": "采纳建议售价 $21.99" }
// Response data
{ "id": "uuid-fb-1", "decision": "accepted", "actor_id": "uuid-user", "created_at": "2026-11-18T10:25:00Z" }
```

### 3.4 工具/审批相关内部接口

| 方法 | 路径 | 用途 | 说明 |
|---|---|---|---|
| POST | `/internal/tool-gateway/invoke` | Tool Gateway 统一执行（供图节点调用，非公开前端） | 校验 schema/权限/站点/风险/幂等/限流/审批；写 `agent.tool_call` 与平台审计 |
| POST | `/internal/approvals/resume` | 审批结果恢复图（内部） | 同 `POST /runs/{run_id}/actions/resume`，带签名/内部鉴权 |

---

---

## 4. 错误码（域内）

| 错误码 | HTTP | 含义 |
|---|---|---|
| `AGENT_CONVERSATION_NOT_FOUND` | 404 | 会话不存在 |
| `AGENT_CONVERSATION_FORBIDDEN` | 403 | 无权访问他人会话 |
| `AGENT_CONVERSATION_BUSY` | 409 | 同一会话有运行中的图（串行约束） |
| `AGENT_MESSAGE_DUPLICATE` | 409 | 客户端消息幂等重复（返回原消息/运行） |
| `AGENT_RUN_NOT_FOUND` | 404 | 运行不存在 |
| `AGENT_RUN_INVALID_STATE` | 422 | 运行状态不允许操作（如已完成再取消/恢复） |
| `AGENT_ROUTE_FALLBACK` | 200/标记 | direct 校验失败已回退 auto（非错误，`route_fallback=true` 提示） |
| `AGENT_TOOL_NOT_FOUND` | 404 | 工具未注册 |
| `AGENT_TOOL_FORBIDDEN` | 403 | 无调用权限/角色不匹配 |
| `AGENT_TOOL_R3_FORBIDDEN` | 422 | R3 工具禁止自动调用 |
| `AGENT_APPROVAL_REQUIRED` | 202/中断 | 需人工审批（返回 `run.interrupted`/`approval.requested`） |
| `AGENT_TASK_NOT_FOUND` | 404 | 任务不存在 |
| `AGENT_TASK_INVALID_STATE` | 422 | 任务状态不允许重试/取消 |
| `AGENT_LLM_UNAVAILABLE` | 503 | LLM Gateway 不可用/超预算 |
| `AGENT_BUDGET_EXCEEDED` | 422/503 | 节点预算/超时/重试超限（降级提示） |
| `AGENT_CONTEXT_ENTITY_FORBIDDEN` | 403 | 上下文芯片实体越权/站点不匹配 |
| `AGENT_TRACE_FORBIDDEN` | 403 | 无轨迹查看权限 |

---

---

## 5. 事件（Outbox，生产/消费）

| 事件 | 方向 | payload 关键字段 |
|---|---|---|
| `agent.run.started` | 生产 | `run_id, conversation_id, user_id, graph_name, route_mode, requested_agent` |
| `agent.route.resolved` | 生产 | `run_id, mode, routed_agent, reason, fallback` |
| `agent.run.waiting_approval` | 生产 | `run_id, interrupt_id, approval_id, node_name` |
| `agent.run.completed` | 生产 | `run_id, routed_agent, status, duration_ms, cost_usd, token_input, token_output, trace_id` |
| `agent.run.failed` | 生产 | `run_id, error_code, retryable` |
| `agent.tool_call.denied` | 生产（安全告警） | `run_id, tool_name, risk_level, reason` |
| `agent.feedback.recorded` | 生产 | `feedback_id, target_type, decision, actor_id` |
| `agent.eval.completed` | 生产 | `eval_run_id, dataset_id, graph_name, metrics` |
| `platform.approval.decided` | 消费 | 按 `correlation.agent_run_id/interrupt_id` 恢复图；按 `approval_id` 幂等 |
| `product.*` / `marketing.*` / `trade.*` 领域事件 | 消费（可选） | 刷新任务卡/上下文/建议（异步，不阻塞主流程） |

- 幂等键示例：`agent.run.completed:{run_id}`、`approval.resume:{approval_id}`、`feedback:{feedback_id}`；运行/审批事件进入 Langfuse trace 关联 `trace_id`。

---

---

## 6. 前端 Agent 页面 ↔ API 映射

| 前端动作 | 页面/组件 | API |
|---|---|---|
| 打开副驾驶抽屉 / 新建会话 | AppShell 抽屉、Agent 副驾驶 | `POST /conversations`（带当前 `page`/上下文芯片） |
| 发送消息 / 快速提问 | Agent 页、抽屉 | `POST /conversations/{id}/messages` → `GET /runs/{run_id}/events`（SSE） |
| 切换 Agent（自动/主 Agent/域 Agent） | Agent 页、抽屉 | `PATCH /conversations/{id}`（或随消息 `route`） |
| 查看依据 / 原始依据 | AI 建议卡 / 任务卡 | `GET /runs/{run_id}/artifacts`、`GET /runs/{run_id}/trace`（按权限）、业务域 evidence 接口 |
| 确认详情页 / 提交上架审批 / 内嵌审批卡 | Agent 页、抽屉 | 业务域对应动作（如 `POST /api/v1/product/contents/{id}/actions/publish`、`POST /api/v1/product/listings/publish`）→ 生成/复用平台审批单；审批动作走 `POST /api/v1/platform/approvals/{id}/actions/{approve|reject|transfer}` |
| 查看审批中心 / 去复盘 / 语义问答 | Agent 页快捷入口 | 跳转对应路由；审批详情 `GET /api/v1/platform/approvals/{id}` |
| 新会话重置 | Agent 页 | `POST /conversations` 或 `DELETE /conversations/{id}` 归档后新建 |

---

---

## 7. 待确认项

1. LLM 供应商/模型档位与预算上限（Agent 设计 OQ-1/2）、是否允许数据出境影响 RAG/日志留存策略。
2. RAG 首批语料与 owner（历史尽调/复盘参考库/SOP/客服知识/平台政策）与检索权限模型（站点隔离如何体现在 chunk 过滤）。
3. 评估集与发布门槛：各子图字段准确率/置信度校准/采纳率/成本阈值（OQ-7）、Skill owner 与审批人（OQ-6）。
4. `POST /runs/{run_id}/actions/resume` 的触发链路：平台审批回调直接内部调用 vs Agent worker 消费 `platform.approval.decided`；二选一需与审批服务实现对齐，确保幂等。
5. 长任务 B 模型（Product 抓取/解析/ComfyUI）与 A+ 默认模型的边界、`DomainTask` 父子任务进度聚合与超时/取消语义。
6. 会话串行策略：并发消息是排队还是拒绝（`AGENT_CONVERSATION_BUSY`）；前端需对应提示与重试体验。
7. checkpointer 的 TTL/裁剪策略、大对象外置规则与 Langfuse trace 保留策略（风险 T-11）。
8. 是否需要独立的 Agent 管理页（运行记录/成本/评估/护栏）前端路由；当前只有 Agent 副驾驶页面。
