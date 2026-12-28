# 客服域（Service）API 设计

> 位置：`spec/domains/service/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F12、US-11）、`../../domain-module-design.md`（4.4）、`../../agent-design.md`（5.3 Service Agent 子图）、`../../ui-draft/page-designs.md`（3.5 客服域）、`../../api-conventions.md`、`./data-model-design.md`
> 前端页面：`frontend/src/pages/service.tsx`、`frontend/src/components.tsx`（`InboxPage`：会话列表/聊天/客户上下文）
> 说明：本文定义 `/api/v1/service` API 接口、JSON 数据格式、错误码、事件与页面动作映射；表结构见 `./data-model-design.md`；通用 API 约定见 `../../api-conventions.md`。

---

## 1. 域边界与页面映射

- schema：`service`
- 子模块：客服会话（`inbox`）、工单（`tickets`）、客户 360（`customers`）。
- 只读引用：交易域订单/物流（只读 API/只读投影，`order_id` 不落订单业务表）；平台域用户/角色（客服分配）、Chat Gateway 会话（Redis 运行态）；营销域邮件活动只读客户 ID。
- 不负责：订单/退款/库存写入（trade）、发信通道（platform 邮件网关）、客服账号/权限（platform）。
- 权限点建议：`service:read`、`service:conversation`、`service:ticket`、`service:customer`、`service:merge`、`service:blacklist`、`service:export`。

| 页面路由 | 页面 | 对应 API 资源 |
|---|---|---|
| `/service-inbox` | 客服会话 | `/conversations`、`/ai-drafts`、`/refund-suggestions`、WS `/ws/chat/agent` |
| `/service-tickets` | 工单 | `/tickets`、`/sla-rules` |
| `/service-customer360` | 客户 360 | `/customers`、`/customers/{id}/timeline` |

---

---

## 2. 关键数据结构

### 2.1 会话与聊天实时协议

- 访客侧（站点挂件）与客服侧（ERP）通过 `chat-gateway` 建立 WebSocket：
  - 客服端：先调用 `POST /api/v1/service/ws-tickets`（携带正常认证）换取一次性短期 `ws_ticket`，再连接 `wss://{host}/ws/chat/agent?ticket={ws_ticket}`；`ws_ticket` 30–60 秒有效、一次性消费、绑定用户与站点范围；禁止在 URL 中携带 `access_token`/`session_token`，网关日志禁止记录票据。
  - 访客端：挂件先调用 `POST /api/v1/service/visitor/ws-tickets`（body/header 携带短期 `session_token`）换取一次性 `ws_ticket`，再连接 `wss://{host}/ws/chat/visitor?ticket={ws_ticket}&store_id=...`；同样禁止在 URL 放长期 token。
- 消息帧（双向统一，`type=message`）：
  ```json
  {
    "type": "message",
    "conversation_id": "uuid",
    "message": {
      "client_message_id": "uuid-client-msg",
      "content_type": "text",
      "content": "多久发货？",
      "attachments": []
    }
  }
  ```
- 服务端推送：
  - `message.created`（含 `message.id`、`conversation_id`、`sender_type`、`client_message_id`）
  - `message.ack`（客户端幂等确认）
  - `conversation.assigned`、`conversation.updated`、`typing`、`conversation.closed`
  - `error`（`code`、`message`、`retryable`）
- 重连：客户端携带 `last_message_id` 调用 `GET /conversations/{id}` 或 REST 补拉 `GET /conversations/{id}/messages?after_id=...`；`client_message_id` 去重，不丢不重。
- 高峰期：排队（`status=waiting`）、限流（Redis 计数）、离线留言转邮件。

### 2.2 会话回复与 AI 草稿门禁

- `ai_reply_draft` 为建议态；`POST /conversations/{id}/actions/reply` 才写入 `message`（`sender_type=agent`）并标记 `is_ai_assisted`（如果来自草稿）；未确认草稿不会发送。
- 客服列表「未读」由 `unread_count` 维护；打开会话调用 `POST /conversations/{id}/actions/mark-read`（可选）清零。

