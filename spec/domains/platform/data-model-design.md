# 平台域（Platform）数据表设计

> 位置：`spec/domains/platform/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F15、6.15）、`../../domain-module-design.md`（4.7、4.7.1 登录认证）、`../../agent-design.md`（6 Tool Gateway、7 Skill/Prompt 治理、9 审批、12 数据归属）、`../../technical-decision.md`、`../../ui-draft/page-designs.md`（3.0、3.8）、`../../data-model-conventions.md`、`./api-design.md`
> 前端页面：`frontend/src/pages/auth.tsx`、`frontend/src/pages/platform.tsx`
> 说明：本文定义 platform 域 `platform` schema 的数据表、字段类型、索引约束与数据归属；API 接口、JSON 请求/响应格式、错误码与事件见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。
>
> **收敛说明（2026-12-28）**：通用底座表 `store`（本节 `platform.store`）、`file`（§2.7 `platform.file`）、`audit_log`/`idempotency_key`（§2.8）与 `outbox_events`/`event_inbox` 的目标归属已收敛到 `../shared/data-model-design.md`（schema `shared`）；`platform.file` 目标态拆为 `shared.file_object` + `shared.file_link`。本文对应章节在迁移期作为现状/过渡参考，落地以 shared 目标态为准；平台域保留 IAM（`app_user`/`role`/`user_site_scope`）、连接/凭证、审批、调度、迁移、Skill/Tool/Prompt、导出、通知、登录审计与外部 Webhook 去重等能力表。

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

## 2. 数据表（schema `platform`）

### 2.1 登录认证与用户权限

#### `platform.app_user`（用户）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 用户 ID |
| keycloak_sub | varchar(128) UNIQUE | Keycloak subject（OIDC sub） |
| username | varchar(128) UNIQUE | 登录名/邮箱 |
| email | varchar(256) | 邮箱（登录展示/通知；脱敏返回策略按角色） |
| display_name | varchar(128) | 姓名（如 张三） |
| status | varchar(16) | `invited`（已邀请未激活）/ `active`（正常）/ `disabled`（停用）/ `locked`（登录锁定） |
| mfa_enabled | boolean | 是否启用 MFA（Keycloak 同步；`mfa_required` 由租户策略 + 角色派生） |
| must_change_password | boolean | 首次登录/强制改密标记 |
| approval_scope | jsonb NULL | 审批范围：`{approval_types:["purchase","refund",...], max_risk_level:"R3", store_ids?:[...]}`；无此字段/空表示不可审批 |
| last_login_at | timestamptz NULL | 最近登录 |
| created_by / created_at / updated_at | | |
| version | integer | 乐观锁 |

- 索引：`(status)`、`(email)`；停用后立即失效会话（Keycloak 注销 + 会话黑名单/Redis）。

#### `platform.role`（角色）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(64) UNIQUE | `operator`（运营）/ `product_dev`（产品开发）/ `purchasing`（采购）/ `warehouse`（仓储/履约）/ `service`（客服）/ `finance`（财务）/ `management`（管理层）/ `team_lead`（小组负责人，Skill/Prompt 发布审批组）/ `platform_admin`（平台管理员） |
| name | varchar(64) | 展示名 |
| description | varchar(256) NULL | |
| is_system | boolean | 内置角色（不可删） |
| created_at / updated_at | | |

#### `platform.user_role`（用户-角色）

| 字段 | 类型 | 说明 |
|---|---|---|
| user_id | uuid FK → app_user.id | 复合主键 |
| role_id | uuid FK → role.id | 复合主键 |
| assigned_by / assigned_at | uuid / timestamptz | |

#### `platform.user_site_scope`（用户站点范围）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK → app_user.id | |
| store_id | uuid NULL FK → store.id | `scope_type='site'` 时必填；`scope_type='all'` 时必须为 NULL |
| scope_type | varchar(16) | `site`（指定站点）/ `all`（全部站点） |
| created_by / created_at | uuid / timestamptz | 审计 |

- 约束：`CHECK ((scope_type='all' AND store_id IS NULL) OR (scope_type='site' AND store_id IS NOT NULL))`；唯一部分索引 `(user_id) WHERE scope_type='all'`（每个用户最多一条全部站点）；唯一索引 `(user_id, store_id) WHERE scope_type='site'`。`store_code` 不落本表，展示时联表 `platform.store.code` 派生。
- 站点主表 `platform.store` 见下，域内 FK 直接引用。

#### `platform.store`（站点/店铺注册表，平台域持有）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 站点/店铺 ID（API 中 `store_id`） |
| code | varchar(16) UNIQUE | 展示短码 `S01` |
| name | varchar(128) | 店铺名 |
| platform | varchar(24) | `shopify`（默认） |
| domain | varchar(256) NULL | 站点域名 |
| timezone | varchar(64) | 站点时区 |
| currency | char(3) | 站点币种 |
| status | varchar(16) | `active` / `inactive` |
| created_at / updated_at | | |

#### `platform.role_permission`（角色权限点）

| 字段 | 类型 | 说明 |
|---|---|---|
| role_id | uuid FK → role.id | 复合主键 |
| permission | varchar(64) | 权限点（如 `product:write`、`approval:decide`、`platform:admin`） |
| created_at | timestamptz | |

- 权限点来源清单可放配置/代码常量，本表映射角色授予；与 Keycloak role/client role 同步或由后端鉴权读取本表（二选一并保持一致）。

#### `platform.login_audit`（登录审计，只追加）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| user_id | uuid NULL | 用户（未匹配可空） |
| username_attempted_hash | varchar(128) NULL | 尝试账号哈希（不存明文密码） |
| event | varchar(32) | `login_success` / `login_failed` / `logout` / `password_reset_requested` / `password_reset_completed` / `mfa_success` / `mfa_failed` / `sso_callback` / `account_locked` / `session_expired` / `first_login_password_changed` |
| result | varchar(16) | `success` / `failed` / `denied` |
| reason_code | varchar(64) NULL | 统一失败原因码（不区分账号是否存在） |
| ip | inet NULL | 来源 IP |
| user_agent | varchar(512) NULL | UA |
| request_id / trace_id | varchar(64) NULL | |
| created_at | timestamptz | |

- 索引：`(user_id, created_at desc)`、`(event, created_at)`；**不记录密码/token/验证码**。

#### `platform.user_invitation`（邀请用户）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| email | varchar(256) | 被邀请邮箱 |
| display_name | varchar(128) NULL | 姓名 |
| role_id | uuid FK | 预分配角色 |
| site_scope | jsonb | `{type:"site"|"all", store_ids:[...]}` |
| approval_id | uuid NULL | 高权限角色邀请的双审批单（`type='permission_change'`，`object_type='platform.user_invitation'`） |
| token_hash | varchar(128) | 激活 token 哈希 |
| status | varchar(16) | `pending_approval`（待审批）/ `pending`（待接受）/ `accepted` / `expired` / `revoked` |
| expires_at | timestamptz | |
| invited_by / created_at | uuid / timestamptz | |

- 邀请后生成 Keycloak 用户/临时密码由 Keycloak 策略承接；首次登录强制改密（`must_change_password=true`）。

#### `platform.password_reset_token`（密码重置令牌，只存哈希）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK → app_user.id | 用户 |
| token_hash | varchar(128) UNIQUE | 一次性重置 token 哈希（SHA-256，不存明文） |
| expires_at | timestamptz | 过期时间（建议 15–30 分钟） |
| used_at | timestamptz NULL | 已使用时间（单次消费） |
| requested_ip | inet NULL | 请求 IP |
| request_id | varchar(64) NULL | 追踪 ID |
| created_at | timestamptz | 创建时间 |

- `/forgot-password` 统一返回 202 并写入（若邮箱存在）；`/reset-password` 校验哈希、未过期、未使用且账号 `active`，成功后写入 `used_at`、作废旧会话；限流与审计写 `login_audit`。若由 Keycloak 托管重置流程，则本表不启用并在实现中明确单一来源。

### 2.2 连接与凭证

#### `platform.secret_ref`（凭证引用，只存引用）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL FK → store.id | 所属站点（RLS；凭证不得跨站点复用） |
| platform | varchar(24) | 凭证所属连接平台（`shopify` / `meta` / `logistics` / `email` / `payment` 等） |
| provider | varchar(24) | 密钥后端（`vault` / `aws_secrets_manager` / `local_encrypted`） |
| key_path | varchar(256) | 密钥路径/名称（不存明文） |
| version | varchar(32) | 密钥版本 |
| scope | varchar(64) | 用途（如 `meta_oauth`、`shopify_api`） |
| status | varchar(16) | `active` / `rotating` / `disabled` |
| last_rotated_at / last_verified_at | timestamptz NULL | |
| created_by / created_at / updated_at | | |

- 业务域/平台连接只持 `secret_ref_id`；日志/响应永不返回明文。绑定校验：`secret_ref.store_id` 必须等于 `connection.store_id`、`secret_ref.platform` 等于 `connection.platform`，且 `scope` 与平台映射一致（如 `shopify_api→shopify`、`meta_oauth→meta`）；已绑定其他连接或 `disabled` 的凭证禁止复用，调用方需具备对应站点范围。

#### `platform.connection`（外部平台连接）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid FK → store.id | 所属店铺 |
| store_code | varchar(16) | 展示短码 |
| platform | varchar(24) | `shopify` / `meta` / `tiktok` / `google` / `logistics` / `email` / `payment` |
| name | varchar(128) | 连接名（如 `S01 Shopify`、`Meta 广告 S01`） |
| external_ref | varchar(256) NULL | 外部站点域名/广告账户 ID 等 |
| status | varchar(16) | `active`（正常）/ `error`（异常）/ `disabled`（停用）/ `pending_auth`（待授权） |
| api_version | varchar(32) NULL | 如 `2026-10` |
| credential_ref_id | uuid NULL FK → secret_ref.id | 凭证引用 |
| scopes | jsonb | 授权范围列表 |
| config | jsonb | 非敏感配置（API 基址/账户选项/同步策略） |
| rate_limit_status | varchar(16) | `normal` / `limited` / `exhausted` |
| last_sync_at | timestamptz NULL | 最近同步 |
| last_verified_at | timestamptz NULL | 最近授权/凭证验证通过时间 |
| last_error_code / last_error_message | varchar(64) / varchar(512) NULL | 最近错误（如 `token expired`） |
| created_by / created_at / updated_at | | |
| version | integer | 乐观锁 |

- 唯一索引：`(store_id, platform, COALESCE(external_ref, name))`；索引 `(platform, status)`。
- 连接测试/同步经平台域适配器；业务域只引用 `connection_id`/`store_id`，不读 `secret_ref`。

#### `platform.oauth_state`（外部授权 OAuth state/PKCE 临时状态）

| 字段 | 类型 | 说明 |
|---|---|---|
| state | varchar(128) PK | 随机 state（一次性） |
| store_id | uuid NOT NULL FK → store.id | 站点 |
| connection_id | uuid NOT NULL FK → connection.id | 目标连接（新建连接先创建 `pending_auth` 连接，再创建 state 指向该连接；重新授权同样指向已有连接） |
| provider | varchar(24) | OAuth 平台：`shopify` / `meta` / `tiktok` / `google`（`logistics`/`email`/`payment` 等非 OAuth 连接走 `bind-credential`，不创建本表记录） |
| code_verifier | text | PKCE verifier（加密存储或 SecretRef 引用） |
| redirect_uri | varchar(512) | 预注册回调地址 |
| requested_by | uuid NOT NULL | 发起人 |
| expires_at | timestamptz | 过期时间（建议 10 分钟） |
| consumed_at | timestamptz NULL | 已消费时间 |
| created_at | timestamptz | 创建时间 |

- 回调只允许预注册 `redirect_uri`；`state` 作为一次性能力凭证（不依赖浏览器会话），一次消费并校验 `expires_at`/`connection_id`/provider/store_id；换 token 前按 `requested_by` 复核账号仍 active、具备 `platform:connection` 与目标站点范围，且连接未被停用/改绑；平台服务端用授权码换取 token 写入 `secret_ref`，绝不把 `auth_code` 交给前端提交。

#### `platform.connection_sync_run`（连接同步运行）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| connection_id | uuid FK → connection.id | |
| store_id | uuid NOT NULL FK → store.id | 站点（RLS） |
| trigger | varchar(16) | `manual` / `scheduled` / `webhook` / `retry` |
| scope | varchar(16) | `orders` / `all`（同步范围） |
| progress | integer | 0–100（任务进度） |
| status | varchar(16) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled` |
| stats | jsonb | 如 `{orders_fetched:12, products_synced:5}` |
| error_code / error_message | varchar(64) / varchar(512) NULL | |
| started_at / finished_at | timestamptz NULL | |
| created_at | timestamptz | |

