# 平台域（Platform）API 设计

> 位置：`spec/domains/platform/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F15、6.15）、`../../domain-module-design.md`（4.7、4.7.1 登录认证）、`../../agent-design.md`（6 Tool Gateway、7 Skill/Prompt 治理、9 审批、12 数据归属）、`../../technical-decision.md`、`../../ui-draft/page-designs.md`（3.0、3.8）、`../../api-conventions.md`、`./data-model-design.md`
> 前端页面：`frontend/src/pages/auth.tsx`、`frontend/src/pages/platform.tsx`
> 说明：本文定义 `/api/v1/platform` API 接口、JSON 数据格式、错误码、事件与页面动作映射；表结构见 `./data-model-design.md`；通用 API 约定见 `../../api-conventions.md`。
>
> **收敛说明（2026-12-28）**：通用底座接口的目标态已收敛到 `../shared/api-design.md`（前缀 `/api/v1/shared`）：`/api/v1/platform/stores` → `/api/v1/shared/stores`、`/api/v1/platform/files/*` → `/api/v1/shared/files/*`、`/api/v1/platform/audit-logs` → `/api/v1/shared/audit-logs`；`platform.file.ready` 收敛为 `shared.file.ready`。过渡期旧路径保留别名/代理，随后下线；其余认证/连接/用户权限/审批/调度/迁移/Skill/导出/通知等平台能力接口仍以本文为准。

---

## 1. 域边界与页面映射

- schema：`platform`
- 子模块：登录认证（`auth`）、连接（`connections`）、用户与权限（`users`）、审批中心（`approvals`）、调度（`scheduler`）、迁移（`migration`）、Skill 管理（`skills`，架构扩展）；无独立 UI 的平台能力：凭证 SecretRef、文件、导出、通知、审计、幂等、Webhook 去重、Tool/Prompt Registry、Outbox。
- 不拥有：商品/广告/订单/库存/退款/利润/会话等业务数据（在各业务 schema）。
- 权限点：`platform:admin`、`platform:connection`、`platform:user_manage`、`approval:decide`、`approval:read`、`platform:scheduler`、`platform:migration`、`skill:write`、`skill:publish`、`platform:audit_read`、`platform:file`、`platform:export`（别名，统一导出权限为 `export:data`）。

| 页面路由 | 页面 | 对应 API 资源 |
|---|---|---|
| `/login`、`/forgot-password`、`/reset-password`、`/auth/callback`、`/mfa`、`/first-login`、`/403`、`/404` | 登录认证 | `/api/v1/auth/*` |
| `/platform-connections` | 连接 | `/api/v1/platform/connections` |
| `/platform-users` | 用户与权限 | `/api/v1/platform/users`、`/roles` |
| `/platform-approvals` | 审批中心 | `/api/v1/platform/approvals` |
| `/platform-scheduler` | 调度 | `/api/v1/platform/scheduler/jobs` |
| `/platform-migration` | 迁移 | `/api/v1/platform/migrations` |
| `/platform-skills` | Skill 管理 | `/api/v1/platform/skills`、`/tools`、`/prompts` |

---

---

## 2. 关键数据结构

### 2.1 权限点与角色（初始）

| 角色 | 数据范围 | 可访问域/权限（示例） |
|---|---|---|
| 运营 `operator` | 按站点 | 商品读写/尽调/上架、营销草稿/发布、数据只读、工作台 |
| 产品开发 `product_dev` | 按站点 | 商品选品/尽调/手动上传、数据只读 |
| 采购 `purchasing` | 全部/按授权 | 交易采购/库存、审批查看 |
| 仓储/履约 `warehouse` | 按站点/全部 | 交易订单/履约/库存 |
| 客服 `service` | 按站点 | 客服会话/工单/客户 360、交易订单只读、退款建议 |
| 财务 `finance` | 全部/按授权 | 财务读写/审批、数据只读 |
| 管理层 `management` | 按授权/全部 | 数据看板/利润只读、工作台 |
| 小组负责人 `team_lead` | 按站点/授权 | 作为 Skill 发布审批组角色（`required_role_id`，`required_permission='skill:publish'`；R3 绑定需与 `platform_admin` 双审批），并可配置 `approval_scope` |
| 平台管理员 `platform_admin` | 全部 | 平台全部、配置；默认无业务写权限（需另授） |

- 角色权限点以 `platform.role_permission` 为准，接口校验 `permission` + 站点范围；越权 `403 FORBIDDEN`/`SITE_SCOPE_DENIED` 并写审计。

### 2.2 审批决策后业务执行

1. 业务域创建审批单（`platform.approval_request`，状态 `pending`，带 `object_type/object_id/payload`）；风险等级由平台按对象类型/工具策略计算复核，并按 `required_role_id` + `approval_scope` + 站点范围分配 `current_approver_id`（无候选人则 `422 PLATFORM_APPROVAL_NO_APPROVER`）。内部调用使用服务签名/mTLS 凭证，不复用外部 `platform:admin`。
2. 审批人 `POST /approvals/{id}/actions/approve|reject|transfer|cancel`：`approve`/`reject` 写 `approval_step` + `audit_log`；仅当当前步骤及 `approved_count >= required_approvals` 时置 `approved` 并发 `platform.approval.decided`（双审批首人通过置 `partially_approved`，不发送 `decided`）；`reject` 立即置 `rejected` 并发 `decided`；`transfer` 只写步骤、更新 `current_approver_id` 并置回 `pending`，发 `platform.approval.transferred`，不触发业务执行；`cancel` 仅 `pending/partially_approved`，置 `cancelled` 并发 `platform.approval.cancelled`。所有审批均禁止申请人/提交 Agent 作为决策人（`PLATFORM_APPROVAL_SELF_FORBIDDEN`）。
3. 业务域消费 `platform.approval.decided`（按 `approval_id` 幂等，写 Inbox）仅回写业务对象审批状态/可执行态与时间线（如采购单 `approved`、退款单 `approved`、广告草稿 `approved`）；R3 外部动作（采购 `mark-ordered`、退款 `execute`、广告 `publish` 等）继续由具备权限的显式动作接口执行并校验 `approval_id`，不因审批事件自动触发。平台域自身消费 `type='skill_publish'`/`prompt_publish`/`permission_change`/`data_export` 的决策（发布 Skill/Prompt、生效权限变更/高权限邀请、敏感导出排队执行）；结果回写业务表与时间线。
4. Agent 触发审批时 `correlation` 携带 `agent_run_id/interrupt_id`，审批通过后 `POST /api/v1/agent/runs/{run_id}/actions/resume`（内部/回调）恢复图执行。

---

---

## 3. API 接口

### 3.1 登录认证（`/api/v1/auth`）

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| POST | `/login` | 账号密码登录（仅本地/测试环境；生产禁用并改为 `302` 跳转 Keycloak 授权端点） | 公开 | `{account, password, remember_me?}` | 生产：`302` 到 `/sso/authorize`（Auth Code + PKCE）；本地/测试（`AUTH_ALLOW_PASSWORD_GRANT=true` 才启用）：`200 {access_token, token_type:"Bearer", expires_in, user, roles, permissions[], site_scope:{type,store_ids[]}, must_change_password, mfa_required}`；需要 MFA 时统一 `401 AUTH_MFA_REQUIRED`，`details={challenge_id, expires_at}` 且**不发放 token**；refresh token 只通过 `HttpOnly; Secure; SameSite` Cookie 下发，不出现在 JSON；匿名登录失败（账号不存在/密码错误/禁用/锁定）统一 `401 AUTH_INVALID_CREDENTIALS` 与统一文案，真实原因只写审计 `reason_code`；MFA/首次改密由 Keycloak 或 BFF 挑战流承接 |
| POST | `/refresh` | 刷新会话/token（轮换 refresh，检测重用） | Cookie 中的 refresh token | — | 新 access token（轮换 refresh Cookie）或 `401 SESSION_EXPIRED` |
| POST | `/logout` | 登出（吊销会话，写审计） | 已登录 | — | 204 |
| GET | `/me` | 当前用户/权限/站点范围 | 已登录 | — | `{user, roles, permissions[], site_scope:{type:"site"|"all", store_ids[]}, must_change_password, mfa_required}` |
| GET | `/sso/authorize` | 发起 SSO/OIDC（PKCE） | 公开 | `redirect_uri?`（仅站内相对路径） | `302` 到 Keycloak 授权页（state/nonce/PKCE） |
| GET | `/sso/callback` | OIDC 回调换取会话 | 公开 | `code, state` | `302` 站内 `redirect` 或登录失败跳 `/login?error=...`；校验 state/nonce/PKCE |
| POST | `/forgot-password` | 发送重置邮件 | 公开 | `{email}` | 统一 `202 {message:"若邮箱存在，重置链接已发送"}`（不暴露是否存在）；限流+审计 |
| POST | `/reset-password` | 重置密码 | 公开（token） | `{token, new_password, confirm_password}` | `200` 成功；token 无效/过期 `422 AUTH_RESET_TOKEN_INVALID`（一次性消费、过期、吊销）；使旧会话失效 |
| POST | `/mfa/verify` | 二次验证 | 登录挑战态（`challenge_id` 一次性、过期、绑定会话） | `{challenge_id, code}` | 成功发放会话；失败计数/锁定；写审计 |
| POST | `/first-login/password` | 首次登录强制改密 | 登录后（must_change_password） | `{new_password, confirm_password}` | `200 {next:"/workbench"}`；完成前禁止业务 API（`403 AUTH_PASSWORD_CHANGE_REQUIRED`） |

**`POST /login` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "access_token": "eyJhbGciOi...",
    "token_type": "Bearer",
    "expires_in": 3600,
    "user": {
      "id": "uuid-user-zhangsan",
      "username": "zhangsan@company.com",
      "display_name": "张三",
      "email": "zhangsan@company.com",
      "status": "active"
    },
    "roles": ["operator"],
    "permissions": ["product:read", "marketing:write"],
    "site_scope": { "type": "site", "store_ids": ["uuid-s01", "uuid-s02"] },
    "must_change_password": false,
    "mfa_required": false
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**错误示例（账号/密码错误与禁用统一文案）**

```json
{
  "code": "AUTH_INVALID_CREDENTIALS",
  "message": "账号或密码错误，或账号已被禁用",
  "details": null,
  "request_id": "req_...",
  "trace_id": "..."
}
```

- 错误码：匿名登录统一 `AUTH_INVALID_CREDENTIALS`(401，账号不存在/密码错误/禁用/锁定同一文案与码)；`AUTH_ACCOUNT_DISABLED`(403) 与 `AUTH_ACCOUNT_LOCKED`(403) 仅用于已认证用户的受限操作；`AUTH_MFA_REQUIRED`(401，响应 details 带 `challenge_id`/`expires_at`，不发放 token)、`AUTH_MFA_INVALID`(401)、`AUTH_RESET_TOKEN_INVALID`(422)、`AUTH_STATE_INVALID`(400)、`AUTH_PASSWORD_CHANGE_REQUIRED`(403)、`AUTH_RATE_LIMITED`(429)、`SESSION_EXPIRED`(401)。认证复用 `AUTH_*` 前缀；领域 API 通用错误码仍按 `PLATFORM_*`/通用码约定。
- 未登录访问业务 API 返回 `401 UNAUTHENTICATED`；前端跳转 `/login?redirect=原路径`（仅站内相对路径）。

### 3.2 连接（`/api/v1/platform`）

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/connections` | 连接列表 | `platform:connection`（读无需写权限） | `platform,status,store_id,q,page` | 分页连接（平台/店铺/状态/最后同步/错误） |
| POST | `/connections` | 新增连接（先创建 `pending_auth` 连接，再生成授权状态；不接收授权码） | `platform:connection` | `{store_id, platform, name?, api_version?, config?}` | `201 connection`（`pending_auth`）+ `auth_url` + `oauth_state`；`oauth_state.connection_id` 指向新建连接并保存 PKCE verifier |
| GET | `/connections/oauth/callback` | 外部平台 OAuth/OIDC 回调（仅 `shopify`/`meta`/`tiktok`/`google`） | 公开（`state` 作为一次性能力凭证 + PKCE；不依赖浏览器会话） | `code, state`（Shopify 另含 `shop`/`hmac` 验签） | 按 `state` 找到 `oauth_state.connection_id` → 校验 state/expires/consumed/provider/store_id/redirect_uri/PKCE，并复核 `requested_by` 仍 active、具备 `platform:connection` 与目标站点范围且连接未停用/未改绑 → 服务端换 token 写 `secret_ref`、更新连接 `active` 与 `last_verified_at`；`302` 站内 `/platform-connections?status=...`；`state` 一次消费、不符 `400 PLATFORM_OAUTH_STATE_INVALID` |
| GET | `/connections/{id}` | 连接详情 | `platform:connection` | — | 连接 + 脱敏凭证引用摘要 + 限流 + 错误 + 最近日志 |
| POST | `/connections/{id}/actions/reauth` | 重新授权（仅返回授权地址；仅 OAuth 平台） | `platform:connection` | `{}` | `200 {auth_url, oauth_state}`；不接收/不返回 token；授权完成由 OAuth 回调处理 |
| POST | `/connections/{id}/actions/bind-credential` | 非 OAuth 平台绑定凭证（物流/邮件/支付等） | `platform:connection` | `{credential_ref_id?, credential_payload?}`（写入 `secret_ref`，响应不返回明文） | 连接 `active`、写 `last_verified_at` 与审计；校验 `secret_ref.store_id`/`platform` 与连接一致、`scope` 映射匹配（如 `shopify_api→shopify`），禁止复用他连接/停用凭证 |
| POST | `/connections/{id}/actions/sync` | 立即同步 | `platform:connection` | `{scope?: "orders"|"all"}` | `202 {task_id, sync_run_id, status:"queued", poll_url}`（`poll_url` 指向 `GET /connections/sync-runs/{sync_run_id}`） |
| GET | `/connections/sync-runs/{id}` | 同步任务进度 | `platform:connection` | — | `{task_id,status,scope,stats,error_code?,error_message?,progress}` |
| POST | `/connections/actions/batch-sync` | 批量同步 | `platform:connection` | `{ids:[...], scope?}` | `202 results:[{id, ok, code, message, task_id?, sync_run_id?}]` |
| POST | `/connections/{id}/actions/disable` | 停用连接 | `platform:connection` | `{reason?}` | 连接 `disabled` |
| POST | `/connections/{id}/actions/enable` | 启用连接 | `platform:connection` | — | 连接 `active`（需凭证有效） |
| GET | `/connections/{id}/logs` | 连接日志 | `platform:connection` | `page,page_size,level` | 分页日志（最近在前） |

**`POST /connections` 请求/响应示例**

```json
// Request
{ "store_id": "uuid-s01", "platform": "shopify", "name": "S01 Shopify", "api_version": "2026-10" }
// Response data
{
  "id": "uuid-conn-shopify-s01",
  "store_id": "uuid-s01",
  "store_code": "S01",
  "platform": "shopify",
  "name": "S01 Shopify",
  "status": "pending_auth",
  "api_version": "2026-10",
  "credential_ref_id": "uuid-secret-ref-1",
  "auth_url": "https://s01.myshopify.com/admin/oauth/authorize?...",
  "oauth_state": "st_01J8Z9...",
  "note": "授权回调（GET /connections/oauth/callback）后由服务端换取 token 仅写入 SecretRef；业务域只看到连接状态"
}
```

### 3.3 用户与权限

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/users` | 用户列表 | `platform:user_manage` | `role,status,store_id,q,page,page_size` | 分页用户（姓名/邮箱/角色/站点/状态/最近登录） |
| POST | `/users/invitations` | 邀请用户 | `platform:user_manage` | `{display_name?, email, role_code, site_scope:{type:"site"|"all",store_ids?}}` | `201 {invitation, note:"首次登录需强制改密", status}`；校验角色/站点/权限为操作者自身范围子集；高权限角色（如 `platform_admin`）邀请创建 `approval_request(type='permission_change', requires_dual_approval=true, required_approvals=2, required_roles=[{step_no:1,role_code:"team_lead"},{step_no:2,role_code:"platform_admin"}], object_type='platform.user_invitation', object_id=invitation.id)`，邀请初始 `status='pending_approval'`，审批通过后由平台内部消费 `platform.approval.decided` 才创建 Keycloak 用户/发送邀请并置 `pending`，拒绝置 `revoked` |
| GET | `/users/{id}` | 用户权限详情 | `platform:user_manage` | — | 用户 + roles + site_scope + permissions + `approval_scope` + last_login |
| PATCH | `/users/{id}` | 编辑用户权限（角色/站点/审批权限）；敏感变更需双审批 | `platform:user_manage` | `{role_codes?, site_scope?, approval_scope?, version}`（`approval_scope` 校验作用于 `platform.app_user.approval_scope`） | 涉及角色/站点/审批范围的变更创建 `platform.approval_request(type='permission_change', requires_dual_approval=true, required_approvals=2, required_roles=[{step_no:1,role_code:"team_lead"},{step_no:2,role_code:"platform_admin"}], object_type='platform.app_user', object_id=user.id)`（ApprovalService 服务端补齐/校验），审批通过后由平台内部消费 `platform.approval.decided` 原子写入 `app_user`/`user_role`/`user_site_scope` 并写审计；校验授予的权限/站点/审批范围为操作者自身范围的子集；禁止自改角色/站点/审批范围、禁止自停用、禁止停用或降级最后一个 active `platform_admin`；非敏感变更（如显示名）可直接生效 |
| POST | `/users/{id}/actions/disable` | 停用用户（禁止停用自己/最后一个 active `platform_admin`） | `platform:user_manage` | `{reason?, version}` | 用户 `disabled`；立即失效会话；自停用/最后管理员返回 `422 PLATFORM_USER_LAST_ADMIN` / `403` 并审计 |
| POST | `/users/{id}/actions/enable` | 启用用户 | `platform:user_manage` | `{version}` | 用户 `active` |
| POST | `/users/actions/batch-disable` | 批量停用（逐项预校验禁止自己/最后管理员，事务内锁定计数，失败项不提交） | `platform:user_manage` | `{items:[{id,version?}], reason?}` | `results:[{id,ok,code,message,data?}]` |
| GET | `/roles` | 角色列表 | `platform:user_manage` | — | 角色 + 权限点 |
| GET | `/permissions` | 权限点清单 | `platform:user_manage` | — | 权限点列表 |

**`POST /users/invitations` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "invitation": {
      "id": "uuid-inv-1",
      "email": "newmember@company.com",
      "display_name": "新成员",
      "role_code": "operator",
      "site_scope": { "type": "site", "store_ids": ["uuid-s01"] },
      "status": "pending",
      "expires_at": "2026-11-25T09:00:00Z",
      "invited_by": "uuid-admin",
      "created_at": "2026-11-18T09:00:00Z"
    },
    "note": "邀请发送后首次登录必须修改临时密码；登录与操作写审计"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.4 审批中心

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/approvals` | 审批列表 | `approval:read` | `type,status,risk_level,date_from,date_to,store_id,q,page` | 分页审批（编号/类型/标题/风险/申请人/状态/日期） |
| GET | `/approvals/{id}` | 审批详情/时间线 | `approval:read` | — | 审批单 + payload 摘要 + impact/reason + timeline（steps） |
| POST | `/approvals/{id}/actions/approve` | 通过（双审批按 `required_roles` 步骤串行逐人通过） | 同时满足 `approval:decide` + `approval_request.required_permission` + 当前步骤 `required_roles`/`required_role_id` + `approval_scope` + 站点范围 + 风险校验；所有审批均禁止申请人/提交 Agent 自批 | `{note?, version, confirm_high_risk?:true}`（R3 必须 `confirm_high_risk:true`） | 单人/最后一步通过 → `approved` + step + 发 `platform.approval.decided`；双审批首步通过 → `partially_approved` + step（不发 decided）并分配下一步审批人；`required_roles` 步骤角色须匹配（如小组负责人→平台管理员） |
| POST | `/approvals/{id}/actions/reject` | 拒绝 | 同上（含 `required_permission`/角色/审批范围/站点校验；禁止自批） | `{note, version}` | 审批 `rejected` + step + 发 `platform.approval.decided` |
| POST | `/approvals/{id}/actions/transfer` | 转交 | 同上（当前审批人校验 + 禁止自批/转交给自己） | `{to_user_id, note?, version}` | 写 step、更新 `current_approver_id`，状态保持/回到 `pending`，发 `platform.approval.transferred`（不触发业务执行）；新审批人需具备当前步骤 `required_roles`/`required_role_id` + `required_permission` + `approval_scope` + 站点权限 |
| POST | `/approvals/{id}/actions/cancel` | 取消/作废审批单（申请人/提交服务或具备权限者；内部服务可调用） | 申请人/提交服务认证或 `platform:admin` | `{reason, version}`（仅 `pending`/`partially_approved`） | 审批 `cancelled` + step + 审计并发送 `platform.approval.cancelled`；业务对象同步解除审批绑定 |
| POST | `/approvals/actions/batch-approve` | 批量通过（低风险） | 同 approve（`approval:decide` + `required_permission`/角色/范围/站点；禁止自批） | `{items:[{id,version?}], note?}` | `results:[{id,ok,code,message,data?}]`；R3/双审批步骤项逐项跳过或逐人处理，不静默通过 |
| POST | `/approvals/actions/batch-reject` | 批量拒绝 | 同 reject（禁止自批） | `{items:[{id,version?}], note}` | `results:[{id,ok,code,message,data?}]` |
| POST | `/approvals` | 创建审批单（供业务域/Agent 内部服务调用；使用 mTLS/服务签名，不复用外部 `platform:admin`） | 内部服务认证 | `{type, object_type, object_id, title, risk_level?, impact, reason, payload, required_role_id?, required_roles?, required_permission?, required_approvals?, store_id?, applicant_type?, correlation?, idempotency_key}` | `201 approval`；平台服务端按对象类型/工具策略计算/复核 `risk_level`、按 `required_roles`/`required_role_id`+`approval_scope`+站点分配当前审批人（无候选人 `422 PLATFORM_APPROVAL_NO_APPROVER`）；幂等返回既有 |
| GET | `/approvals/{id}/steps` | 审批轨迹 | `approval:read` | — | 步骤列表 |

**`GET /approvals` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [
      {
        "id": "uuid-ap-01",
        "code": "AP-01",
        "type": "purchase",
        "title": "采购单 PO-102",
        "object_type": "trade.purchase_order",
        "object_id": "uuid-po-102",
        "risk_level": "R3",
        "status": "pending",
        "applicant_id": "uuid-lisi",
        "applicant_name": "李四",
        "store_id": null,
        "impact": "金额 $12,000 / 供应商 A",
        "reason": "安全库存低于补货点",
        "date": "2026-11-18",
        "created_at": "2026-11-18T09:00:00Z"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 5,
    "has_next": false
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /approvals/{id}/actions/approve` 请求/响应示例**

```json
// Request
{ "note": "同意采购，金额与库存依据核对无误", "version": 1, "confirm_high_risk": true }
// Response data
{
  "approval": {
    "id": "uuid-ap-01",
    "code": "AP-01",
    "status": "approved",
    "decided_at": "2026-11-18T11:00:00Z",
    "decided_by": "uuid-approver",
    "decision_note": "同意采购，金额与库存依据核对无误"
  },
  "steps": [
    { "step_no": 1, "action": "submitted", "actor_name": "李四", "created_at": "2026-11-18T09:00:00Z" },
    { "step_no": 2, "action": "approved", "actor_name": "审批人", "note": "同意采购，金额与库存依据核对无误", "created_at": "2026-11-18T11:00:00Z" }
  ],
  "next_action": "业务域 trade 将按审批结果执行；审批结果已归档审计"
}
```

- 错误：`PLATFORM_APPROVAL_NOT_FOUND`(404)、`PLATFORM_APPROVAL_INVALID_STATE`(422，已决策不可重复)、`PLATFORM_APPROVAL_FORBIDDEN`(403，无审批权限/非当前审批人/站点不符/缺角色、审批所需权限 `required_permission` 或 `approval_scope`)、`PLATFORM_APPROVAL_SELF_FORBIDDEN`(403，所有审批中申请人或提交 Agent 均不能审批自己的单)、`PLATFORM_APPROVAL_DUAL_REQUIRED`(422，需双审批)、`PLATFORM_APPROVAL_NO_APPROVER`(422，无可用审批人)。

### 3.5 调度

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/scheduler/jobs` | 任务/队列列表 | `platform:scheduler` | `queue,status,q,page,page_size` | 分页任务（任务/队列/计划/上次运行/失败数/状态/并发/耗时） |
| GET | `/scheduler/jobs/{id}` | 任务详情 | `platform:scheduler` | — | 任务定义 + 最近运行摘要 + 下次计划 |
| POST | `/scheduler/jobs/{id}/actions/run` | 立即运行（参数快照落 `job_run.payload`） | `platform:scheduler` | `{payload?, idempotency_key?}` | `202 {task_id, run_id, status:"queued", poll_url}`（`task_id` 与 `run_id` 同值） |
| POST | `/scheduler/jobs/{id}/actions/pause` | 暂停 | `platform:scheduler` | `{version}` | 任务 `paused` |
| POST | `/scheduler/jobs/{id}/actions/resume` | 恢复 | `platform:scheduler` | `{version}` | 任务 `active` |
| POST | `/scheduler/jobs/{id}/actions/retry` | 重试失败运行（复用原 run payload） | `platform:scheduler` | `{run_id?}`（空=最近失败） | `202 {task_id, run_id, status:"queued", poll_url}` |
| GET | `/scheduler/jobs/{id}/runs` | 运行历史 | `platform:scheduler` | `status,page,page_size` | 分页 job_run |
| GET | `/scheduler/runs/{run_id}` | 运行详情 | `platform:scheduler` | — | run + summary + error |
| GET | `/scheduler/runs/{run_id}/logs` | 运行日志 | `platform:scheduler` | `page,page_size` | 日志列表 |

**`POST /scheduler/jobs/{id}/actions/run` 响应示例（202）**

```json
{
  "code": "OK",
  "message": "accepted",
  "data": {
    "task_id": "uuid-job-run-1",
    "run_id": "uuid-job-run-1",
    "job_key": "product.crawl.schedule",
    "queue": "product.crawl",
    "status": "queued",
    "poll_url": "/api/v1/platform/scheduler/runs/uuid-job-run-1"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.6 迁移

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/migrations` | 迁移任务列表（按授权站点过滤；跨站任务仅 `site_scope=all` 可见） | `platform:migration` | `status,store_id,page,page_size` | 分页迁移任务（名称/来源/目标/进度/状态/站点） |
| POST | `/migrations` | 新建迁移任务 | `platform:migration` | `{name, store_id?, site_ids?, source_system, source_connection_id?, source_file_id?, target_system, entities[], dry_run?}`（站点数据必填 `store_id`/`site_ids`；API 拉取需 `source_connection_id`，文件导入需 `source_file_id`） | `201 migration_job`（`draft`，`current_step=0`）；校验操作者站点范围覆盖目标站点、来源连接/凭证或文件可用；跨站任务仅全局角色 |
| GET | `/migrations/{id}` | 任务详情/当前步骤 | `platform:migration` | — | 任务 + stats + progress + steps 摘要 |
| GET | `/migrations/{id}/steps` | 向导各步数据 | `platform:migration` | — | `{step0:{fields}, step1:{mappings[]}, step2:{preview[]}, step3:{progress,batches[]}, step4:{reconcile[]}}`（也可拆子接口，见下） |
| GET | `/migrations/{id}/mappings` | 字段映射列表 | `platform:migration` | `source_entity?,page` | 字段映射列表 |
| PUT | `/migrations/{id}/mappings` | 保存字段映射（写入暂存表目标映射，不直接写业务 schema） | `platform:migration` | `{mappings:[{source_entity,source_field,target_domain,target_object,target_field,transform_rule,status}], mapping_version?}` | 更新后的映射列表；任务 `draft→mapping` |
| POST | `/migrations/{id}/actions/preview` | 生成数据范围预览 | `platform:migration` | `{entities?}` | `201 {previews:[{entity,record_count,conflict_count,sample}]}`；任务 `mapping→preview` |
| POST | `/migrations/{id}/actions/start` | 开始执行（异步，写暂存区，由业务域导入，幂等/可续跑） | `platform:migration` | `{dry_run?, idempotency_key}` | `202 {task_id, job_id, status:"queued", progress, poll_url}` |
| POST | `/migrations/{id}/actions/pause` | 暂停 | `platform:migration` | `{version}` | 任务 `paused`（当前批次结束后暂停/检查点） |
| POST | `/migrations/{id}/actions/resume` | 恢复 | `platform:migration` | `{version}` | 任务 `running`（从 checkpoint 续跑） |
| POST | `/migrations/{id}/actions/rollback` | 回滚（撤销暂存/已导入批次并审计） | `platform:migration` | `{confirm:true, reason}` | `202 {task_id, job_id, status:"rolling_back", rollback_available}` |
| POST | `/migrations/{id}/actions/report-batch-result` | 业务域回报暂存批次导入/回滚结果（内部服务认证，禁止业务域跨 schema 直写） | 内部服务认证 | `{batch_no, entity, status:"imported"|"failed"|"rolled_back", error?, idempotency_key}` | 平台幂等更新 staging/batch/job 状态并推进进度 |
| POST | `/migrations/{id}/batches/{batch_no}/rows` | 业务域按批次读取/流式拉取暂存行数据（内部服务认证；校验 `target_domain` 与 `store_id` 权限，分页/游标） | 内部服务认证 | `{entity, cursor?, limit?}` | `{rows:[{source_pk,row_data,idempotency_key}], next_cursor}`（服务端解密敏感字段；`row_data` 仅对目标业务域服务开放） |
| GET | `/migrations/{id}/reconcile` | 对账结果 | `platform:migration` | — | 对账项列表（来源/目标/差异） |
| GET | `/migrations/{id}/logs` | 迁移日志 | `platform:migration` | `page,page_size,level` | 分页日志 |

**`POST /migrations/{id}/actions/preview` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "job_id": "uuid-mig-1",
    "status": "preview",
    "previews": [
      { "entity": "product", "entity_label": "商品", "record_count": 128, "conflict_count": 3, "sample": ["Example A", "Example B"] },
      { "entity": "order", "entity_label": "订单", "record_count": 8420, "conflict_count": 12, "sample": ["SO-8821", "SO-8822"] },
      { "entity": "customer", "entity_label": "客户", "record_count": 5120, "conflict_count": 8, "sample": ["C-102", "C-103"] },
      { "entity": "inventory", "entity_label": "库存", "record_count": 128, "conflict_count": 2, "sample": ["SKU-001 320"] }
    ]
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /migrations/{id}/actions/start` 响应示例（202）**

```json
{
  "code": "OK",
  "message": "accepted",
  "data": {
    "task_id": "uuid-mig-1",
    "job_id": "uuid-mig-1",
    "status": "queued",
    "current_step": 3,
    "current_step_label": "排队待执行",
    "progress": 0,
    "poll_url": "/api/v1/platform/migrations/uuid-mig-1",
    "note": "按批次幂等写入 platform.migration_staging，由业务域导入落库；支持暂停/断点续跑/回滚"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.7 Skill / Tool / Prompt 管理

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/skills` | Skill 列表 | `skill:write` | `status,owner,risk_level,page,page_size` | 分页 Skill（名称/当前版本/owner/风险/状态/评测/更新时间） |
| POST | `/skills` | 新建 Skill 草稿 | `skill:write` | `{name, display_name?, description, owner, initial_version?:{semver, risk_level, description, input_schema?, output_schema?, tool_bindings?, prompt_bindings?, model_profile?, change_note?}}` | `201 skill + version(draft)`；版本默认 `0.1.0` |
| GET | `/skills/{id}` | Skill 详情/版本 | `skill:write` | — | Skill + 当前版本（工具绑定/评测/审批/状态） |
| GET | `/skills/{id}/versions` | 版本历史 | `skill:write` | — | 版本列表 |
| POST | `/skills/{id}/versions` | 新建版本草稿 | `skill:write` | `{semver, risk_level, description, input_schema, output_schema, tool_bindings, prompt_bindings, model_profile, change_note}` | `201 skill_version`（`draft`，`eval_status=not_evaluated`）；`tool_bindings[].risk_level` 必须匹配工具注册表 |
| POST | `/skills/{id}/versions/{version_id}/actions/run-eval` | 运行评测集 | `skill:write` | `{dataset_version?}` | `202 {task_id, eval_run_id, status:"queued", poll_url}`；未评测不得提交审批 |
| GET | `/skills/{id}/versions/{version_id}/evals` | 评测记录/维度 | `skill:write` | `page,page_size` | eval 列表（score/dimensions/status） |
| GET | `/skills/{id}/versions/{version_id}/eval-runs/{eval_run_id}` | 评测运行详情/进度 | `skill:write` | — | eval 状态、score、dimensions、error |
| POST | `/skills/{id}/versions/{version_id}/actions/submit-approval` | 提交发布审批（审批人矩阵 `required_role_id=team_lead`、`required_permission='skill:publish'`；R3 绑定双审批 `[team_lead, platform_admin]`） | `skill:write` | `{note?, version}` | `{status:"pending_approval", approval_id, requires_dual_approval}`；校验评测通过、R3 绑定双审批（允许绑定但 `auto_executable=false`） |
| POST | `/skills/actions/batch-approve` | 批量审批待审批 Skill（转发审批中心，必须带审批单） | `approval:decide`（同时需 `skill:publish`） | `{items:[{approval_id, version?}], note?}` | `results:[{id,ok,code,message,data?}]`；仅转发 `ApprovalService`，R3/双审批项逐人处理或跳过，禁止绕过 |
| GET | `/tools` | 工具注册列表 | `platform:admin` | `domain,risk_level,status,page,page_size` | 工具列表（名称/风险/审批策略/自动可执行/owner/版本） |
| POST | `/tools` | 注册/更新工具（MCP 适配/域工具） | `platform:admin` | 工具契约字段（含 `risk_level`/`approval_policy`/`auto_executable`/`audit_fields`） | `201 tool`（R3 强制 `auto_executable=false`；R2 必须 `approval_policy=required`） |
| GET | `/prompts` | Prompt 模板/版本列表 | `platform:admin` | `status,page,page_size` | 模板与版本摘要 |
| POST | `/prompts/{key}/versions` | 新建 Prompt 版本 | `platform:admin` | `{semver, content, change_note}` | `201 prompt_version`（草稿，`semver` 与模板唯一） |
| POST | `/prompts/{key}/versions/{version}/actions/evaluate` | 评估集回归 | `platform:admin` | `{dataset?}` | `202 {task_id, eval_run_id, status:"queued", poll_url}` |
| GET | `/prompts/{key}/versions/{version}/eval-runs/{eval_run_id}` | Prompt 评估运行详情 | `platform:admin` | — | eval 状态、score、datasets、error |
| POST | `/prompts/{key}/versions/{version}/actions/submit-approval` | 提交发布审批（`type=prompt_publish`；审批人矩阵 `required_role_id=platform_admin`、`required_permission='platform:admin'`） | `platform:admin` | `{note?, version}` | 版本 `pending_approval` + `approval_id`；校验 `eval_status=passed` |
| POST | `/prompts/{key}/versions/{version}/actions/publish` | 发布 Prompt 版本（审批通过后执行） | `platform:admin`（消费审批结果也可触发） | `{note?, version}` | 校验审批通过且匹配版本后置 `active`、旧版本归档、写 `published_by/published_at`；未评测/未审批拒绝 |

**`POST /skills` 请求/响应示例**

```json
// Request
{
  "name": "refund_suggestion",
  "display_name": "退款建议草稿",
  "description": "基于会话与订单上下文生成退款建议草稿（不执行退款）",
  "owner": "Service",
  "initial_version": {
    "semver": "0.1.0",
    "risk_level": "R1",
    "description": "只生成建议草稿",
    "tool_bindings": [{ "tool_name": "SuggestRefund", "risk_level": "R1", "approval_policy": "none" }],
    "prompt_bindings": [{ "key": "refund_suggestion", "version": "0.1.0" }],
    "model_profile": "standard",
    "change_note": "初版草稿"
  }
}
// Response data
{
  "skill": { "id": "uuid-skill-refund", "name": "refund_suggestion", "owner": "Service", "status": "draft", "current_version_id": "uuid-sv-010" },
  "version": {
    "id": "uuid-sv-010",
    "semver": "0.1.0",
    "risk_level": "R1",
    "status": "draft",
    "eval_status": "not_evaluated",
    "eval_score": null,
    "tools": ["SuggestRefund"],
    "approval": null
  },
  "note": "需完成评测后才能提交发布审批；Skill Management Agent 只可起草，不能自批"
}
```

**`POST /skills/{id}/versions/{version_id}/actions/submit-approval` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "skill_id": "uuid-skill-ad-launch",
    "version_id": "uuid-sv-130",
    "semver": "1.3.0",
    "status": "pending_approval",
    "approval_id": "uuid-ap-04",
    "requires_dual_approval": false,
    "approval_policy": "小组负责人审批",
    "approval_url": "/platform-approvals?focus=uuid-ap-04"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.8 文件、导出、审计、通知

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| POST | `/files/presign` | 获取预签名上传 URL（写入每次上传独立临时 key，签名绑定 Content-Type 与最大长度） | `platform:file` + 业务域写权限（浏览器用户正常上传路径；内部服务单独用服务凭证） | `{filename, mime_type, size_bytes, purpose, store_id, ref_type?, ref_id?, platform_shared?:false}`（非共享时 `store_id` 必填；`platform_shared=true` 仅管理员且 `store_id=null`） | `{file_id, upload_url, method:"PUT", expires_in, headers:{Content-Type}}`；预签名策略固定允许 MIME 与大小上限并持久化 `is_platform_shared` |
| POST | `/email/send-tasks` | 创建发信任务（内部服务调用，客服离线留言/营销/通知） | 内部服务认证 | `{store_id, source_domain, source_ref_type, source_ref_id, sender_identity_id?, template_key?, subject?, body_ref?, recipient_email?, recipients?:[{email, customer_id?}], idempotency_key}` | `201 {mail_task_id, status:"queued", poll_url:"/api/v1/platform/email/send-tasks/{mail_task_id}"}`；单收件人记录到任务，批量创建 `email_send_recipient`；完成后发 `platform.email.sent` / `platform.email.failed` 与收件人级 `platform.email.event_recorded` |
| GET | `/email/send-tasks/{mail_task_id}` | 发信任务进度/结果 | 内部服务认证 | — | `{mail_task_id,status,provider_message_id?,error_code?,error_message?}` |
| POST | `/files/complete` | 完成上传登记：服务端 HEAD 校验临时对象大小/MIME/哈希，校验通过后原子复制/移动到按 `file_id+sha256` 绑定的最终不可变 key 并删除临时对象，再进入扫描 | `platform:file` + 业务域写权限（按 `file_id` 读取 `is_platform_shared` 判断管理员） | `{file_id, sha256?, store_id, ref_type?, ref_id?}`（不得改写 presign 绑定的 `store_id/ref_type/ref_id/is_platform_shared`） | `200 file`（`status=pending_scan`，扫描通过后 `available`）；临时上传凭证/临时 key 失效，下载只读最终不可变 key；不符 `413 PLATFORM_FILE_TOO_LARGE`/`415 PLATFORM_FILE_TYPE_NOT_ALLOWED` 并删除/忽略对象、写审计 |
| POST | `/files` | 小文件直接上传（multipart） | `platform:file` + 业务域写权限 | `file`, `purpose`, `filename`, `store_id`, `ref_type?`, `ref_id?` | `201 file`（`pending_scan`） |
| GET | `/files/{id}` | 文件元数据/签名下载 | `platform:file` + 业务引用所属域读权限；按 `store_id`/`ref_type/ref_id`/`uploaded_by` 校验站点范围与归属 | `download?: true` | 元数据或 `{url, expires_at}`；隔离/未绑定且非本人上传禁止下载并写审计 |
| POST | `/exports` | 创建导出任务（`customers`/`audit` 等敏感导出自动创建内部审批） | `export:data` + 源域导出/读权限（`platform:export` 视为 `export:data` 别名） | `{report_type, format, filters}`（`filters.store_id` 必须属于用户站点范围） | 非敏感：`202 {task_id, status:"queued", poll_url}`；敏感：`202 {task_id, status:"pending_approval", approval_id, poll_url}`（创建 `export_job(status=pending_approval)` 并由平台内部生成 `type='data_export'` 审批，审批通过后内部消费 `decided` 置 `queued` 执行、写 `approved_by`）；写审计 |
| GET | `/exports/{id}` | 导出状态/下载（创建人或显式授权） | `export:data` 或创建人 | — | 导出任务 + `file_id`/下载 URL（完成后）；校验 `store_id`/创建人 |
| GET | `/audit-logs` | 审计日志查询 | `platform:audit_read` | `actor_id,action,resource_type,resource_id,store_id,date_from,date_to,result,page,page_size` | 分页审计（脱敏） |
| GET | `/notifications` | 站内通知列表（仅当前用户） | 已登录 | `delivery_status,unread,page,page_size` | 分页通知（强制 `user_id=当前用户`） |
| POST | `/notifications/{id}/actions/read` | 标记已读（仅当前用户） | 已登录 | — | 通知 `read_at` 设置；校验归属 |
| GET | `/stores` | 站点列表（权限范围内） | 已登录 | — | 站点列表（按用户站点范围裁剪） |

**`POST /files/presign` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "file_id": "uuid-file-1",
    "upload_url": "https://storage.example.com/upload/....?X-Amz-Signature=...",
    "method": "PUT",
    "expires_in": 900,
    "headers": { "Content-Type": "image/png" }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /exports` 请求/响应示例**

```json
// Request
{ "report_type": "orders", "format": "xlsx", "filters": { "store_id": "uuid-s01", "status": "pending_fulfillment", "date_from": "2026-11-01", "date_to": "2026-11-18" } }
// Response data
{ "task_id": "uuid-export-1", "status": "queued", "poll_url": "/api/v1/platform/exports/uuid-export-1" }
```

---

---

## 4. 错误码（域内）

| 错误码 | HTTP | 含义 |
|---|---|---|
| `AUTH_INVALID_CREDENTIALS` | 401 | 匿名登录统一失败（账号不存在/密码错误/禁用/锁定，同一文案） |
| `AUTH_ACCOUNT_DISABLED` | 403 | 已认证用户被停用后的受限操作 |
| `AUTH_ACCOUNT_LOCKED` | 403 | 已认证用户被锁定后的受限操作 |
| `AUTH_MFA_REQUIRED` | 401 | 需二次验证（details 带 `challenge_id`/`expires_at`，不发放 token） |
| `AUTH_MFA_INVALID` | 401 | 二次验证码错误/过期 |
| `AUTH_RESET_TOKEN_INVALID` | 422 | 重置 token 无效/过期 |
| `AUTH_STATE_INVALID` | 400 | OIDC state/nonce 校验失败 |
| `AUTH_RATE_LIMITED` | 429 | 登录/重置频率超限 |
| `AUTH_PASSWORD_CHANGE_REQUIRED` | 403 | 首次登录未改密 |
| `SESSION_EXPIRED` | 401 | 会话过期 |
| `PLATFORM_CONNECTION_NOT_FOUND` | 404 | 连接不存在 |
| `PLATFORM_CONNECTION_INVALID_STATE` | 422 | 连接状态不允许操作 |
| `PLATFORM_CONNECTION_AUTH_FAILED` | 422 | 授权/凭证校验失败 |
| `PLATFORM_OAUTH_STATE_INVALID` | 400 | OAuth state/PKCE 已消费、过期或与回调不匹配 |
| `PLATFORM_USER_NOT_FOUND` | 404 | 用户不存在 |
| `PLATFORM_USER_DISABLED` | 422 | 用户已停用 |
| `PLATFORM_USER_LAST_ADMIN` | 422 | 不能停用/降级最后一个 active `platform_admin` 或操作自己 |
| `PLATFORM_USER_INVITE_DUPLICATE` | 409 | 邮箱已存在/已邀请 |
| `PLATFORM_APPROVAL_NOT_FOUND` | 404 | 审批单不存在 |
| `PLATFORM_APPROVAL_INVALID_STATE` | 422 | 审批单已决策/状态不允许 |
| `PLATFORM_APPROVAL_FORBIDDEN` | 403 | 无审批权限/非当前审批人/站点不符 |
| `PLATFORM_APPROVAL_SELF_FORBIDDEN` | 403 | 所有审批中申请人/提交 Agent 不可审批自己的审批 |
| `PLATFORM_APPROVAL_DUAL_REQUIRED` | 422 | 需双审批（Skill R3/权限变更） |
| `PLATFORM_APPROVAL_NO_APPROVER` | 422 | 按角色/审批范围/站点无可分配审批人 |
| `PLATFORM_JOB_NOT_FOUND` | 404 | 调度任务不存在 |
| `PLATFORM_JOB_INVALID_STATE` | 422 | 任务状态不允许操作 |
| `PLATFORM_JOB_INVALID_QUEUE` | 400 | 队列/参数非法 |
| `PLATFORM_MIGRATION_NOT_FOUND` | 404 | 迁移任务不存在 |
| `PLATFORM_MIGRATION_INVALID_STATE` | 422 | 迁移状态不允许操作 |
| `PLATFORM_MIGRATION_MAPPING_REQUIRED` | 422 | 必填映射未完成 |
| `PLATFORM_MIGRATION_ROLLBACK_UNAVAILABLE` | 422 | 当前不可回滚 |
| `PLATFORM_SKILL_NOT_FOUND` | 404 | Skill 不存在 |
| `PLATFORM_SKILL_NAME_DUPLICATE` | 409 | Skill 名称重复 |
| `PLATFORM_SKILL_VERSION_DUPLICATE` | 409 | 版本号重复 |
| `PLATFORM_SKILL_EVAL_REQUIRED` | 422 | 未通过评测，不得提交发布 |
| `PLATFORM_SKILL_R3_AUTO_FORBIDDEN` | 422 | R3 工具禁止自动执行（允许绑定但须 `auto_executable=false` 且双审批） |
| `PLATFORM_TOOL_R3_NOT_AUTO` | 422 | R3 工具不可注册为自动执行 |
| `PLATFORM_PROMPT_EVAL_REQUIRED` | 422 | Prompt 未过评估不得发布 |
| `PLATFORM_FILE_TOO_LARGE` | 413 | 文件超限 |
| `PLATFORM_FILE_TYPE_NOT_ALLOWED` | 415 | 文件类型不允许 |
| `PLATFORM_FILE_SCAN_PENDING` | 409 | 文件仍在扫描/隔离中，不可下载或引用 |
| `PLATFORM_EXPORT_NOT_FOUND` | 404 | 导出任务不存在 |
| `PLATFORM_APPROVAL_REQUIRED` | 422 | 通用审批门禁 |

---

---

## 5. 事件（Outbox，生产/消费）

| 事件 | 方向 | payload 关键字段 |
|---|---|---|
| `platform.user.login_audited` | 生产 | `login_audit_id, user_id?, event, result, reason_code?, request_id, created_at`（不含密码/token；IP 等来源信息仅留审计表，不进入消息总线） |
| `platform.user.invited` | 生产 | `invitation_id, email_hash, role_code, store_ids` |
| `platform.connection.status_changed` | 生产 | `connection_id, store_id, platform, from, to, error_code?` |
| `platform.webhook.received` | 生产 | `webhook_event_id, source, topic, connection_id?, store_id?` |
| `platform.approval.requested` | 生产 | `approval_id, code, type, object_type, object_id, risk_level, applicant_id, store_id?, approval_url` |
| `platform.approval.transferred` | 生产 | `approval_id, from_approver_id?, to_approver_id, note?, actor_id` |
| `platform.approval.decided` | 生产 | `approval_id, code, type, object_type, object_id, decision, decided_by, decided_at, note, correlation?`（仅最终 approve/reject 发送） |
| `platform.approval.cancelled` | 生产 | `approval_id, code, type, object_type, object_id, cancelled_by, cancelled_at, reason` |
| `platform.approval.expired` | 生产 | `approval_id, code, type, object_type, object_id, expired_at`（超时关闭；收尾同 cancelled，不触发业务执行） |
| `platform.job.failed` | 生产 | `job_id, job_key, run_id, queue, error_code, retryable` |
| `platform.job.succeeded` | 生产 | `job_id, job_key, run_id, summary` |
| `platform.migration.batch_ready` | 生产 | `job_id, store_id?, batch_no, entity, target_domain, idempotency_key`（业务域按此拉取/消费 `platform.migration_staging`） |
| `platform.migration.batch_rollback_requested` | 生产 | `job_id, store_id?, batch_no, entity, target_domain, idempotency_key, reason`（业务域按批次幂等补偿并回写 staging 状态，平台待全部回写成功再置 `rolled_back`） |
| `platform.migration.progress` | 生产（可选） | `job_id, store_id?, status, progress, entity, batch_no` |
| `platform.migration.completed` | 生产 | `job_id, store_id?, stats, reconcile` |
| `platform.skill.submitted` | 生产 | `skill_id, version_id, semver, owner, risk_level, approval_id, requires_dual_approval` |
| `platform.skill.published` | 生产 | `skill_id, version_id, semver, published_by, published_at` |
| `platform.prompt.published` | 生产 | `template_id, version_id, semver, published_by, published_at` |
| `platform.email.sent` / `platform.email.failed` | 生产 | `mail_task_id, store_id, source_domain, source_ref_type, source_ref_id, status, error_code?` |
| `platform.email.event_recorded` | 生产 | `mail_task_id, store_id, email_hash, provider_message_id, event_type(delivered/bounced/complained/unsubscribed), occurred_at`（收件人级回执，供营销/客服回写） |
| `platform.file.ready` | 生产 | `file_id, store_id?, purpose, mime_type, size_bytes` |
| `platform.approval.decided`（平台内部消费） | 消费 | 平台域内部订阅 `type='skill_publish'`/`prompt_publish`/`permission_change`/`data_export` 的最终决策，按 `approval_id` 幂等：`approved` 发布 Skill/Prompt 版本、将 `permission_change` 写入 `app_user`/`user_role`/`user_site_scope`（或高权限邀请转 `pending`）、将敏感 `export_job` 转 `queued`；`rejected` 时 Skill/Prompt 置 `rejected`（需新版本/重置评测后重提）、邀请置 `revoked`、`export_job` 置 `cancelled` 并写 `error_code`；其余类型交业务域按 `object_type/object_id` 处理 |
| `platform.approval.cancelled` / `platform.approval.expired`（平台内部消费） | 消费 | 按 `approval_id` 幂等清理绑定：Skill/Prompt 版本回 `draft`、高权限邀请 `revoked`、敏感 `export_job` 置 `cancelled` 并写原因/审计；业务域清理自身 `approval_id` 绑定并写时间线 |

- 幂等键示例：`approval.requested:{approval_id}`、`approval.decided:{approval_id}`、`webhook:{source}:{external_event_id}`、`job.failed:{run_id}`、`skill.published:{version_id}`；平台内部消费写 `platform.event_inbox` 去重。
- 审批/审计/登录事件是安全关键事件，消费者与存储不得遗漏；事件重放不改业务结果（幂等）。

---

---

## 6. 页面动作 ↔ API 映射

| 前端动作 | 页面 | API |
|---|---|---|
| 登录 / SSO / 忘记密码 / 重置 / MFA / 首次改密 | 登录认证 | `POST /auth/login`、`GET /auth/sso/authorize`、`POST /auth/forgot-password`、`POST /auth/reset-password`、`POST /auth/mfa/verify`、`POST /auth/first-login/password` |
| 新增连接 / 批量同步 / 重新授权 / 立即同步 / 停用 | 连接 | `POST /connections`、`POST /connections/actions/batch-sync`、`POST /connections/{id}/actions/{reauth|sync|disable}` |
| 邀请用户 / 编辑权限 / 停用 / 批量停用 | 用户与权限 | `POST /users/invitations`、`PATCH /users/{id}`、`POST /users/{id}/actions/disable`、`POST /users/actions/batch-disable` |
| 通过 / 拒绝 / 转交 / 批量通过 | 审批中心 | `POST /approvals/{id}/actions/{approve|reject|transfer}`、`POST /approvals/actions/batch-approve` |
| 立即运行 / 暂停 / 恢复 / 重试 / 查看日志 | 调度 | `POST /scheduler/jobs/{id}/actions/{run|pause|resume|retry}`、`GET /scheduler/runs/{run_id}/logs` |
| 映射保存 / 生成预览 / 开始迁移 / 暂停 / 回滚 | 迁移 | `PUT /migrations/{id}/mappings`、`POST /migrations/{id}/actions/{preview|start|pause|rollback}` |
| 新建 Skill / 查看评测 / 提交审批 / 批量审批 | Skill 管理 | `POST /skills`、`POST /skills/{id}/versions/{vid}/actions/run-eval`、`.../submit-approval`、`GET /skills/{id}/versions/{vid}/evals`、`POST /skills/actions/batch-approve` |
| 敏感导出审批 | 导出/审批中心 | `POST /exports`（敏感报表自动创建 `data_export` 审批）+ 审批中心 `POST /approvals/{id}/actions/{approve|reject}` |
| 上传统一入口（商品图/参考图/证据/文件） | 各页面 | `POST /files/presign` → PUT → `POST /files/complete` |
| 导出各列表 | 各页面 | `POST /exports`、`GET /exports/{id}` |

---

---

## 7. 待确认项

1. ~~Keycloak 集成模式~~（已定稿：生产统一 BFF + OIDC Auth Code + PKCE 并 302 跳转 Keycloak 登录，`/login` 仅本地/测试开关启用且生产禁用；refresh token 仅存 HttpOnly Secure SameSite Cookie 并轮换；MFA/首次改密由 Keycloak 或 BFF 挑战流承接）。
2. 用户/角色存储：Keycloak 为角色主数据 vs `platform.role/user_role` 为本系统细化权限（站点/审批范围）；同步方向需确定，本文以平台域表为细粒度权限来源，Keycloak 负责认证。
3. 审批双审批（小组负责人 + 平台管理员）已定为串行且审批人互异（首人通过→`partially_approved`）；审批 SLA 时长与超时策略仍待 OQ 审批矩阵确认；批量通过的 R3 项一律不自动通过。
4. `platform.migration` 只写 `platform.migration_staging`，由业务域导入/回滚；各业务域导入回滚的补偿边界需与迁移演练方案细化。
5. 文件病毒扫描/内容审核已定：`complete` 后 `pending_scan`→`available`/`quarantined`，隔离禁止下载；具体扫描引擎与对象存储生命周期策略待平台/安全确认。
6. Prompt Registry 是否需要独立 UI 管理页（当前无前端页面，仅 API/治理），后续在平台域扩展。
7. 站点 `platform.store` 与平台域「连接」的 1:N 关系（一个店铺可能有 Shopify/Meta/物流/邮件多个连接）已在 `connection` 体现；站点主数据来源（迁移/手工）待确认。
8. 审计日志保留年限、导出审批与脱敏规则待合规确认；日志中 `diff` 不允许存放密码/密钥/PII 全量。