---

---

## 3. API 接口（`/api/v1/service`）

> 通用约定：所有创建/状态变更/外部调用写接口支持 `Idempotency-Key: <ulid>`；会修改带 `version` 聚合状态的动作接口（分配、关闭、摘要编辑、SLA 规则、工单状态动作等）需传 `version`（或 `If-Match`）；追加型/幂等型动作（reply、generate-ai-draft、refund-suggestion、offline-message、mark-read）使用 `Idempotency-Key` 或 `client_message_id` 幂等，不强制 `version`；重复 `client_message_id` 且载荷一致时返回原消息并带 `Idempotent-Replayed: true`，载荷不一致才返回 `409 IDEMPOTENCY_CONFLICT`。

### 3.1 客服会话

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/conversations` | 会话列表（收件箱） | `service:read` | `store_id,status,assigned_agent_id,sla_status=normal|at_risk|overdue,q,page,page_size` | 分页会话（访客/客户、类型、最近消息、时间、未读、SLA、分配）；在线状态由 chat-gateway 提供或另设筛选，不依赖数据库列 |
| GET | `/conversations/summary` | 会话视图计数 | `service:read` | 同筛选 | `{waiting,active,closed,overdue}` |
| GET | `/conversations/{id}` | 会话详情（聊天 + 上下文） | `service:read` | — | 会话 + 访客/客户上下文（脱敏）+ 只读订单/物流摘要 + `ai_drafts` 最新 1 条 + `messages`（分页） |
| GET | `/conversations/{id}/messages` | 消息分页/补拉 | `service:read` | `before_id` 或 `after_id`、`limit` | 消息列表（时间/发送方/内容/附件/`client_message_id`） |
| POST | `/conversations/{id}/actions/assign` | 分配客服 | `service:conversation` | `{to_agent_id, reason?, version}` | 会话（`assigned_agent_id`）+ 分配记录（`reason` 落 `conversation_assignment.reason`）+ 推送 `conversation.assigned` |
| POST | `/conversations/{id}/actions/reply` | 客服确认发送回复（支持采纳草稿） | `service:conversation` | `{content, content_type?, attachments?, client_message_id, ai_draft_id?, mode:"send"|"accept_edit"}` | `201` message + 可选草稿状态更新（`edited_content`/`final_message_id`）+ 推送；重复 `client_message_id` 幂等返回原消息 |
| POST | `/conversations/{id}/actions/close` | 关闭会话（可生成摘要） | `service:conversation` | `{resolution?, generate_summary?:true, version}` | 会话 `closed`、保存 `resolution` + summary |
| POST | `/conversations/{id}/actions/transfer-ticket` | 会话转工单（`close_conversation=true` 时需 `service:conversation` + `version`） | `service:ticket`（关闭会话时同时需 `service:conversation`） | `{type, priority?, title?, description?, assignee_id?, sla_rule_id?, close_conversation?:false, version?}`（`close_conversation=true` 时 `version` 必填） | `201 {ticket, conversation}`；`close_conversation=true` 时同事务乐观锁关闭会话并返回最终状态；版本不符 `409 VERSION_CONFLICT`，状态不允许 `422 SERVICE_CONVERSATION_INVALID_STATE` |
| POST | `/conversations/{id}/actions/generate-ai-draft` | 生成 AI 回复草稿（R1） | `service:conversation` | `{instructions?, max_length?}` | `201 ai_reply_draft`（同步，建议态）或 `202 {task_id, run_id, status:"queued", poll_url}`（异步时轮询 Agent Run） |
| POST | `/conversations/{id}/actions/refund-suggestion` | 提交退款建议（不执行退款） | `service:conversation` | `{order_id, type, amount, currency, reason, evidence[]}`（`type` 对齐 `trade.aftersale.type`；调用交易域时补 `source:"service_agent"` 并复用 `Idempotency-Key`） | `201 {refund_suggestion, trade_aftersale?}`（交易域创建售后单后回填 `trade_aftersale_id`，状态 `submitted`） |
| POST | `/conversations/{id}/actions/offline-message` | 离线留言转邮件（访客离线时） | `service:conversation` | `{visitor_email, content}` | `201 offline_message`（响应仅返回脱敏邮箱）+ 发信任务（平台邮件网关） |
| POST | `/conversations/{id}/actions/mark-read` | 标记已读（按消息位置条件更新，避免覆盖并发新消息未读） | `service:conversation` | `{last_read_message_id}` | 仅将 `<= last_read_message_id` 的消息视为已读并重算 `unread_count`（不无条件清零）；记录 `agent_last_read_message_id` |
| GET | `/conversations/{id}/summary` | 会话摘要/意图 | `service:read` | — | `conversation_summary` |
| PATCH | `/conversations/{id}/summary` | 人工编辑摘要 | `service:conversation` | `{summary?, todo?, version}` | 更新后的摘要（记录 `edited_by/edited_at`） |
| POST | `/ws-tickets` | 客服端换取一次性 WebSocket 票据 | `service:read` | — | `{ws_ticket, expires_at}`（30–60 秒有效、一次性） |
| POST | `/visitor/ws-tickets` | 访客挂件换取一次性 WebSocket 票据 | 访客短期 `session_token`（header/body） | `{store_id, visitor_id, session_token}` | `{ws_ticket, expires_at}` |

**`GET /conversations/{id}` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-conv-1",
    "code": "CV-1001",
    "store_id": "uuid-s01",
    "store_code": "S01",
    "visitor_id": "visitor-9f2",
    "customer": {
      "id": "uuid-customer-102",
      "code": "C-102",
      "display_name": "王女士",
      "email_masked": "w***@example.com",
      "blacklisted": false,
      "order_count": 3,
      "total_spent_amount": "128.40",
      "currency": "USD"
    },
    "status": "active",
    "priority": "normal",
    "intent_type": "pre_sale",
    "assigned_agent_id": "uuid-agent-1",
    "sla": { "first_response_due_at": "2026-11-18T10:25:00Z", "status": "normal" },
    "unread_count": 0,
    "order_context": [
      { "order_id": "uuid-order-8821", "order_no": "SO-8821", "total_amount": "59.98", "status": "pending_fulfillment", "tracking_no": null, "logistics_note": "未生成" }
    ],
    "ai_draft": {
      "id": "uuid-draft-1",
      "content": "通常 3–5 个工作日发货，发货后会同步物流单号。",
      "evidence": [{ "type": "policy", "ref": "shipping_policy@v2" }],
      "confidence": "0.870",
      "status": "suggested"
    },
    "messages": [
      { "id": 101, "sender_type": "visitor", "content": "多久发货？", "created_at": "2026-11-18T10:20:00Z" },
      { "id": 102, "sender_type": "agent", "content": "通常 3–5 个工作日发货，发货后会同步物流单号。", "is_ai_assisted": true, "ai_draft_id": "uuid-draft-1", "created_at": "2026-11-18T10:24:00Z" }
    ],
    "created_at": "2026-11-18T10:20:00Z"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /conversations/{id}/actions/reply` 请求/响应示例**