- 索引：`(store_id, created_at desc)`、`(connection_id, status)`。

#### `platform.connection_log`（连接日志）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| connection_id | uuid FK → connection.id | |
| store_id | uuid NOT NULL FK → store.id | 站点（RLS） |
| sync_run_id | uuid NULL FK → connection_sync_run.id | |
| level | varchar(8) | `info` / `warn` / `error` |
| message | varchar(512) | 脱敏日志 |
| meta | jsonb | 摘要 |
| created_at | timestamptz | |

- 索引：`(store_id, connection_id, created_at desc)`；前端「最近日志」读取最近 3 条（可分页全量）。

#### `platform.webhook_event`（外部 Webhook 去重/落库）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| source | varchar(24) | `shopify` / `meta` / `email` / `payment` |
| connection_id | uuid NULL FK → connection.id | |
| store_id | uuid NULL FK → store.id | 站点（可空表示平台级/无站点事件） |
| external_event_id | varchar(128) | 平台事件 ID（如 `X-Shopify-Webhook-Id`） |
| topic | varchar(64) | 主题（如 `orders/create`） |
| payload_ref | text NULL | 原始 payload 对象存储引用（含 sha256/size/mime 元数据） |
| payload_summary | jsonb | 摘要（不含密钥/PII 全量） |
| status | varchar(16) | `received` / `processing` / `processed` / `failed` / `ignored` |
| error | varchar(512) NULL | |
| received_at / processed_at | timestamptz | |

