# Shopify 独立站 ERP · API 与跨域集成通用约定

> 位置：`spec/api-conventions.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：数据库与表结构约定见 `spec/data-model-conventions.md`；各域 API 见 `spec/domains/<domain>/api-design.md`；Agent API 见 `spec/agent-api-design.md`；工作台、登录认证与跨域事件见本文。
> 说明：本文定义全系统通用的 API 协议/响应信封、错误码、分页、幂等、站点隔离与权限、异步/流式约定、登录认证 BFF 端点、事件信封与跨域集成、工作台 BFF API、页面↔域↔API 映射。数据表约定见 `spec/data-model-conventions.md`。

---

## 1. 范围与原则

- 7 个业务域各占一个 PostgreSQL schema：`product`、`marketing`、`trade`、`service`、`finance`、`intelligence`、`platform`；另设**全域共享底座** `shared` schema（非业务域，见 `spec/domains/shared/data-model-design.md`）；Agent 运行时独立使用 `agent` schema（不计入 7 域）。
- 域名即 API 前缀：`/api/v1/{domain}/...`；共享底座使用 `/api/v1/shared/...`（见 `spec/domains/shared/api-design.md`）；工作台聚合使用 `/api/v1/workbench/...`；Agent 使用 `/api/v1/agent/...`；登录认证使用 `/api/v1/auth/...`。
- 一域一 schema；跨 schema 禁止直接 JOIN/写入，跨域只通过领域 API、领域事件或只读模型。
- 所有写操作必须携带用户身份 + 站点范围校验；后端强制校验，不信任前端传参；越权返回 `403` 并写审计。
- 金额/费率禁止浮点误差：数据库用 `numeric`，API JSON 用十进制字符串。
- 所有时间存 UTC `timestamptz`；仅展示用本地时区由前端或 `timezone` 字段转换。
- 详细系统边界、风险分级（R0–R3）、审批与 Agent 约束以 `spec/agent-design.md`、`spec/technical-decision.md` 为准。

---

---

## 2. API 通用约定

### 2.1 基础

| 项 | 约定 |
|---|---|
| 协议/格式 | HTTPS；请求/响应 `application/json; charset=utf-8`；文件上传用 `multipart/form-data` 或预签名 URL |
| API 版本 | 路径版本 `/api/v1`；破坏性变更升 `/api/v2`，响应头 `X-API-Version: 1` |
| 认证 | Keycloak OIDC；`Authorization: Bearer <access_token>`；登录/刷新/回调等由 `/api/v1/auth/*`（BFF）承接；会话与权限说明见 §2.8 |
| 站点上下文 | Token 含 `site_ids`/角色；写操作传 `store_id`（或 `site_id`，同一字段统一为 `store_id`）必须属于授权范围；列表可按 `store_id` 过滤，缺省返回全部授权站点数据（单站点角色仅返回其站点） |
| 请求追踪 | 请求头 `X-Request-Id`（可选，未传由服务端生成）；响应头与响应体均返回 `request_id`、`trace_id` |
| 幂等 | 所有创建/状态变更/外部调用写接口支持 `Idempotency-Key: <ulid>`；重复请求返回首次结果（`Idempotent-Replayed: true`），冲突则 `409 IDEMPOTENCY_CONFLICT` |
| 并发控制 | 可变聚合带 `version`（乐观锁，每次更新 +1）；`PATCH`/动作接口传 `If-Match: "3"` 或 body `version`；不一致 `409 VERSION_CONFLICT`。业务版本（如尽调版本、内容版本、Skill semver）使用独立字段 `revision` 或 `semver`，不复用 `version` |
| 异步任务 | 长任务返回 `202 Accepted`：`data: { task_id, status: "queued", poll_url, stream_url? }`；通过 `GET /api/v1/{domain}/tasks/{task_id}` 或域暴露任务查询；Agent 任务见 `agent-api-design.md` |
| 分页 | Query：`page`（默认 1）、`page_size`（默认 20，最大 100）、`sort`（如 `-created_at,code`）；响应见 §2.2；聊天/审计大列表可用 `before`/`limit` 游标 |
| 过滤 | 统一使用字段名下划线（`status`、`store_id`、`date_from`、`date_to`、`q`）；枚举支持逗号分隔多值，如 `status=draft,pending_approval` |
| 空值与布尔 | `null` 表示未设置；不返回 `undefined`；布尔用 `true/false` |
| 敏感字段 | 密钥/令牌/密码永不在 API 返回；邮箱/手机等 PII 按角色脱敏（如 `w***@example.com`），导出走授权并审计 |
| 时间格式 | `2026-11-18T10:20:00Z`（ISO 8601 UTC，秒级；毫秒用 `.123Z`）；日期 `2026-11-18`；期间 `2026-11` |
| 金额格式 | 字段名 `*_amount` 一律字符串小数，如 `"19.99"`；同时返回 `currency: "USD"`；计算汇总用后端 `numeric` |
| 比率格式 | `*_rate`、`*_pct` 统一用字符串小数：`"0.08"`=8%，`"0.86"`=86%，避免歧义；展示格式由前端格式化 |
| ID | 主键 `id` 为 UUID（建议 UUIDv7）；业务编号如 `C-1001`、`DD-2001`、`SPU-1001`、`SO-8821`、`AP-01` 单独为 `code`/`*_no`，唯一且不可变 |
| 枚举 | API 字段使用稳定英文 `snake_case` 枚举；响应附 `*_label` 仅用于兼容原型字段时可选；前端负责中文化映射 |

### 2.2 响应信封

**成功（单对象）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {},
  "request_id": "req_01J8Z9...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

**成功（分页列表）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [],
    "page": 1,
    "page_size": 20,
    "total": 120,
    "has_next": true
  },
  "request_id": "req_01J8Z9...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

**业务/参数错误**

```json
{
  "code": "VALIDATION_ERROR",
  "message": "请求参数校验失败",
  "details": [
    { "field": "product_cost", "reason": "required", "message": "产品成本必填" }
  ],
  "request_id": "req_01J8Z9...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

- HTTP 状态码与 `code` 同时表达语义：`400 VALIDATION_ERROR`、`401 UNAUTHENTICATED`、`403 FORBIDDEN`/`SITE_SCOPE_DENIED`、`404 *_NOT_FOUND`、`409 VERSION_CONFLICT`/`IDEMPOTENCY_CONFLICT`/`DUPLICATE_RESOURCE`、`422 BUSINESS_RULE_VIOLATION`（如 `PRODUCT_DD_NOT_COMPLETED`、`INSUFFICIENT_STOCK`、`APPROVAL_REQUIRED`）、`429 RATE_LIMITED`、`500 INTERNAL_ERROR`、`503 DEPENDENCY_UNAVAILABLE`。
- 校验错误 `details` 固定为 `[{field, reason, message}]`；业务规则错误可用 `details: { current_status, allowed_statuses }`。
- 领域错误码以域前缀命名：`PRODUCT_*`、`MARKETING_*`、`TRADE_*`、`SERVICE_*`、`FINANCE_*`、`INTELLIGENCE_*`、`PLATFORM_*`、`AGENT_*`；共享底座使用 `SHARED_*` 前缀（见 `spec/domains/shared/api-design.md` §9）；登录认证 BFF 使用 `AUTH_*` 前缀（如 `AUTH_INVALID_CREDENTIALS`、`AUTH_MFA_REQUIRED`），`SESSION_EXPIRED` 为会话过期保留码。通用码：`VALIDATION_ERROR`、`UNAUTHENTICATED`、`FORBIDDEN`、`SITE_SCOPE_DENIED`、`NOT_FOUND`、`VERSION_CONFLICT`、`RATE_LIMITED`、`INTERNAL_ERROR`。

### 2.3 写接口动作命名

- 资源 CRUD 用标准 REST：`GET/POST/PATCH/DELETE /resources`、`GET/PATCH /resources/{id}`。
- 状态迁移/非 CRUD 命令用子动作：`POST /resources/{id}/actions/{action}`；批量用 `POST /resources/actions/{action}`（body 带 `ids`/筛选快照，响应 `results: [{id, ok, code, message, data?}]`）。
- 列表导出：`POST /api/v1/platform/exports`（body：`report_type`、`format`、`filters`）；返回 `202 { task_id }`，完成后给 `file_id` 下载；小数据导出也可 `GET /resources/export?...` 返回下载任务。
- 文件上传：目标态先 `POST /api/v1/shared/files/presign` 取预签名 URL 直传对象存储，再 `POST /api/v1/shared/files/complete`；小文件可用 `POST /api/v1/shared/files`（multipart），详见 `spec/domains/shared/api-design.md` §4.3。业务域只存 `file_id`/`object_ref`，不持有本地路径；过渡期 `/api/v1/platform/files/*` 保留别名转发。
- 所有动作写接口记录审计：谁、何时、对什么、做了什么、结果、来源 IP/request_id/agent_run_id（如有）。

### 2.4 幂等与外部调用

- `Idempotency-Key` 由调用方生成（前端可用 UUID/ULID），同一用户同一操作重试必须复用；服务端 `platform.idempotency_key` 表按 `(operation, key)` 唯一保存请求哈希与响应摘要（TTL 建议 24h–7d，按动作定）。
- 外部写（Meta/TikTok/Google 广告暂停态发布、Shopify Listing 发布、邮件发送、退款、采购下单）必须二层幂等：`Idempotency-Key` + 业务自然键/外部平台 ID 唯一约束；重试不得重复创建外部对象。
- 外部调用失败按指数退避重试（默认 3 次，上限由域定）；超限进入死信/待人工重试，并记录 `error_code`、`error_message`、请求摘要（不存明文密钥）。
- R3 动作（开启广告/改预算、采购下单、退款/赔偿、取消订单、改库存/价格、批量发信等）永不自动执行；只能由人工在页面/平台后台操作，或人工审批通过后由业务域按审批结果执行。

### 2.5 站点隔离、权限与 RLS

- PostgreSQL 行级安全（RLS）兜底：每个请求事务内用 `SET LOCAL app.user_id = ...`、`SET LOCAL app.role = ...`、`SET LOCAL app.site_scope = '{...}'`（或 `set_config(..., true)`）设置，事务结束自动失效；连接池归还/异常路径执行 `RESET`；上下文缺失时 RLS 默认拒绝；对带 `store_id` 的表强制策略并包含连接复用并发测试。
- 公司级共享主数据（如候选、SPU、素材）`store_id` 可为 `NULL`，视为公司级资源，仅对有对应域读权限的角色可见；站点化数据（`content_draft`、`listing`、广告、订单、工单、财务、报表等）`store_id` 非空并按用户站点范围过滤。
- 写接口的 `store_id` 必须通过 `site_scope` 校验；越权统一 `403 SITE_SCOPE_DENIED`，审计级别 warning。
- 跨域读：通过对方域只读 API/事件/只读模型；不得跨 schema 直连。平台域只提供连接、凭证、审批、调度、文件、迁移、通知、Skill/Tool 治理等能力，不拥有业务现状；迁移数据先落平台暂存表，再由业务域导入落库，平台不得直接写业务 schema。
- 关键权限点（示例）：`product:read/write/publish`、`marketing:read/write/publish`、`trade:read/write/approve`、`service:read/write`、`finance:read/write`、`intelligence:read`、`platform:admin`、`approval:decide`、`skill:publish`、`export:data`。后端接口按权限点 + 站点范围双重校验；导出统一要求 `export:data`（敏感报表另需源域读权限或审批）。

### 2.6 异步任务、流式与实时

- 域内长任务（抓取、AI 解析、素材生成、利润批算、对账、迁移、导出）：返回 `202 { task_id, status, poll_url }`；状态枚举统一 `queued/running/succeeded/partially_succeeded/failed/cancelled`；进度 `0–100`。
- 错误返回 `error_code`、`error_message`（可展示）、`retryable: true|false`。
- Agent 流式输出用 SSE（`GET /api/v1/agent/runs/{run_id}/events`），事件类型见 `spec/agent-api-design.md`。
- 客服聊天用 WebSocket（`/ws/chat/agent`、`/ws/chat/visitor`），消息带 `client_message_id` 幂等；重连按 `conversation_id + last_message_id` 补齐，保证不丢不重。

### 2.7 通用响应字段（对象审计）

所有可变业务表建议带：`created_at timestamptz not null default now()`、`created_by uuid`、`updated_at timestamptz not null default now()`、`updated_by uuid`、`version integer not null default 1`（乐观锁）。对外响应包含这些字段；`created_by_name` 等展示字段可按需联表补充，不落业务表。业务版本编号统一用 `revision`（整数递增）或 `semver`（如 Skill 版本），与乐观锁 `version` 区分。

### 2.8 登录与会话（平台域 `platform.auth` 承接）

- 登录/SSO/忘记密码/重置/二次验证/首次改密均由平台域与 Keycloak（OIDC + PKCE）集成；业务域不接触密码。生产固定 BFF + Auth Code + PKCE，refresh token 仅存 HttpOnly Secure SameSite Cookie 并轮换，不放入 JSON 响应。
- BFF 端点：
  - `POST /api/v1/auth/login`（账号/密码；返回短期 access token 或 HttpOnly session cookie + 用户信息）；
  - `GET /api/v1/auth/sso/authorize` → 重定向 Keycloak；`GET /api/v1/auth/sso/callback?code&state`；
  - `POST /api/v1/auth/logout`；`POST /api/v1/auth/refresh`；
  - `GET /api/v1/auth/me`（用户、角色、站点范围、权限点、`must_change_password`、`mfa_required`）；
  - `POST /api/v1/auth/forgot-password`（统一 202，不暴露邮箱是否存在）；
  - `POST /api/v1/auth/reset-password`、`POST /api/v1/auth/mfa/verify`、`POST /api/v1/auth/first-login/password`。
- 登录前不加载业务数据、不启用 Agent；登录成功/失败/登出/改密/SSO 回调均写 `platform.login_audit`。
- 业务 API 由统一鉴权依赖校验 token/会话、角色、站点范围与权限点；Agent 调用复用当前用户身份，不另起匿名身份。

---

---

## 3. 事件与跨域集成

### 3.1 事件信封（Outbox → RabbitMQ）

路由键：`<domain>.<aggregate>.<event>`，如 `trade.order.received`、`product.listing.published`。

```json
{
  "event_id": "evt_01J8Z9ABCDEF...",
  "event_type": "trade.order.received",
  "occurred_at": "2026-11-18T10:20:00Z",
  "producer": "trade",
  "aggregate_type": "sales_order",
  "aggregate_id": "uuid",
  "store_id": "uuid-or-null",
  "version": 1,
  "idempotency_key": "trade.received:shopify:SO-8821:v1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "payload": {}
}
```

- 消费者以 `event_id` 或 `idempotency_key` 幂等；处理失败进 DLQ 并可重放。
- 事件 payload 只带 ID 与必要摘要，不携带密钥/PII 全量；需要明细由消费者回查域 API。
- 领域事件不代替同步查询；前端所需页面数据走 REST/SSE，异步副作用走事件。
- 事件底座（目标态）：Outbox/Inbox 统一存储于 `shared.outbox_event` / `shared.inbox_event`，事件契约注册于 `shared.event_contract`（见 `spec/domains/shared/data-model-design.md` §3.6）；信封可选带 `schema_version`（默认 1）以对应契约版本；具体 Relay/消费/重试契约见 `spec/domains/shared/api-design.md` §6。

### 3.2 跨域事件清单（首版，随实现补充 schema）

| 域 | 事件（示例） | 主要消费者 |
|---|---|---|
| product | `product.crawl.preview_ready`、`product.candidate.imported`、`product.candidate.duplicate_skipped`、`product.due_diligence.completed`、`product.product.created`、`product.content.generated`、`product.content.published`、`product.media.task_finished`、`product.assets.selected`、`product.listing.published`、`product.listing.failed` | 工作台、Agent、数据域、营销/交易/财务（商品/成本/Listing） |
| marketing | `marketing.ad.draft_created`、`marketing.ad.draft_updated`、`marketing.ad.copy_generated`、`marketing.ad.compliance_checked`、`marketing.ad.submitted_approval`、`marketing.ad.published_paused`、`marketing.ad.publish_failed`、`marketing.ad.metrics_synced`、`marketing.ad.insight_created`、`marketing.ad.reference_created`、`marketing.email.submitted_approval`、`marketing.email.sent`、`marketing.email.complaint_recorded`、`marketing.email.suppression_updated` | 工作台、数据域、财务（广告费/分摊）、Agent |
| trade | `trade.order.received`、`trade.order.status_changed`、`trade.order.marked_abnormal`、`trade.order.shipped`、`trade.order.delivered`、`trade.inventory.reserved`、`trade.inventory.low`、`trade.inventory.adjusted`、`trade.purchase.suggested`、`trade.purchase.submitted_approval`、`trade.purchase.approved`、`trade.purchase.received`、`trade.aftersale.created`、`trade.aftersale.status_changed`、`trade.refund.requested`、`trade.refund.approved`、`trade.refund.executed`、`trade.refund.failed` | 财务、客服（只读模型）、工作台、数据域、Agent |
| service | `service.conversation.started`、`service.conversation.assigned`、`service.conversation.closed`、`service.message.created`、`service.ai_draft.generated`、`service.ticket.created`、`service.ticket.sla_overdue`、`service.customer.merged`、`service.customer.blacklisted`、`service.refund.suggested` | 工作台、数据域、Agent、交易（退款建议） |
| finance | `finance.ownership.frozen`、`finance.recharge.approved`、`finance.recharge.allocated`、`finance.cost.imported`、`finance.cost.adjusted`、`finance.profit.calculated`、`finance.commission.calculated`、`finance.commission.submitted_approval`、`finance.commission.approved`、`finance.commission.settled`、`finance.reconciliation.diff_found`、`finance.reconciliation.item_resolved` | 工作台、数据域、平台审批、Agent |
| intelligence | `intelligence.metric.version_published`、`intelligence.semantic_query.executed`、`intelligence.insight.created`、`intelligence.report.saved`、`intelligence.dashboard.snapshot_refreshed` | 平台审计、工作台、Agent |
| platform | `platform.approval.requested`、`platform.approval.transferred`、`platform.approval.decided`、`platform.approval.cancelled`、`platform.approval.expired`、`platform.connection.status_changed`、`platform.user.login_audited`、`platform.user.invited`、`platform.webhook.received`、`platform.job.failed`、`platform.job.succeeded`、`platform.migration.batch_ready`、`platform.migration.batch_rollback_requested`、`platform.migration.progress`、`platform.migration.completed`、`platform.skill.submitted`、`platform.skill.published`、`platform.prompt.published`、`platform.email.sent`、`platform.email.failed`、`platform.email.event_recorded`、`platform.file.ready` | 各业务域、Agent 运行时、通知 |

> 说明：事件名与 `domain-module-design.md` 的建议保持一致，实现时在 `spec/domains/<domain>/api-design.md` 的场景章节补 payload schema 与幂等键。

### 3.3 审批闭环

1. 业务域创建/提交高风险请求 → 调平台域 `ApprovalService`（内部服务认证，REST 入口 `POST /api/v1/platform/approvals`）生成 `platform.approval_request`，状态 `pending`；风险等级由平台服务端按对象类型/工具策略计算复核，并按 `required_role_id`/`approval_scope`/站点范围分配 `current_approver_id`（无候选人返回 `422 PLATFORM_APPROVAL_NO_APPROVER`）。
2. 审批中心/Agent 抽屉内嵌审批卡通过 `POST /api/v1/platform/approvals/{id}/actions/{approve|reject|transfer}` 决策；`approve`/`reject` 写 `approval_step` 与 `audit_log`，仅最终通过（满足 `required_approvals`，双审批首人通过置 `partially_approved`）或拒绝时发 `platform.approval.decided`；`transfer` 只写步骤/改审批人并置回 `pending`，发 `platform.approval.transferred`，不触发业务执行。所有审批均禁止申请人/提交 Agent 自批（`PLATFORM_APPROVAL_SELF_FORBIDDEN`）。
3. 业务域收到 `platform.approval.decided` 后（按 `approval_id` 幂等，消费写 Inbox）将业务对象推进到 `approved`/可执行态（采购单 `approved`、退款单 `approved`、广告草稿 `approved`、充值 `approved`、提成 `approved` 后再由财务域 `settle` 结算等）；R3 外部动作（采购下单 `mark-ordered`、退款执行 `execute`、广告暂停态发布 `publish` 等）仍由具备权限的独立动作接口执行并校验审批通过，结果回写业务表与时间线。平台域自身消费 `skill_publish`/`prompt_publish`/`permission_change`/`data_export` 的决策（发布版本、生效权限/高权限邀请、敏感导出排队执行）；拒绝则业务对象保持原状态并记录原因。业务域取消/重算前应调用平台 `POST /api/v1/platform/approvals/{id}/actions/cancel` 作废旧审批，并在消费前校验业务对象未取消且 `approval_id` 为当前有效审批。
4. 审批超时按规则 `expired`；转交要求 `to_user_id` 满足角色/审批范围/站点权限；审批失败默认拒绝（fail closed）。

### 3.4 跨域只读访问

- 客服读订单/物流：调交易域只读 API 或使用交易域发布的只读投影（只读账号/视图），禁止直连 `trade` schema 写入。
- 营销读商品/素材：调商品域只读 API；写回只通过营销域自身表。
- 财务归集订单/广告/退款/成本：消费事件 + 调域只读 API/快照；不直接改业务源表。
- 数据域：dbt/物化视图基于 Read Replica 或域只读副本；源业务域不回写。
- Agent：必须经 Tool Gateway 调域工具或数据域语义层；不直连任何业务库。

---

---

## 4. 工作台（跨域聚合视图）

- 不建业务域、不建独立 schema、不落业务表（用户待办完成态仅存客户端/用户偏好，不作为业务状态）。
- 页面：`frontend/src/pages/workbench.tsx`；路由 `/workbench`；数据来源：各域待办 + 数据域经营看板 + 平台通知。
- API 前缀 `/api/v1/workbench`，只读聚合，内部并行调用各域只读接口/读模型；结果可短缓存（如 30–60s）。

### 4.1 工作台聚合接口

`GET /api/v1/workbench/overview?period=2026-11&store_id=...`

**响应示例（节选，字段与前端页面一致）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "period": "2026-11",
    "generated_at": "2026-11-18T11:00:00Z",
    "kpis": [
      { "key": "gmv", "label": "今日 GMV", "value": "128400.00", "delta": "0.082", "delta_type": "pct" },
      { "key": "orders", "label": "订单", "value": "1842", "delta": "0.051", "delta_type": "pct" },
      { "key": "ad_spend", "label": "广告花费", "value": "41200.00", "delta": "0.124", "delta_type": "pct" },
      { "key": "roas", "label": "ROAS", "value": "2.1", "delta": "-0.2", "delta_type": "abs" },
      { "key": "todo_count", "label": "待办", "value": "12", "delta": "3 个高优先", "delta_type": "text" }
    ],
    "todos": [
      {
        "id": "candidate_needs_review:3",
        "source_domain": "product",
        "severity": "warning",
        "title": "3 个商品解析置信度低",
        "summary": "待确认 · 商品 / 商品候选库",
        "count": 3,
        "link": "/product-candidates?status=needs_review&sort=-confidence",
        "can_complete_locally": false
      },
      {
        "id": "approval_pending:2",
        "source_domain": "marketing",
        "severity": "warning",
        "title": "2 个广告暂停态发布待审批",
        "summary": "待审批 · 营销 / 广告",
        "count": 2,
        "link": "/platform-approvals?type=ad_publish&status=pending",
        "can_complete_locally": false
      }
    ],
    "site_performance": [
      { "store_id": "uuid-s01", "store_code": "S01", "operator": "张三", "gmv": "12400.00", "roas": "2.3", "inventory_alerts": 2, "status": "normal" }
    ],
    "gmv_trend": [
      { "date": "2026-11-18", "gmv": "128000.00", "orders": 1842 }
    ],
    "agent_suggestion": {
      "title": "S03 库存预警 1 个 SKU，建议提交采购审批（需人工确认）。",
      "severity": "warning",
      "source_agent": "main",
      "evidence_ref": "intelligence.insight:uuid",
      "confidence": "0.81",
      "actions": [
        { "label": "去审批中心", "link": "/platform-approvals" },
        { "label": "复核候选", "link": "/product-candidates" }
      ],
      "suggestion_id": "uuid"
    }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

- 待办的 `link` 带域页面路由与查询条件，点击跳转对应页面并带上下文；主操作「抓取商品」「生成广告」仅为跳转链接，不在工作台直接写业务数据。
- 工作台接口做站点范围过滤与字段裁剪；无数据返回空数组/`null`，不返回错误页。

---

---

## 5. 前端页面 ↔ 域 ↔ API 映射（总览）

| 页面路由 | 页面 | 所属域 | API 前缀 |
|---|---|---|---|
| `/workbench` | 工作台 | 跨域 BFF | `/api/v1/workbench` |
| `/product-*` | 商品域全部页面（抓取/候选/尽调/商品库/详情页/素材/上架） | product | `/api/v1/product` |
| `/marketing-*` | 广告 / 复盘参考库 / 邮件营销 | marketing | `/api/v1/marketing` |
| `/trade-*` | 订单 / 采购 / 库存 / 履约 / 售后 | trade | `/api/v1/trade` |
| `/service-*` | 客服会话 / 工单 / 客户 360 | service | `/api/v1/service` |
| `/finance-*` | 站点归属 / 充值 / 成本 / 利润 / 提成 / 对账 | finance | `/api/v1/finance` |
| `/data-*`、`/data-semantic` | 经营看板 / 漏斗 / 语义问答 / 指标口径 | intelligence | `/api/v1/intelligence` |
| `/login`、`/forgot-password`、`/reset-password`、`/auth/callback`、`/mfa`、`/first-login` | 登录认证 | platform.auth | `/api/v1/auth` |
| `/platform-*` | 连接 / 用户与权限 / 审批中心 / 调度 / 迁移 / Skill | platform | `/api/v1/platform` |
| `/agent-copilot` | Agent 副驾驶 | agent | `/api/v1/agent` |
| 无独立页面（全局启动/上传/管理） | 共享底座：站点/字典/文件/审计/事件运维 | shared（非业务域） | `/api/v1/shared` |

> 说明：前端原型路由中 `product-*`、`marketing-*` 等由 `frontend/src/data.ts` 定义；站点标识在前端展示为 `S01/S02/S03`，API 中 `store_id` 使用 UUID，页面展示 `store_code` 字段映射。

---

---

## 6. 待确认项（与实现同步）

1. `store_id` UUID 与站点短码 `S01` 的映射由平台域站点注册表维护（如 `platform.store`）；前端展示用 `store_code`。
2. 费用/费率字段的展示精度与四舍五入口径由财务域 `caliber_version` 定义；API 不做隐式舍入。
3. 跨域只读投影与 dbt 模型命名在 `intelligence` 域文档细化。
4. 各域文档中的错误码/事件 payload 需在 `plan`/实现阶段补齐契约测试（Schemathesis/Pact）。
5. Agent 运行时表与 API 见 `spec/agent-api-design.md`，与 7 域共用本文 §2 的响应信封、认证、幂等与分页约定。