```json
// Request
{
  "content": "通常 3–5 个工作日发货，发货后会同步物流单号。",
  "content_type": "text",
  "client_message_id": "c-8f1d0e2a",
  "ai_draft_id": "uuid-draft-1",
  "mode": "send"
}
// Response data
{
  "message": {
    "id": 103,
    "conversation_id": "uuid-conv-1",
    "sender_type": "agent",
    "sender_id": "uuid-agent-1",
    "content_type": "text",
    "content": "通常 3–5 个工作日发货，发货后会同步物流单号。",
    "is_ai_assisted": true,
    "ai_draft_id": "uuid-draft-1",
    "client_message_id": "c-8f1d0e2a",
    "created_at": "2026-11-18T10:24:00Z"
  },
  "ai_draft": { "id": "uuid-draft-1", "status": "accepted", "reviewed_by": "uuid-agent-1", "final_message_id": 103 }
}
```

### 3.2 AI 草稿

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/ai-drafts` | 会话的 AI 草稿列表 | `service:read` | `conversation_id,status,page,page_size` | 分页草稿 |
| GET | `/ai-drafts/{id}` | 草稿详情/依据 | `service:read` | — | 草稿内容/证据/置信度/`version`/状态 |
| POST | `/ai-drafts/{id}/actions/accept` | 采纳草稿（不发送则仅标记） | `service:conversation` | `{edited_content?, version}` | 草稿 `accepted`/`edited`，编辑内容写 `edited_content`（保留原始 `content`）；发送仍走 `reply` |
| POST | `/ai-drafts/{id}/actions/reject` | 忽略草稿 | `service:conversation` | `{reason?, version}` | 草稿 `rejected` + 反馈审计 |

### 3.3 工单

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/tickets` | 工单列表 | `service:read` | `status,sla_status,assignee_id,type,store_id,date_from,date_to,q,page,page_size` | 分页工单（编号/客户/类型/SLA/状态/负责人） |
| POST | `/tickets` | 新建工单 | `service:ticket` | `{store_id, customer_id?, conversation_id?, type, priority?, title, description?, assignee_id?, sla_rule_id?}`（`store_id` 必填并校验 `site_scope`；若提供 `conversation_id`/`customer_id`，校验其站点与 `store_id` 一致） | `201 ticket`（记录 `sla_rule_id` 并计算 due） |
| GET | `/tickets/{id}` | 工单详情 | `service:read` | — | 工单 + 会话引用 + 只读订单上下文 + 活动记录 |
| PATCH | `/tickets/{id}` | 编辑工单（白名单：`title,description,priority,type`） | `service:ticket` | 可改字段 + `version` | 更新后的工单；禁止修改 `code/store_id/status/sla_*/closed_*/resolution` |
| POST | `/tickets/{id}/actions/assign` | 分配/改派负责人 | `service:ticket` | `{assignee_id, reason?, version}` | 工单 + activity（首次分配可推进 `pending→processing`） |
| POST | `/tickets/{id}/actions/reply` | 处理记录/回复 | `service:ticket` | `{content, notify_customer?:false, version}` | activity 记录；首次处理推进 `pending→processing` |
| POST | `/tickets/{id}/actions/close` | 关闭工单 | `service:ticket` | `{resolution?, version}` | 有 `resolution` → `completed`，否则 `closed`；+ activity |
| GET | `/sla-rules` | SLA 规则列表 | `service:read` | `store_id,enabled` | SLA 规则列表 |
| PUT | `/sla-rules/{id}` | 维护 SLA 规则 | `service:ticket` | 规则字段 + `version` | SLA 规则（管理员权限建议） |