- 唯一索引：`(source, external_event_id)`；索引 `(store_id, received_at desc)`；验签在入口完成，失败 `401` 不落库/或落拒绝审计。

### 2.3 审批中心

#### `platform.approval_request`（审批单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `AP-01` |
| type | varchar(32) | `purchase`（采购）/ `ad_publish`（广告发布）/ `commission`（提成结算）/ `skill_publish`（Skill 发布）/ `prompt_publish`（Prompt 发布）/ `refund`（退款）/ `recharge`（充值）/ `listing_publish`（批量上架）/ `email_send`（邮件发送）/ `inventory_adjust`（库存调整）/ `permission_change`（权限变更）/ `data_export`（敏感数据导出）/ `other` |
| object_type | varchar(64) | 业务对象类型（如 `trade.purchase_order`、`platform.skill_version`），用于回调路由 |
| object_id | uuid | 业务对象 ID |
| title | varchar(256) | 对象摘要/标题（如 `采购单 PO-102`） |
| risk_level | varchar(8) | `R0` / `R1` / `R2` / `R3`（R3 必须人工逐项确认；展示高风险）；由平台按 `object_type`/工具注册表策略服务端计算或复核，拒绝低于服务端结果的申报值 |
| risk_source | varchar(16) | `server_policy`（服务端判定）/ `caller_reported`（仅记录，不参与门禁） |
| status | varchar(16) | `pending`（待审批）/ `partially_approved`（双审批已通过一人，待其余审批人）/ `approved`（已通过）/ `rejected`（已拒绝）/ `transferred`（转交中，记录新审批人后回到 `pending`）/ `cancelled`（已取消）/ `expired`（超时） |
| applicant_id | uuid | 申请人（用户/系统账号） |
| applicant_type | varchar(16) | `user` / `agent` / `system` |
| applicant_name | varchar(128) | 申请人展示 |
| created_by_agent_run_id | uuid NULL | 逻辑引用 `agent.run.id` |
| store_id | uuid NULL | 站点（用于站点范围校验/展示；公司级审批可空并标注共享语义） |
| impact | text | 影响说明（金额/范围/预算等） |
| reason | text | 申请理由 |
| payload | jsonb | 对象快照/执行参数（脱敏，供审批人查看与恢复执行引用） |
| required_permission | varchar(64) | 审批所需权限（默认 `approval:decide`） |
| required_role_id | uuid NULL FK → role.id | 要求审批人具备的角色（单步审批简写） |
| required_roles | jsonb NULL | 多步审批要求（双审批按步骤串行）：`[{step_no, role_code, permission?, approval_scope?}]`；`requires_dual_approval=true` 或 `required_approvals>1` 时必填，如 `[{"step_no":1,"role_code":"team_lead"},{"step_no":2,"role_code":"platform_admin"}]` |
| required_approvals | smallint | 需要通过的审批人数（默认 1；双审批为 2） |
| approved_count | smallint | 已通过人数（默认 0） |
| requires_dual_approval | boolean | 是否需要双审批（如 Skill 绑定 R3/改权限） |
| current_approver_id | uuid NULL | 当前审批人（由 ApprovalService 按 `required_role_id` + `approval_scope` + 站点范围分配） |
| sla_due_at | timestamptz NULL | 审批 SLA |
| correlation | jsonb | 回调关联：`{agent_run_id?, interrupt_id?, flow_type?}`（审批通过后恢复 Agent 图或驱动业务域） |
| caller_service | varchar(64) | 调用服务/来源（`trade` / `marketing` / `agent` 等） |
| idempotency_key | varchar(128) | 创建幂等键（与 `caller_service` 联合唯一，防止业务域重复创建审批单） |
| request_hash | varchar(64) | 请求内容哈希（同 key 不同内容返回 `409 IDEMPOTENCY_CONFLICT`） |
| created_at / updated_at | timestamptz | |
| decided_at | timestamptz NULL | 最终决策时间 |
| decided_by | uuid NULL FK → app_user.id | 最终决策人 |
| decision_note | text NULL | 最终决策意见 |
| version | integer | 乐观锁 |

