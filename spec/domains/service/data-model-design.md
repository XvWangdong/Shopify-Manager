# 客服域（Service）数据表设计

> 位置：`spec/domains/service/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F12、US-11）、`../../domain-module-design.md`（4.4）、`../../agent-design.md`（5.3 Service Agent 子图）、`../../ui-draft/page-designs.md`（3.5 客服域）、`../../data-model-conventions.md`、`./api-design.md`
> 前端页面：`frontend/src/pages/service.tsx`、`frontend/src/components.tsx`（`InboxPage`：会话列表/聊天/客户上下文）
> 说明：本文定义 service 域 `service` schema 的数据表、字段类型、索引约束与数据归属；API 接口、JSON 请求/响应格式、错误码与事件见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。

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

## 2. 数据表（schema `service`）

### 2.1 `service.customer`（客户主数据，唯一来源）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 客户 ID（`code` 展示如 `C-102`） |
| code | varchar(32) UNIQUE | 客户编号，如 `C-102` |
| display_name | varchar(128) | 展示名（如「王女士」） |
| store_id | uuid NULL | 主站点（首次来源站点；客户为公司级共享主数据，身份表保留各站点，站点访问由 `customer_identity.store_id` 与用户站点范围约束） |
| email_encrypted | text NULL | 邮箱加密存储 |
| email_hash | varchar(128) NULL | 邮箱 HMAC-SHA256（全局唯一匹配/去重） |
| email_masked | varchar(128) NULL | 脱敏展示（如 `w***@example.com`） |
| phone_encrypted / phone_masked | text NULL / varchar(64) NULL | 手机号（可选） |
| locale | varchar(16) NULL | 语言 |
| status | varchar(16) | `active` / `merged`（被合并到其他客户，目标见 `merged_into_customer_id`） |
| merged_into_customer_id | uuid NULL | 被合并目标（合并后 `status=merged`） |
| first_seen_at / last_active_at | timestamptz | 首次出现/最近活跃 |
| tags | text[] | 标签（如 vip、高频售后） |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 唯一索引：`(email_hash) WHERE email_hash IS NOT NULL AND status='active'`（公司级唯一：同一邮箱在不同站点识别到已有客户时，新增 `customer_identity` 指向同一 `customer`，不重复建客户）；索引 `(code)`、`(store_id)`、`(last_active_at desc)`。
- 隐私：最小化采集；明文邮箱不直接落表（HMAC/MD5 等加 pepper 哈希 + 加密 + 脱敏）；导出需授权并审计。

### 2.2 `service.customer_identity`（访客/客户身份）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| customer_id | uuid FK → customer.id | 归属客户 |
| store_id | uuid NOT NULL | 站点 |
| identity_type | varchar(24) | `visitor_id` / `shopify_customer_id` / `email` / `phone` / `device` |
| identity_value_hash | varchar(128) | 身份值哈希 |
| identity_value_encrypted | text NULL | 身份值加密（按需解密） |
| is_primary | boolean | 是否主身份 |
| verified | boolean | 是否已验证 |
| first_seen_at / last_seen_at | timestamptz | |
| created_at | timestamptz | |

- 唯一索引：`(store_id, identity_type, identity_value_hash)`；索引 `(customer_id)`。
- 访客身份疑似重复：不自动合并，由人工确认合并（`POST /customers/actions/merge`）；合并写 `customer_merge_record`。

### 2.3 `service.customer_merge_record`（身份合并记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 操作站点（RLS） |
| target_customer_id | uuid FK → customer.id | 合并后主客户 |
| source_customer_ids | uuid[] | 被合并客户 ID 列表 |
| moved_identity_ids | uuid[] | 转移的身份 |
| reason | varchar(256) | 合并原因 |
| merged_by | uuid | 操作人 |
| created_at | timestamptz | |

- 合并约束：目标客户不能是被合并状态；源客户的会话/工单引用更新到目标客户（或保留历史引用并加 target 标记）；原客户置 `status=merged`、`merged_into_customer_id=target`；不物理删除。

### 2.4 `service.customer_stats_snapshot`（客户 360 统计缓存，按站点）

| 字段 | 类型 | 说明 |
|---|---|---|
| customer_id | uuid PK FK → customer.id | 客户（复合主键 `(customer_id, store_id)`） |
| store_id | uuid PK | 站点（RLS；按站点分别刷新/汇总，单站点角色仅可见授权站点行） |
| order_count | integer | 订单数（来自交易域只读投影） |
| total_spent_amount | numeric(18,2) | 累计消费（USD 折算或原币种汇总，注明币种） |
| currency | char(3) | 统计币种，默认 USD |
| last_order_at | timestamptz NULL | 最近下单 |
| last_ticket_id / last_conversation_id | uuid NULL | 最近工单/会话引用 |
| refreshed_at | timestamptz | 刷新时间 |
| source_note | varchar(128) | `trade:readonly_projection` |

- 本表只是只读快照，订单数据主权在交易域；刷新由事件（`trade.order.received` / `trade.order.status_changed` / `trade.order.shipped` / `trade.refund.executed`，按事件 `store_id` 刷新对应站点行）或定时任务触发；跨站汇总仅 `site_scope=all` 角色可聚合。

### 2.5 `service.customer_blacklist`（黑名单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| customer_id | uuid FK → customer.id | 客户 |
| store_id | uuid NOT NULL | 站点级黑名单（写操作必须校验 `site_scope`） |
| reason | text | 加入原因（详细备注，不进入事件总线） |
| reason_code | varchar(32) NULL | 原因码：`abuse` / `chargeback` / `spam` / `fraud` / `manual` / `other`（事件只传该字段） |
| status | varchar(16) | `active` / `revoked` |
| created_by / created_at | uuid / timestamptz | |
| revoked_by / revoked_at / revoked_reason | uuid / timestamptz / text NULL | 移出留痕 |
| version | integer | 乐观锁 |

- 部分唯一索引：`(customer_id, store_id) WHERE status='active'`。如需全公司黑名单，另设 `scope='global'` 与独立 `service:blacklist_global` 权限，不得通过省略 `store_id` 隐式表达。

### 2.6 `service.conversation`（会话）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 会话号，如 `CV-1001` |
| store_id | uuid NOT NULL | 站点 |
| visitor_id | varchar(128) | 访客 ID（站点挂件生成） |
| sla_status | varchar(16) | `normal` / `at_risk` / `overdue`（定时任务/回复动作维护，供列表筛选） |
| resolution | text NULL | 关闭结论 |
| customer_id | uuid NULL FK → customer.id | 关联客户（可空，识别后回填） |
| channel | varchar(16) | `site_chat`（站内聊天） |
| status | varchar(16) | `waiting`（排队）/ `active`（进行中）/ `closed`（已关闭）/ `missed`（未响应）/ `offline`（离线留言） |
| priority | varchar(8) | `low` / `normal` / `high` / `urgent` |
| intent_type | varchar(24) NULL | `pre_sale`（售前）/ `after_sale`（售后）/ `other` |
| tags | text[] | 会话标签 |
| assigned_agent_id | uuid NULL | 当前客服（逻辑引用 platform.user） |
| assigned_at | timestamptz NULL | 分配时间 |
| sla_rule_id | uuid NULL | 适用 SLA |
| first_response_at | timestamptz NULL | 首次人工响应时间 |
| first_response_due_at | timestamptz NULL | 首响截止（SLA） |
| last_message_at | timestamptz | 最近消息时间 |
| last_message_preview | varchar(256) NULL | 最近消息摘要（列表展示） |
| unread_count | integer | 客服未读数 |
| agent_last_read_message_id | bigint NULL | 客服最近已读消息位置（mark-read 以此条件计算未读） |
| visitor_offline_email_encrypted | text NULL | 离线留言邮箱（加密存储） |
| visitor_offline_email_hash | varchar(128) NULL | 离线留言邮箱哈希（匹配） |
| visitor_offline_email_masked | varchar(128) NULL | 离线留言邮箱脱敏展示 |
| closed_at / closed_by | timestamptz / uuid NULL | 关闭信息 |
| summary_id | uuid NULL | 最新会话摘要 |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 索引：`(store_id, status, last_message_at desc)`、`(store_id, status, sla_status, last_message_at desc)`、`(assigned_agent_id, status)`、`(visitor_id)`、`(customer_id)`、`(first_response_due_at)`。
- 状态迁移：`waiting → active`（分配或首次人工回复）；`waiting/active → missed`（SLA 首响超时且无人响应）；`missed → active`（分配/人工回复）、`missed → offline`（访客留言）、`missed → closed`（人工关闭）；`waiting/active/missed → offline`（访客离线留言）；`waiting/active/missed/offline → closed`（人工关闭）；非法迁移 `422 SERVICE_CONVERSATION_INVALID_STATE`。SLA 状态由首响/超时定时任务同步维护。
- 实时：Chat Gateway 推送；断线重连按 `last_message_id` 补拉；断线期间消息仍落库，不丢不重。`online` 状态由 chat-gateway 维护，不落本表（见 API 说明）。

### 2.7 `service.conversation_assignment`（分配记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| conversation_id | uuid FK → conversation.id | |
| store_id | uuid NOT NULL | 站点（RLS） |
| from_agent_id / to_agent_id | uuid NULL | 原/新客服 |
| assigned_by | uuid NULL | 操作人（自动分配可空） |
| method | varchar(16) | `auto`（规则/排队）/ `manual` |
| reason | varchar(256) NULL | 原因/备注 |
| created_at | timestamptz | |

### 2.8 `service.message`（会话消息）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | 递增便于分页/补拉，对外用 `id` |
| conversation_id | uuid FK → conversation.id | 会话 |
| store_id | uuid NOT NULL | 站点（RLS） |
| client_message_id | varchar(128) NOT NULL | 客户端幂等键（同会话唯一，防重复/补拉；系统消息由服务端生成稳定值） |
| sender_type | varchar(16) | `visitor` / `agent` / `system` |
| sender_id | uuid NULL | 客服用户 ID（访客系统会话可空） |
| content_type | varchar(16) | `text` / `image` / `file` / `system` |
| content | text | 文本内容 |
| attachments | jsonb | `[{file_id, mime, name, size}]`（下载 URL 由平台文件服务换取，不落持久 URL） |
| is_ai_assisted | boolean | 是否基于 AI 草稿发送（留痕） |
| ai_draft_id | uuid NULL FK → ai_reply_draft.id | 使用的 AI 草稿（逻辑关联，可空） |
| created_at | timestamptz | |

- 唯一索引：`(conversation_id, client_message_id)`；索引：`(store_id, conversation_id, id)`。
- 消息只保存实际发送的访客/客服消息；AI 草稿单独存 `ai_reply_draft`，不被当作已发送消息。

### 2.9 `service.ai_reply_draft`（AI 回复草稿）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| conversation_id | uuid FK → conversation.id | 会话 |
| store_id | uuid NOT NULL | 站点（RLS） |
| content | text | 原始草稿内容 |
| edited_content | text NULL | 人工编辑后的内容（`accept` 带 `edited_content` 时） |
| evidence | jsonb | 引用依据（订单/政策/SOP 检索来源） |
| confidence | numeric(9,6) NULL | 置信度（0–1，API 字符串小数） |
| model_version / prompt_version | varchar(64) NULL | |
| agent_run_id | uuid NULL | 逻辑引用 |
| status | varchar(16) | `suggested`（待确认）/ `accepted`（人工已采纳，可不发送）/ `edited`（编辑后采纳）/ `rejected`（忽略）/ `expired` |
| reviewed_by | uuid NULL | 确认客服 |
| reviewed_at | timestamptz NULL | |
| final_message_id | bigint NULL FK → message.id | 关联实际发送消息（未发送可空） |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 索引：`(store_id, conversation_id, created_at desc)`。AI 只生成草稿，必须人工确认后由 `POST /conversations/{id}/actions/reply` 发送；采纳/忽略写审计与 `agent.feedback`。

### 2.10 `service.offline_message`（离线留言）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| conversation_id | uuid FK → conversation.id | 会话（`status=offline`） |
| store_id | uuid NOT NULL | 站点（RLS） |
| visitor_email_encrypted | text NULL | 留言邮箱（加密存储） |
| visitor_email_hash | varchar(128) NULL | 留言邮箱哈希 |
| visitor_email_masked | varchar(128) NULL | 留言邮箱脱敏展示 |
| content | text | 留言内容 |
| mail_status | varchar(16) | `pending` / `sent` / `failed` |
| mail_task_id | uuid NULL | 平台发信任务/事件引用 |
| created_at / updated_at | timestamptz | |

- 离线留言转站点邮箱由平台域邮件网关发送；平台域 `platform.email.sent` / `platform.email.failed` 事件（按 `mail_task_id` 幂等）回写发送结果，失败可人工重试。

### 2.11 `service.conversation_summary`（会话摘要/意图）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| conversation_id | uuid FK → conversation.id | 会话 |
| store_id | uuid NOT NULL | 站点（RLS） |
| summary | text | 摘要 |
| intent | varchar(32) NULL | 意图 |
| sentiment | varchar(16) NULL | `positive` / `neutral` / `negative` |
| todo | text NULL | 待办/下一步建议 |
| suggested_ticket | jsonb NULL | 建议工单 `{type, priority, reason}` |
| model_version / prompt_version | varchar(64) NULL | |
| agent_run_id | uuid NULL | |
| edited_by / edited_at | uuid / timestamptz NULL | 人工可编辑 |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 索引：`(store_id, conversation_id, created_at desc)`；查看/编辑接口见 API `/conversations/{id}/summary`。

### 2.12 `service.sla_rule`（SLA 规则）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NULL | 站点级或全局（空） |
| name | varchar(128) | 规则名 |
| priority | varchar(8) NULL | 适用优先级 |
| conversation_first_response_minutes | integer NULL | 会话首响时限（分钟） |
| ticket_first_response_minutes | integer NULL | 工单首响时限 |
| ticket_resolution_minutes | integer NULL | 工单解决时限 |
| at_risk_ratio | numeric(9,6) | 临近 SLA 阈值比例（剩余时间/总时限 ≤ 该值置 `at_risk`，默认 0.2） |
| timezone | varchar(64) | 规则时区（工作时间计算） |
| business_hours | jsonb | 工作时间 `{days:[1..7], start:"09:00", end:"18:00"}` |
| enabled | boolean | 是否启用 |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 唯一部分索引：`(COALESCE(store_id, '00000000-0000-0000-0000-000000000000'::uuid), COALESCE(priority,'')) WHERE enabled`，保证每个站点/优先级仅一条启用规则；未指定 `sla_rule_id` 时按 站点级优先、其次全局、再按 `priority` 精确匹配 的顺序选择并在工单记录 `sla_rule_id`。

### 2.13 `service.ticket`（工单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `TK-501` |
| store_id | uuid NOT NULL | 站点 |
| conversation_id | uuid NULL FK | 来源会话 |
| customer_id | uuid NULL FK | 客户 |
| type | varchar(32) | `logistics_consult`（物流咨询）/ `refund_aftersale`（退款售后）/ `product_consult`（商品咨询）/ `other` |
| title | varchar(256) NULL | 标题/摘要 |
| description | text NULL | 描述 |
| priority | varchar(8) | `low` / `normal` / `high` / `urgent` |
| sla_rule_id | uuid NULL FK → sla_rule.id | 实际命中的 SLA 规则 |
| sla_target_minutes | integer NULL | 解决时限快照 |
| sla_due_at | timestamptz NULL | 解决截止 |
| first_response_due_at | timestamptz NULL | 首响截止 |
| first_response_at | timestamptz NULL | |
| sla_status | varchar(16) | `normal`（正常）/ `at_risk`（临近）/ `overdue`（超 SLA） |
| status | varchar(16) | `pending`（待处理）/ `processing`（处理中）/ `completed`（已完成）/ `closed`（已关闭） |
| assignee_id | uuid NULL | 负责人（platform.user） |
| created_by / updated_by | uuid | 审计 |
| closed_at / closed_by | timestamptz / uuid NULL | |
| resolution | text NULL | 处理结果 |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 索引：`(store_id, status, sla_due_at)`、`(assignee_id, status)`、`(customer_id)`、`(conversation_id)`、`(sla_rule_id)`。
- 状态迁移：`pending → processing`（首次分配或人工回复）；`pending/processing → completed`（`close` 且带 `resolution`）或 `closed`（无 `resolution` 的关闭/质检关闭）；禁止从 `completed/closed` 回退；SLA 超时由定时任务计算并写 `ticket.sla_overdue` 事件（前端 `超 SLA`）。

### 2.14 `service.ticket_activity`（工单活动/处理记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| ticket_id | uuid FK → ticket.id | 工单 |
| store_id | uuid NOT NULL | 站点（RLS） |
| action | varchar(24) | `created` / `assigned` / `reply` / `status_changed` / `commented` / `closed` / `sla_overdue` |
| content | text NULL | 内容/备注 |
| from_status / to_status | varchar(16) NULL | 状态变更 |
| actor_type | varchar(16) | `user` / `system` / `agent` |
| actor_id | uuid NULL | |
| created_at | timestamptz | |

### 2.15 `service.refund_suggestion`（退款建议）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 站点（RLS） |
| conversation_id | uuid NULL FK → conversation.id | 来源会话 |
| ticket_id | uuid NULL FK → ticket.id | 来源工单（可选） |
| order_id | uuid | 逻辑引用 `trade.sales_order.id`（只读上下文） |
| type | varchar(24) NOT NULL | 退款/售后类型，与 `trade.aftersale.type` 对齐：`not_received` / `quality_issue` / `refund_only` / `return_refund` |
| amount | numeric(18,2) | 建议金额 |
| currency | char(3) NOT NULL | 币种（默认取订单币种） |
| reason | text | 原因 |
| evidence | jsonb | 证据引用 `[{type, ref, note}]` |
| source | varchar(16) | `agent` / `service_agent` |
| agent_run_id | uuid NULL | |
| status | varchar(16) | `suggested`（已生成待提交）/ `submitted`（已提交交易域售后）/ `accepted`（审批通过）/ `rejected`（审批拒绝/人工拒绝）/ `expired` |
| trade_aftersale_id | uuid NULL | 交易域返回的售后单 ID |
| refund_id | uuid NULL | 交易域返回的退款单 ID（`trade.refund.requested` 回填，用于匹配 `trade.refund.approved`） |
| approval_id | uuid NULL | 逻辑引用 `platform.approval_request.id`（审批回写关联键） |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 状态迁移：创建 → `suggested`；调用交易域 `POST /aftersales` 成功并回填 `trade_aftersale_id` → `submitted`；消费 `trade.refund.requested`（按 `aftersale_id` 匹配 `trade_aftersale_id`）回填 `refund_id` 与 `approval_id`；消费 `trade.refund.approved`（按 `refund_id` 匹配）或 `platform.approval.decided`（按 `approval_id` 幂等）→ `accepted`/`rejected`；超时 → `expired`。审批事件到达时若尚未回填映射，不丢弃：在 `service.event_inbox` 标记 `pending_link` 持久化，待 `trade.refund.requested` 回填 `approval_id` 后按 Inbox 幂等补偿处理（或回查交易域售后/退款只读接口解析）。
- 客服只提交建议；由交易域创建售后单并走人工审批；本域不直接执行退款（AC-F12-01）。

### 2.16 `service.timeline_events`（客户时间线）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| customer_id | uuid NULL FK → customer.id | 客户（匿名访客可空） |
| store_id | uuid NOT NULL | 站点（RLS；由 conversation/customer_identity 推导，不允许 NULL） |
| entity_type | varchar(24) | `conversation` / `ticket` / `order_snapshot` / `merge` / `blacklist` / `refund_suggestion` |
| entity_id | uuid | 对象 ID |
| event_type | varchar(64) | 如 `conversation.started`、`ticket.created`、`order.related`、`customer.merged` |
| summary | varchar(512) | 展示摘要 |
| payload | jsonb | 附加信息（脱敏） |
| actor_type | varchar(16) | `user` / `system` / `agent` |
| actor_id | uuid NULL | 操作者/运行 ID |
| created_at | timestamptz | |

- 索引：`(customer_id, created_at desc)`、`(store_id, created_at desc)`。订单关联事件来自交易域只读投影/事件，不存订单明细。

### 2.17 `service.outbox_events` / `service.event_inbox`

Outbox/Inbox 表结构按 `../../data-model-conventions.md` 通用约定建表；生产事件清单见 `./api-design.md`。消费事件（`trade.order.received`、`trade.order.status_changed`、`trade.order.shipped`、`trade.refund.executed`、`trade.refund.requested`、`trade.refund.approved`、`trade.aftersale.status_changed`、`platform.approval.decided`、`platform.approval.cancelled`、`platform.approval.expired`、`platform.email.sent`、`platform.email.failed`）按 `event_id` 写入 `service.event_inbox` 唯一去重后再处理。

---

---

## 3. 待确认项

1. ~~客户跨站点合并策略~~（已定稿：`customer` 为公司级共享主数据、`email_hash` 全局唯一；`customer_identity.store_id` 保留各站点身份，站点客服仅按授权站点访问对应身份/会话，跨站合并需 `service:merge` 且写审计）。
2. 会话排队与自动分配规则（在线客服、技能组、SLA 优先级）由规则引擎还是简单轮询，待 OQ-02/OQ 客服在线时段确认。
3. 离线留言转邮件使用的站点邮箱与发件身份配置在平台域发信通道，具体模板与解冻策略待确认。
4. 工单 `completed` 与 `closed` 是否区分（前端只展示「已完成」）可按实现简化；本文保留两态以支持质检/回访。
5. 访客身份识别依赖站点挂件（App Embed vs ScriptTag）OQ-01 尚未定；`visitor_id`/session token 生成在 `chat-gateway`。
6. 客户数据导出格式与审批要求（是否需审批）待合规确认。