**`POST /tickets` 请求/响应示例**

```json
// Request
{
  "store_id": "uuid-s01",
  "customer_id": "uuid-customer-102",
  "conversation_id": "uuid-conv-1",
  "type": "logistics_consult",
  "priority": "normal",
  "title": "物流咨询",
  "description": "客户询问发货进度",
  "sla_rule_id": "uuid-sla-1"
}
// Response data
{
  "id": "uuid-ticket-501",
  "code": "TK-501",
  "store_id": "uuid-s01",
  "customer_id": "uuid-customer-102",
  "conversation_id": "uuid-conv-1",
  "type": "logistics_consult",
  "priority": "normal",
  "status": "pending",
  "sla_status": "normal",
  "first_response_due_at": "2026-11-18T10:50:00Z",
  "sla_due_at": "2026-11-18T12:30:00Z",
  "assignee_id": null,
  "created_at": "2026-11-18T10:30:00Z"
}
```

### 3.4 客户 360

> 租户隔离：`service.customer` 为公司级共享主数据，但客户 360 及所有子资源必须按当前用户 `site_scope` 过滤：`GET /customers` 的 `store_id` 与授权站点取交集；`GET /customers/{id}` 及 `/timeline`、`/orders`、`/conversations`、`/tickets`、统计/黑名单仅返回授权站点可访问的身份、会话、工单、订单投影与记录，越权返回 `403 SITE_SCOPE_DENIED`；全站客户视图仅限 `site_scope=all` 或具备审计/管理权限的角色并写审计。

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/customers` | 客户搜索/列表（按 `customer_identity.store_id` 授权站点 EXISTS 过滤，不按主站点 `customer.store_id` 过滤） | `service:read` | `q,store_id,blacklisted,page,page_size` | 分页客户（编号/名称/脱敏邮箱/站点/标签/黑名单） |
| GET | `/customers/{id}` | 客户 360 档案（`store_id` 必填并校验 `site_scope`；`stats`/`blacklist`/`recent` 仅返回该站点数据；`site_scope=all` 可显式传 `store_id` 切换或请求按站点分组） | `service:read` | `store_id` | 档案 + identities + 该站点 stats/blacklist + 关联会话/工单/订单摘要（订单只读） |
| GET | `/customers/{id}/timeline` | 客户时间线 | `service:read` | `page,page_size` | 时间线事件（会话/工单/订单关联/合并/黑名单） |
| GET | `/customers/{id}/orders` | 只读订单/物流上下文 | `service:read` | `page,page_size` | 交易域只读投影（订单号/金额/状态/物流，不可编辑） |
| GET | `/customers/{id}/conversations` | 历史会话 | `service:read` | `page,page_size` | 会话列表 |
| GET | `/customers/{id}/tickets` | 关联工单 | `service:read` | `page,page_size` | 工单列表 |
| POST | `/customers/actions/merge` | 合并身份（人工确认；跨站合并需 `site_scope=all` 或目标/来源站点均授权） | `service:merge` | `{store_id, target_customer_id, source_customer_ids:[...], reason, target_version, source_versions?:{customer_id:version}}`（`store_id` 校验 `site_scope` 并写入 `merge_record.store_id`；版本不符 `409 VERSION_CONFLICT`） | 合并结果 + merge_record + 时间线 |
| POST | `/customers/{id}/actions/blacklist` | 加入黑名单 | `service:blacklist` | `{store_id, reason, reason_code?}`（校验 `site_scope`；`reason_code` 为受限枚举，禁止隐式全局） | 黑名单记录 + 时间线 |
| POST | `/customers/{id}/actions/unblacklist` | 移出黑名单 | `service:blacklist` | `{blacklist_id, reason}`（`reason` 写 `revoked_reason`） | 记录 `revoked` |
| POST | `/customers/{id}/actions/export` | 授权导出客户数据（异步，透传平台 `/exports` 自动创建 `data_export` 审批） | `export:data` + `service:export` | `{format:"csv"|"json", scope?}`（校验站点范围；平台按 `report_type=customers` 创建敏感导出审批） | `202 {task_id,status:"pending_approval"|"queued",approval_id?,poll_url}` + 审计；审批通过后平台生成文件并给 `file_id` |
| GET | `/refund-suggestions` | 退款建议列表 | `service:read` | `conversation_id,ticket_id,status,store_id,page,page_size` | 分页退款建议（含 `trade_aftersale_id`/`approval_id`） |
| GET | `/refund-suggestions/{id}` | 退款建议详情 | `service:read` | — | 退款建议 + 审批/交易域回填状态 |

**`GET /customers/{id}` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-customer-102",
    "code": "C-102",
    "display_name": "王女士",
    "store_id": "uuid-s01",
    "email_masked": "w***@example.com",
    "status": "active",
    "tags": [],
    "blacklist": null,
    "identities": [
      { "identity_type": "visitor_id", "store_id": "uuid-s01", "is_primary": false, "verified": false },
      { "identity_type": "email", "store_id": "uuid-s01", "is_primary": true, "verified": true }
    ],
    "stats": {
      "order_count": 3,
      "total_spent_amount": "128.40",
      "currency": "USD",
      "refreshed_at": "2026-11-18T10:00:00Z"
    },
    "recent": {
      "order": { "order_id": "uuid-order-8821", "order_no": "SO-8821", "total_amount": "59.98", "status": "pending_fulfillment" },
      "ticket": { "id": "uuid-ticket-501", "code": "TK-501", "type": "logistics_consult", "status": "processing" },
      "conversation": { "id": "uuid-conv-1", "intent_type": "pre_sale", "last_message_at": "2026-11-18T10:24:00Z", "status": "active" },
      "sla_status": "normal"
    },
    "created_at": "2026-11-01T09:00:00Z"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

---

---

## 4. 错误码（域内）

| 错误码 | HTTP | 含义 |
|---|---|---|
| `SERVICE_CONVERSATION_NOT_FOUND` | 404 | 会话不存在 |
| `SERVICE_CONVERSATION_INVALID_STATE` | 422 | 会话状态不允许（已关闭/未分配等） |
| `SERVICE_AGENT_NOT_AVAILABLE` | 422 | 客服不在线/无权限接收 |
| `IDEMPOTENCY_CONFLICT` | 409 | 同一 `client_message_id` 但载荷不一致（载荷一致时返回原消息 + `Idempotent-Replayed: true`） |
| `SERVICE_AI_DRAFT_NOT_FOUND` | 404 | AI 草稿不存在 |
| `SERVICE_AI_DRAFT_INVALID_STATE` | 422 | 草稿已被处理/过期 |
| `SERVICE_TICKET_NOT_FOUND` | 404 | 工单不存在 |
| `SERVICE_TICKET_INVALID_STATE` | 422 | 工单状态不允许操作 |
| `SERVICE_SLA_RULE_NOT_FOUND` | 404 | SLA 规则不存在 |
| `SERVICE_CUSTOMER_NOT_FOUND` | 404 | 客户不存在 |
| `SERVICE_CUSTOMER_MERGE_CONFLICT` | 409 | 合并目标/来源冲突 |
| `SERVICE_CUSTOMER_ALREADY_MERGED` | 422 | 客户已合并 |
| `SERVICE_BLACKLIST_DUPLICATE` | 409 | 已在黑名单 |
| `SERVICE_REFUND_SUGGESTION_INVALID` | 422 | 退款建议校验失败（订单不存在/金额非法等） |
| `SERVICE_ORDER_READONLY` | 403 | 客服不可修改订单/直接退款（须走建议+审批） |
| `SERVICE_EXPORT_FORBIDDEN` | 403 | 无导出授权 |

---

---

## 5. 事件（Outbox，生产/消费）

| 事件 | 方向 | payload 关键字段 |
|---|---|---|
| `service.conversation.started` | 生产 | `conversation_id, store_id, visitor_id, customer_id?, intent_type?` |
| `service.conversation.assigned` | 生产 | `conversation_id, store_id, from_agent_id, to_agent_id, method` |
| `service.conversation.closed` | 生产 | `conversation_id, store_id, closed_at, closed_by, summary_id?` |
| `service.message.created` | 生产（实时由 chat-gateway 推送） | `conversation_id, message_id, store_id, sender_type, created_at`（不含完整 PII 内容） |
| `service.ai_draft.generated` | 生产 | `draft_id, conversation_id, store_id, confidence, agent_run_id`（`confidence` 为字符串小数如 `"0.870000"`） |
| `service.ticket.created` | 生产 | `ticket_id, code, store_id, type, priority, sla_rule_id?, sla_due_at` |
| `service.ticket.sla_overdue` | 生产 | `ticket_id, code, store_id, sla_due_at, assignee_id` |
| `service.customer.merged` | 生产 | `target_customer_id, source_customer_ids, store_id, merged_by` |
| `service.customer.blacklisted` | 生产 | `customer_id, store_id, blacklist_id, reason_code?`（不传自由文本 `reason`，避免 PII 进入总线） |
| `service.refund.suggested` | 生产 | `suggestion_id, conversation_id, order_id, type, amount, currency, trade_aftersale_id?`（`amount` 为十进制字符串） |
| `trade.order.received` / `trade.order.status_changed` / `trade.order.shipped` / `trade.refund.executed` | 消费 | 刷新 `customer_stats_snapshot`、客户时间线（只读摘要） |
| `trade.refund.requested` / `trade.refund.approved` / `trade.aftersale.status_changed` | 消费 | `requested` 按 `aftersale_id` 匹配 `refund_suggestion.trade_aftersale_id` 回填 `refund_id`/`approval_id`；`approved` 按 `refund_id` 匹配并回写建议状态；`trade.aftersale.status_changed` 在 `to='rejected'` 时按 `aftersale_id` 置建议 `rejected` |
| `platform.approval.decided` | 消费 | 按 `approval_id` 回写退款建议状态（`accepted`/`rejected`）与工单相关状态；无匹配 `approval_id` 时忽略并告警（不按自由文本/兜底猜测） |
| `platform.approval.cancelled` / `platform.approval.expired` | 消费 | 按 `approval_id` 幂等清理退款建议/工单的审批绑定；建议置 `expired`（或按交易域售后结果收敛）并写时间线；无匹配 `approval_id` 时写入 Inbox `pending_link`，待 `trade.refund.requested` 回填映射后补偿处理 |
| `platform.email.sent` / `platform.email.failed` | 消费 | 按 `mail_task_id` 回写 `offline_message.mail_status` |

- 幂等键示例：`conversation.started:{conversation_id}`、`ticket.created:{ticket_id}`、`refund.suggested:{suggestion_id}`、`approval.decided:{approval_id}`；消费事件统一按 `event_id` 写入 `service.event_inbox` 去重。
- 事件 payload 不携带完整聊天原文/邮箱明文；需要上下文时消费者回查域 API。

---

---

## 6. 页面动作 ↔ API 映射

| 前端动作 | 页面 | API |
|---|---|---|
| 会话列表 / 切换会话 / 聊天记录 | 客服会话 | `GET /conversations`、`GET /conversations/{id}`、`GET /conversations/{id}/messages`、WS 订阅 |
| 发送回复 / 使用 AI 草稿 | 客服会话 | `POST /conversations/{id}/actions/reply`（`ai_draft_id` + `mode`）、`POST /ai-drafts/{id}/actions/{accept|reject}` |
| 转工单 / 退款建议 / 关闭会话 | 客服会话 | `POST /conversations/{id}/actions/transfer-ticket`、`/refund-suggestion`、`/close` |
| 分配会话 / 离线留言 | 客服会话 | `POST /conversations/{id}/actions/assign`、`/offline-message` |
| 工单列表/筛选/新建/分配/回复/关闭 | 工单 | `GET/POST /tickets`、`POST /tickets/{id}/actions/{assign|reply|close}` |
| 客户 360 查看 / 合并身份 / 加黑名单 / 导出 | 客户 360 | `GET /customers/{id}`、`POST /customers/actions/merge`、`POST /customers/{id}/actions/blacklist`、`POST /customers/{id}/actions/export` |
| 退款建议查看 | 客服会话 | `GET /refund-suggestions`、`GET /refund-suggestions/{id}` |

---

---

## 7. 待确认项

1. 客户跨站点合并策略：客户表有主 `store_id`，身份表保留各站点；合并后其他站点客服是否可见（站点隔离 vs 公司级客户 360）需产品确认。
2. 会话排队与自动分配规则（在线客服、技能组、SLA 优先级）由规则引擎还是简单轮询，待 OQ-02/OQ 客服在线时段确认。
3. 离线留言转邮件使用的站点邮箱与发件身份配置在平台域发信通道，具体模板与解冻策略待确认。
4. 工单 `completed` 与 `closed` 是否区分（前端只展示「已完成」）可按实现简化；本文保留两态以支持质检/回访。
5. 访客身份识别依赖站点挂件（App Embed vs ScriptTag）OQ-01 尚未定；`visitor_id`/session token 生成在 `chat-gateway`。
6. 客户数据导出格式与审批要求（是否需审批）待合规确认。