- 索引：`(type, status, created_at desc)`、`(object_type, object_id)`、`(applicant_id)`、`(current_approver_id, status)`、`(store_id)`；唯一索引 `(caller_service, idempotency_key)`（重复 key 时校验 `request_hash`/type/object，匹配才返回既有，不匹配 `409 IDEMPOTENCY_CONFLICT`）。
- 状态机：`pending → partially_approved → approved | rejected`；转交只写 `approval_step` 并更新 `current_approver_id` 后保持/回到 `pending`，不发送 `decided` 事件；仅 `approve` 且 `approved_count >= required_approvals` 后置 `approved` 并发 `platform.approval.decided`；任一 `reject` 立即 `rejected` 并发 decided；`cancel` 仅 `pending/partially_approved`，置 `cancelled` 并发 `platform.approval.cancelled`；超时由调度置 `expired`、写 `approval_step.action='expired'` 并发 `platform.approval.expired`（若配置）。平台内部消费者及业务域对非通过终态的收尾：`cancelled`/`expired` 清审批绑定，Skill/Prompt 版本回 `draft`（`rejected` 置 `rejected` 且不得原样重提，需新建版本或显式重提并重置评测/审批），高权限邀请置 `revoked`，`export_job` 置 `cancelled` 并写原因；业务对象保持/恢复原状态并写时间线。**平台域不直接改业务表（内部治理对象除外）**。
- 审批人分配：创建时按 `required_roles`（无则 `required_role_id`）+ `required_permission` + 用户 `approval_scope` + 站点范围选取候选审批人，并强制排除 `applicant_id`、`created_by_agent_run_id`/提交 Agent 身份及该单已 approve 的 actor；当前步骤的 `current_approver_id` 初始化为候选审批人/组代表，候选为空时创建失败 `422 PLATFORM_APPROVAL_NO_APPROVER`。双审批按 `required_roles` 步骤串行：创建时校验每一步都存在与之前步骤互异的合法候选人，首步通过后置 `partially_approved` 并分配下一步 `current_approver_id`；序号写入 `approval_step`，同一 `actor_id` 不得重复通过同一审批单；转交同样按当前步骤候选规则校验并锁定审批单事务；`permission_change`（含高权限邀请与用户权限编辑）强制 `requires_dual_approval=true`、`required_approvals=2`、`required_roles=[{step_no:1,role_code:"team_lead"},{step_no:2,role_code:"platform_admin"}]`，由 ApprovalService 服务端补齐并校验，不得缺省或单审批。
- 审批矩阵（服务端按 `type` 强制）：`skill_publish` 的审批人要求 `required_role_id=team_lead`、`required_permission='skill:publish'`，绑定 R3 工具时 `required_roles=[team_lead, platform_admin]`；`prompt_publish` 的审批人要求 `required_role_id=platform_admin`、`required_permission='platform:admin'`（提交权限同样为 `platform:admin`）；提交后不得由提交人/Agent 自批。
- 风险与自批约束：`risk_level` 由平台 `ApprovalService` 按对象类型/工具注册表/审批策略服务端计算，调用方传入的低风险值不得覆盖；`risk_level='R3'` 不允许批量静默通过；**所有审批**均禁止申请人或提交 Agent 作为同一审批单的决策人（approve/reject/transfer 与批量接口统一执行，`PLATFORM_APPROVAL_SELF_FORBIDDEN`）。

#### `platform.approval_step`（审批步骤/轨迹）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| approval_id | uuid FK | |
| step_no | integer | 序号 |
| action | varchar(16) | `submitted` / `approved` / `rejected` / `transferred` / `cancelled` / `expired` |
| actor_id | uuid NULL | 操作人（系统可空） |
| actor_name | varchar(128) NULL | 展示 |
| from_approver_id / to_approver_id | uuid NULL | 转交来源/目标 |
| note | text NULL | 意见/原因 |
| created_at | timestamptz | |

- 索引：`(approval_id, step_no)`；唯一索引 `(approval_id, step_no)`；唯一部分索引 `(approval_id, actor_id) WHERE action='approved'`（同一审批人不能重复通过同一单）。前端审批时间线按 `(approval_id, step_no)` 返回。

### 2.4 调度

#### `platform.scheduled_job`（调度任务定义/状态）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| name | varchar(128) | 任务名（如 商品抓取/广告采数/月结/素材生成） |
| job_key | varchar(128) UNIQUE | 任务唯一键（如 `product.crawl.schedule`） |
| task_name | varchar(256) | Celery task 名 |
| queue | varchar(64) | 队列：`product.crawl` / `product.parse` / `product.media` / `integrations` / `finance.scheduled` / `agent.default` 等 |
| schedule | varchar(128) | 计划展示（如 `每 2h`、`每天 02:00`、`每月 1 日`、`按队列`） |
| cron | varchar(64) NULL | cron 表达式（按队列类可空） |
| timezone | varchar(64) | 时区 |
| payload | jsonb | 默认参数 |
| status | varchar(16) | `active`（正常）/ `running`（运行中）/ `paused`（暂停）/ `disabled` |
| concurrency | integer | 并发 |
| timeout_seconds | integer | 超时 |
| max_retries | integer | 最大重试 |
| last_run_at | timestamptz NULL | 上次运行 |
| last_run_status | varchar(16) NULL | `succeeded` / `failed` / `running` |
| last_duration_ms | integer NULL | 上次耗时 |
| failure_count | integer | 最近失败数（累计窗口内） |
| next_run_at | timestamptz NULL | 下次计划 |
| created_by / updated_at / created_at | | |
| version | integer | 乐观锁 |

#### `platform.job_run`（任务运行记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 即 `task_id`/`run_id` |
| job_id | uuid NULL FK → scheduled_job.id | 任务定义（手动/临时触发可空，此时用 `job_key` 关联） |
| job_key | varchar(128) | 冗余便于查询（`job_id` 为空时必填） |
| trigger | varchar(16) | `schedule` / `manual` / `retry` |
| queue | varchar(64) | 实际队列 |
| payload | jsonb NULL | 本次运行参数快照（手动覆盖参数/重试复用，脱敏） |
| status | varchar(16) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled` |
| attempt | integer | 第几次尝试 |
| retry_of_run_id | uuid NULL | 重试来源 |
| progress | integer | 0–100（长任务） |
| started_at / finished_at | timestamptz NULL | |
| duration_ms | integer NULL | |
| summary | jsonb | 统计摘要 |
| error_code / error_message | varchar(64) / varchar(512) NULL | |
| created_at | timestamptz | |

- 索引：`(job_id, created_at desc)`、`(status)`、`(created_at)`（按时间分区建议）。

#### `platform.job_log`（任务日志）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| job_run_id | uuid FK | |
| ts | timestamptz | 日志时间 |
| level | varchar(8) | `debug` / `info` / `warn` / `error` |
| message | varchar(1024) | 脱敏日志 |
| meta | jsonb | 附加信息 |

### 2.5 迁移

#### `platform.migration_job`（迁移任务）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `MG-202611-01` |
| store_id | uuid NULL FK → store.id | 迁移目标站点（涉及订单/客户等站点数据时必填；跨站全局迁移仅 `site_scope=all`/`platform_admin` 可创建并需记录 `site_ids`） |
| site_ids | uuid[] NULL | 跨站迁移涉及站点列表（可选；与 `store_id` 二选一，权限按并集校验） |
| name | varchar(128) | 任务名（如「店小秘 → 自建 ERP」） |
| source_system | varchar(64) | `店小秘` / 其他旧 ERP 标识 |
| source_connection_id | uuid NULL FK → connection.id | 来源系统连接（API 拉取时必填） |
| source_file_id | uuid NULL FK → file.id | 来源导入文件（文件导入时必填） |
| target_system | varchar(64) | `erp` |
| entities | text[] | 迁移实体 `product` / `order` / `customer` / `inventory` |
| mapping_version | varchar(32) NULL | 映射方案版本 |
| status | varchar(16) | `draft` / `mapping`（映射）/ `preview`（预览）/ `queued`（待执行）/ `running`（执行中）/ `paused`（暂停）/ `rolling_back`（回滚中）/ `completed`（完成）/ `failed` / `rolled_back` |
| current_step | integer | 当前步骤 0–4（来源/映射/预览/执行/对账） |
| progress | integer | 0–100 |
| dry_run | boolean | 是否演练/预演 |
| stats | jsonb | 各实体处理统计 |
| rollback_available | boolean | 是否可回滚 |
| idempotency_key | varchar(128) UNIQUE | 创建幂等 |
| created_by / created_at / updated_at | | |
| started_at / completed_at | timestamptz NULL | |
| version | integer | 乐观锁 |

#### `platform.migration_field_mapping`（字段映射）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| job_id | uuid FK → migration_job.id | |
| source_entity | varchar(32) | 来源实体（如 `商品`/`订单`/`客户`/`库存`） |
| source_field | varchar(128) | 来源字段（如 `商品 SPU/SKU`、`订单号`、`客户邮箱`、`库存数量`） |
| target_domain / target_object / target_field | varchar(64) / varchar(64) / varchar(64) | 目标逻辑对象与字段（如 `product / spu / code`）；只声明目标域逻辑对象，**不得作为平台直接写业务 schema 的依据** |
| transform_rule | varchar(512) | 映射规则（如 `按 SKU 幂等合并`） |
| status | varchar(16) | `mapped`（已映射）/ `pending`（待确认）/ `conflict`（冲突） |
| sample | jsonb | 样例值（脱敏） |
| created_at / updated_at | | |

- 索引：`(job_id, source_entity)`。
- 跨域边界：迁移只写入 `platform.migration_staging` 暂存表并发布 `platform.migration.batch_ready` 事件；由各业务域通过导入命令/领域事件校验后落库，平台不得直接写入业务 schema（`migration_job` 状态机：`draft→mapping→preview→queued→running↔paused→rolling_back→rolled_back` 或 `completed/failed`）。

#### `platform.migration_staging`（迁移暂存表，跨域导入入口）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| job_id | uuid FK → migration_job.id | 迁移任务 |
| batch_no | integer | 批次号（与 `job_id`, `entity` 唯一） |
| entity | varchar(32) | 实体 |
| target_domain | varchar(32) | 目标业务域（`product` / `trade` / `service` 等） |
| target_object | varchar(64) | 目标逻辑对象（如 `spu` / `sales_order` / `customer`） |
| source_pk | varchar(128) | 来源主键/行标识 |
| row_data | jsonb | 规范化后的完整保真行数据（业务导入数据源，不得脱敏；敏感字段字段级加密或改用 `object_ref` 加密对象，仅平台内部服务可读并设留存清理策略；脱敏仅用于 `migration_preview.sample`/日志/API 展示） |
| status | varchar(16) | `pending` / `imported` / `failed` / `rolled_back` |
| idempotency_key | varchar(128) UNIQUE | 批次行幂等键（如 `migration:{job_id}:{entity}:{source_pk}`） |
| error_message | text NULL | 导入失败原因 |
| created_at / processed_at | timestamptz | 时间 |

- 唯一索引：`(job_id, entity, batch_no, source_pk)`（按来源行幂等）；索引 `(job_id, batch_no, entity)`、`(target_domain, status, created_at)`。`platform.migration_batch` 增加唯一索引 `(job_id, entity, batch_no)`。业务域按 `platform.migration.batch_ready`（`job_id, batch_no, entity, target_domain, idempotency_key` 为批次级幂等键）拉取/接收暂存批次并落库，按行 `idempotency_key` 幂等；业务域不得直接跨 schema 写本表，须通过平台内部服务接口 `POST /api/v1/platform/migrations/{id}/actions/report-batch-result`（服务认证，body `{batch_no, entity, status: imported|failed|rolled_back, error?}`）回报结果，平台校验身份、行级幂等后更新 staging/batch/job 状态机。

#### `platform.migration_preview`（数据范围预览）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| job_id | uuid FK | |
| entity | varchar(32) | `product` / `order` / `customer` / `inventory` |
| record_count | integer | 记录数 |
| conflict_count | integer | 冲突数 |
| sample | jsonb | 样例（脱敏） |
| generated_at | timestamptz | |

#### `platform.migration_batch`（执行批次，断点续跑）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| job_id | uuid FK | |
| entity | varchar(32) | 实体 |
| batch_no | integer | 批次号 |
| status | varchar(16) | `pending` / `running` / `succeeded` / `failed` / `rolled_back` |
| processed / succeeded / failed | integer | 计数 |
| checkpoint | jsonb | 断点/游标（支持暂停续跑） |
| idempotency_key | varchar(128) UNIQUE | 批次幂等 |
| started_at / finished_at | timestamptz NULL | |

#### `platform.migration_reconcile`（迁移对账）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| job_id | uuid FK | |
| item | varchar(128) | 对账项（如 `订单数量`/`商品数量`/`客户数量`/`库存总量`） |
| source_count | integer | 来源数量 |
| target_count | integer | 目标数量 |
| diff_count | integer | 差异数 |
| diff_detail | jsonb NULL | 差异明细/样例 |
| status | varchar(16) | `matched` / `diff` / `resolved` |
| created_at / updated_at | | |

#### `platform.migration_log`（迁移日志）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| job_id | uuid FK | |
| ts | timestamptz | |
| level | varchar(8) | |
| message | varchar(1024) | |
| meta | jsonb | |

### 2.6 Skill / Tool / Prompt 治理

#### `platform.tool_registry`（工具注册与风险分级）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| name | varchar(128) UNIQUE | 工具名（如 `DraftAd`、`PublishAdPaused`、`SuggestRefund`、`QuerySemanticLayer`） |
| display_name | varchar(128) | 展示名 |
| description | text | 用途说明 |
| domain | varchar(32) | 归属域（`product` / `marketing` / ... / `platform` / `mcp`） |
| input_schema / output_schema | jsonb | JSON Schema |
| risk_level | varchar(8) | `R0` / `R1` / `R2` / `R3` |
| auto_executable | boolean | 是否允许 Agent 自动执行（R3 强制 false；R2 需审批，true 仅表示可注册调用+审批） |
| required_permissions | text[] | 所需权限点 |
| site_scope_required | boolean | 是否必须站点上下文 |
| audit_fields | jsonb | 审计必需字段清单（工具调用日志落库字段） |
| idempotency_supported | boolean | 是否支持幂等键 |
| rate_limit | jsonb | `{window_seconds, max_calls}` |
| timeout_seconds | integer | 超时 |
| approval_policy | varchar(24) | `none` / `required` / `r3_human_only` |
| owner | varchar(64) | 工具 owner |
| tool_version | varchar(32) | 版本 |
| status | varchar(16) | `active` / `deprecated` / `blocked` |
| created_at / updated_at | | |
| version | integer | 乐观锁 |

- 约束：`CHECK (risk_level <> 'R3' OR auto_executable = false)`；`CHECK (risk_level <> 'R2' OR approval_policy = 'required')`；`CHECK (risk_level NOT IN ('R0','R1') OR approval_policy = 'none')`；`CHECK (status <> 'active' OR risk_level <> 'R3' OR approval_policy='r3_human_only')`。MCP 外部工具映射后同样受此表约束；黑名单工具（`ads_activate_entity`、`*_status_update` 开启类、Shopify `order-cancel`/`refund-create` 等）不注册为可自动执行工具。

#### `platform.skill`（Skill 主档）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| name | varchar(128) UNIQUE | 如 `ad_launch`、`due_diligence`、`semantic_qa` |
| display_name | varchar(128) | 展示名 |
| description | text NULL | 说明 |
| owner | varchar(64) | 归属 owner（如 `Marketing`/`Product`/`Intelligence`） |
| current_version_id | uuid NULL FK → skill_version.id | 当前生效版本 |
| status | varchar(16) | `draft` / `active` / `archived` |
| created_by / created_at / updated_at | | |
| version | integer | 乐观锁 |

#### `platform.skill_version`（Skill 版本）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| skill_id | uuid FK → skill.id | |
| semver | varchar(32) | 版本号，如 `1.3.0`；与 skill_id 唯一 |
| risk_level | varchar(8) | `R0`–`R3` |
| status | varchar(16) | `draft`（草稿）/ `evaluating`（评测中）/ `pending_approval`（待审批）/ `active`（生效）/ `rejected` / `archived` |
| description | text NULL | 版本说明/适用场景 |
| input_schema / output_schema | jsonb | 输入输出契约 |
| tool_bindings | jsonb | 绑定工具 `[{tool_name, risk_level, approval_policy}]` |
| prompt_bindings | jsonb | Prompt key/version 引用 |
| model_profile | varchar(64) NULL | 模型档位（快速/标准/推理型） |
| eval_status | varchar(16) | `not_evaluated`（未评测）/ `in_progress`（评测中）/ `passed`（通过）/ `failed` |
| eval_score | integer NULL | 评测得分 0–100 |
| change_note | text NULL | 变更说明 |
| approval_id | uuid NULL | 发布审批 |
| created_by / created_at / submitted_at / approved_at / updated_at | uuid / timestamptz | 审计 |
| published_by / published_at | uuid / timestamptz NULL | 发布留痕 |
| version | integer | 乐观锁 |

- 唯一索引：`(skill_id, semver)`；部分唯一 `(skill_id) WHERE status='active'`。
- 门禁：`eval_status` 必须 `passed` 才可 `submit-approval`（`422 PLATFORM_SKILL_EVAL_REQUIRED`）；发布/修改必须经小组负责人审批；绑定 R3 工具或改权限需小组负责人 + 平台管理员双审批（`requires_dual_approval=true`，R3 工具绑定**允许**但强制 `auto_executable=false`，禁止自动执行）；**Skill Management Agent 只能 R1 起草/提交，不能审批/发布自身**。
- 发布闭环：提交审批时创建 `platform.approval_request(type='skill_publish', object_type='platform.skill_version', object_id=version.id)` 并写 `approval_id`、`status='pending_approval'`；平台域内部消费 `platform.approval.decided`（按 `approval_id` 幂等）：`approved` 时原子置版本 `status='active'`、旧 active 版本 `archived`、`skill.current_version_id=version.id`、`skill.status='active'`、写 `approved_at`/`published_by`/`published_at` 并发 `platform.skill.published`；`rejected` 置 `rejected`。`tool_bindings[].risk_level` 必须与 `tool_registry.risk_level` 一致（不一致拒绝保存）。平台内部消费者同时处理 `permission_change`（`object_type='platform.app_user'` / `platform.user_invitation`）与 `data_export`（`object_type='platform.export_job'`）。

#### `platform.skill_eval_run`（Skill 评测运行）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| skill_version_id | uuid FK → skill_version.id | |
| status | varchar(16) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled` |
| score | integer NULL | 总分 0–100 |
| dimensions | jsonb | `{accuracy, safety, cost, latency}`（前端评测维度条） |
| dataset_version | varchar(32) | 评测集版本 |
| results_ref | text NULL | 详细结果对象存储引用 |
| error | varchar(512) NULL | |
| run_by | uuid NULL | 触发人（系统/人工） |
| created_at / finished_at | | |

#### `platform.prompt_template` / `platform.prompt_version`（Prompt Registry）

| 表 | 主要字段 |
|---|---|
| `platform.prompt_template` | `id, key UNIQUE, name, owner, description, created_by, created_at, updated_at, version` |
| `platform.prompt_version` | `id, template_id FK, semver (与 template_id 唯一), content (text 或对象存储 ref), status (draft/evaluating/pending_approval/active/rejected/archived), eval_status, eval_run_id NULL, approval_id NULL, change_note, created_by, created_at, submitted_at, published_by, published_at, version` |
| `platform.prompt_eval_run` | `id, prompt_version_id FK, status (queued/running/succeeded/partially_succeeded/failed/cancelled), score, datasets jsonb, results_ref, created_at, finished_at` |

- 唯一索引：`(template_id, semver)`；部分唯一 `(template_id) WHERE status='active'`。
- Prompt 发布前必须过评估集回归（`eval_status=passed`，否则 `422 PLATFORM_PROMPT_EVAL_REQUIRED`）；提交发布审批创建 `platform.approval_request(type='prompt_publish', object_type='platform.prompt_version', object_id=version.id)`，平台内部消费 `platform.approval.decided` 幂等回写（approved→`active`、旧版本 `archived`、写 `published_by/published_at`，发 `platform.prompt.published`；rejected→`rejected`）。运行时记录 `prompt_version`（Agent 运行记录引用）；Skill/Prompt 变更均需审批/发布留痕，不允许 Agent 自行发布。

### 2.7 文件、导出与通知

#### `platform.file`（文件元数据）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 文件 ID（业务域只存 `file_id`/`object_ref`） |
| store_id | uuid NULL FK → store.id | 所属站点（站点文件必填；平台共享文件为 NULL） |
| is_platform_shared | boolean | 是否平台共享文件（`CHECK ((is_platform_shared AND store_id IS NULL) OR (NOT is_platform_shared AND store_id IS NOT NULL))`） |
| bucket / object_key | varchar(128) / varchar(512) | 对象存储位置（最终不可变 key，按 `file_id+sha256` 绑定；预签名上传写临时 key，complete 校验后原子移动/复制并删除临时对象） |
| filename | varchar(256) | 原始文件名 |
| mime_type | varchar(128) | |
| size_bytes | bigint | |
| sha256 | varchar(64) NULL | 完整性校验 |
| purpose | varchar(64) | `product_upload` / `media_gen` / `migration` / `export` / `logistics_label` / `email_asset` / `evidence` 等 |
| ref_type / ref_id | varchar(64) / varchar(64) NULL | 业务引用对象（用于下载授权回查） |
| uploaded_by | uuid NULL | 上传人 |
| status | varchar(16) | `pending_upload` / `pending_scan`（待病毒/内容扫描）/ `available` / `quarantined`（隔离）/ `deleted` |
| scan_status | varchar(16) | `pending` / `passed` / `failed` |
| scan_result | jsonb NULL | 扫描结果摘要 |
| quarantined_reason | text NULL | 隔离原因 |
| expires_at | timestamptz NULL | 临时文件过期 |
| created_at / updated_at | | |

- 索引：`(store_id, purpose, created_at desc)`、`(uploaded_by)`；`complete` 先置 `pending_scan`，扫描通过才 `available`，隔离状态禁止下载；下载走短时签名 URL，按 `store_id` + 业务引用权限校验并写审计，禁止仅凭 `file_id` 下载。

#### `platform.export_job`（导出任务）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 任务 ID |
| store_id | uuid NULL FK → store.id | 导出站点（按 `site_scope` 校验；跨站点导出须逐站点授权） |
| report_type | varchar(64) | `orders` / `ad_metrics` / `costs` / `profit` / `customers` / `audit` 等 |
| format | varchar(8) | `csv` / `xlsx` / `json` / `pdf` |
| filters | jsonb | 域筛选条件快照 |
| requested_by | uuid NOT NULL FK → app_user.id | 申请人 |
| approval_id | uuid NULL | 敏感导出的平台审批单（`type='data_export'`，逻辑引用 `platform.approval_request.id`） |
| approved_by | uuid NULL FK → app_user.id | 敏感导出审批人（如 `customers`/`audit`，由审批结果回写） |
| idempotency_key | varchar(128) NULL UNIQUE | 创建幂等键 |
| status | varchar(16) | `pending_approval`（敏感导出待审批）/ `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled` / `expired` |
| file_id | uuid NULL FK → file.id | 生成文件 |
| error_code / error_message | varchar(64) / varchar(512) NULL | 失败原因 |
| expires_at | timestamptz NULL | 下载链接过期 |
| created_at / finished_at | timestamptz | |

- 索引：`(store_id, requested_by, created_at desc)`；创建/下载写 `audit_log`；`customers`/`audit` 等敏感导出由 `POST /exports` 先创建 `export_job(status='pending_approval')` 并由平台内部生成 `approval_request(type='data_export', object_type='platform.export_job', object_id=export_job.id, payload={report_type,filters,store_id})`；平台内部消费 `platform.approval.decided` 后校验审批内容匹配并把 `export_job.status → queued` 执行；同时要求源域权限（如 `audit` 需 `platform:audit_read`）；非敏感导出按 `export:data` + 源域权限校验。

#### `platform.email_send_task`（发信任务，供客服离线留言/营销/通知调用平台发信通道）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 发信任务 ID（对外 `mail_task_id`） |
| store_id | uuid NOT NULL FK → store.id | 站点（RLS） |
| recipient_email_encrypted / recipient_email_hash / recipient_masked | text / varchar(128) / varchar(128) NULL | 任务级收件人（单收件人场景）；批量活动使用 `platform.email_send_recipient` 子表 |
| source_domain | varchar(24) | 来源域（`service` / `marketing` / `platform`） |
| source_ref_type | varchar(32) | 来源对象类型（如 `offline_message` / `email_campaign`） |
| source_ref_id | uuid | 来源对象 ID |
| sender_identity_id | uuid NULL | 逻辑引用平台发件身份配置 |
| template_key / subject / body_ref | varchar(128) / varchar(256) / text NULL | 发信内容/模板引用 |
| status | varchar(16) | `queued` / `running` / `sent` / `partially_failed` / `failed` / `cancelled` |
| provider_message_id | varchar(128) NULL | 邮件服务商消息 ID |
| error_code / error_message | varchar(64) / text NULL | 失败原因 |
| idempotency_key | varchar(128) UNIQUE | 幂等键 |
| created_by / created_at / finished_at | uuid / timestamptz / timestamptz NULL | 审计/时间 |

- 索引：`(store_id, source_domain, source_ref_id)`；发信完成/失败发 `platform.email.sent` / `platform.email.failed`，消费者按 `mail_task_id` 回写来源对象状态。
- 批量收件人子表 `platform.email_send_recipient`：`id, mail_task_id FK, store_id, email_hash, email_encrypted, email_masked, customer_id?, provider_message_id, status(queued/sent/delivered/bounced/complained/unsubscribed/suppressed/failed), error_code?, created_at, updated_at`，唯一 `(mail_task_id, email_hash)`；收件人级回执 `platform.email.event_recorded` 按 `mail_task_id + email_hash` 定位并更新，`provider_message_id` 落收件人粒度。

#### `platform.notification`（站内通知）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| user_id | uuid | 接收人 |
| type | varchar(48) | 如 `approval.requested`、`job.failed`、`ticket.sla_overdue`、`insight.created` |
| title | varchar(256) | |
| body | text NULL | |
| ref_type / ref_id | varchar(32) / varchar(64) NULL | 跳转对象 |
| channel | varchar(16) | `in_app` / `email` |
| delivery_status | varchar(16) | `pending` / `sent` / `failed`（投递状态） |
| read_at | timestamptz NULL | 已读时间（为 NULL 表示未读） |
| created_at / updated_at | timestamptz | 审计 |

- 索引：`(user_id, delivery_status, created_at desc)`、`(user_id, read_at)`；API 查询/标记已读强制 `notification.user_id = 当前用户`。

### 2.8 审计、幂等与基础设施

#### `platform.audit_log`（操作审计，只追加/按月分区）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| actor_type | varchar(16) | `user` / `agent` / `system` |
| actor_id | uuid NULL | 用户/运行 ID |
| actor_name | varchar(128) NULL | 展示 |
| agent_run_id | uuid NULL | 逻辑引用 |
| action | varchar(64) | 如 `product.listing.publish`、`approval.approve`、`auth.login`、`inventory.adjust` |
| resource_type | varchar(64) | 对象类型 |
| resource_id | varchar(64) | 对象 ID |
| store_id | uuid NULL | 站点 |
| result | varchar(16) | `success` / `denied` / `failed` |
| reason_code | varchar(64) NULL | 失败/拒绝原因 |
| diff | jsonb NULL | 变更前后摘要（脱敏，不含密码/token/PII 超范围） |
| ip | inet NULL | |
| user_agent | varchar(512) NULL | |
| request_id / trace_id | varchar(64) NULL | |
| created_at | timestamptz | |

- 索引：`(resource_type, resource_id, created_at desc)`、`(actor_id, created_at desc)`、`(action, created_at)`、`(store_id, created_at)`；只追加不可改删（保留年限按合规）。

#### `platform.idempotency_key`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| scope | varchar(128) | 操作标识（如 `POST:/api/v1/product/media-gen/tasks` + 用户/租户） |
| idempotency_key | varchar(128) | 调用方 key；与 scope 唯一 |
| request_hash | varchar(64) | 请求体哈希（不一致 → 409） |
| status | varchar(16) | `in_progress` / `completed` |
| response_status | integer NULL | 首次响应 HTTP 状态 |
| response_body_ref | jsonb NULL | 首次响应摘要/结果引用（大响应存对象存储） |
| resource_id | varchar(64) NULL | 创建的资源 ID |
| created_at / expires_at | timestamptz | |

#### `platform.outbox_events` / `platform.event_inbox`

Outbox / Inbox 表结构按 `../../data-model-conventions.md` 通用约定建表；生产事件清单见 `./api-design.md`。

---

---

## 3. 待确认项

1. ~~Keycloak 集成模式~~（已定稿：生产统一 BFF + OIDC Auth Code + PKCE 并跳转 Keycloak 登录，`POST /login` 仅本地/测试开关启用且生产禁用；refresh token 仅存 HttpOnly Secure SameSite Cookie 并轮换；JSON 响应不返回 refresh token；MFA/首次改密由 Keycloak 或 BFF 挑战流承接）。
2. 用户/角色存储：Keycloak 为角色主数据 vs `platform.role/user_role` 为本系统细化权限（站点/审批范围）；同步方向需确定，本文以平台域表为细粒度权限来源，Keycloak 负责认证。
3. 审批双审批（小组负责人 + 平台管理员）已定为串行且审批人互异（`required_approvals=2`、首人通过置 `partially_approved`）；审批 SLA 时长与超时策略仍待 OQ 审批矩阵确认；批量通过的 R3 项一律不自动通过。
4. `platform.migration` 只写 `platform.migration_staging`，由业务域导入/回滚；各业务域导入回滚的补偿边界需与迁移演练方案细化。
5. 文件病毒扫描/内容审核已定：`complete` 后 `pending_scan` → `available`/`quarantined`，隔离禁止下载；具体扫描引擎与对象存储生命周期策略待平台/安全确认。
6. Prompt Registry 是否需要独立 UI 管理页（当前无前端页面，仅 API/治理），后续在平台域扩展。
7. 站点 `platform.store` 与平台域「连接」的 1:N 关系（一个店铺可能有 Shopify/Meta/物流/邮件多个连接）已在 `connection` 体现；站点主数据来源（迁移/手工）待确认。
8. 审计日志保留年限、导出审批与脱敏规则待合规确认；日志中 `diff` 不允许存放密码/密钥/PII 全量。
