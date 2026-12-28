# 营销域（Marketing）数据表设计

> 位置：`spec/domains/marketing/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F6–F8）、`../../domain-module-design.md`（4.2）、`../../agent-design.md`（5.2 Marketing Agent 子图、6 Tool Gateway）、`../../ui-draft/page-designs.md`（3.3 营销域）、`../../data-model-conventions.md`、`./api-design.md`
> 前端页面：`frontend/src/pages/marketing.tsx`
> 说明：本文定义 marketing 域 `marketing` schema 的数据表、字段类型、索引约束与数据归属；API 接口、JSON 请求/响应格式、错误码与事件见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。

---

## 1. 域边界与页面映射

- schema：`marketing`
- 子模块：广告（`ads`）、复盘参考库（`review`）、邮件营销（`email`）。
- 只读引用：商品域 SPU/详情页/已入库素材（`spu_id`、`asset_id` 逻辑引用）；平台域店铺/连接/广告账户凭证/SecretRef、文件、审批、发信通道/发件身份/域名认证；客服域客户主数据（只读客户 ID 列表用于人群/发送）。
- 不负责：凭证存储（platform.secret_ref）、广告账户 OAuth（platform.connection）、客户主数据（service.customer）、发信执行（平台域发信适配器/MCP）。
- 权限点建议：`marketing:read`、`marketing:write`、`marketing:ad_publish`、`marketing:email_send`、`marketing:review_sync`、`marketing:suppression_manage`、`marketing:template_global`。

| 页面路由 | 页面 | 对应 API 资源 |
|---|---|---|
| `/marketing-ads` | 广告 | `/ad-drafts`、`/ad-publications` |
| `/marketing-review` | 复盘参考库 | `/review/metrics`、`/review/insights`、`/review/references` |
| `/marketing-email` | 邮件营销 | `/email-campaigns`、`/email-templates`、`/email-suppressions` |

---

---

## 2. 数据表（schema `marketing`）

### 2.1 `marketing.ad_account_ref`（广告账户引用缓存）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 站点/店铺 |
| platform | varchar(16) | `meta` / `tiktok` / `google` |
| external_account_id | varchar(128) | 平台广告账户 ID |
| account_name | varchar(256) | 账户名 |
| connection_id | uuid | 逻辑引用 `platform.connection.id`（凭证在平台域） |
| currency | char(3) | 账户币种，默认 USD |
| timezone | varchar(64) | 账户时区（小时维度归因用） |
| status | varchar(16) | `active` / `error` / `disabled` |
| last_synced_at | timestamptz NULL | 最近同步 |
| created_at / updated_at | timestamptz | |

- 唯一索引：`(store_id, platform, external_account_id)`、`(store_id, platform, id)`（供草稿/发布记录校验站点与平台一致）。

### 2.2 `marketing.ad_draft`（广告草稿）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `AD-88` |
| store_id | uuid NOT NULL | 站点 |
| spu_id | uuid | 逻辑引用 `product.spu.id` |
| product_snapshot | jsonb | 商品名称/卖点/主图快照（生成时） |
| platform | varchar(16) | `meta` / `tiktok` / `google` |
| ad_account_id | uuid FK → ad_account_ref.id | 广告账户 |
| objective | varchar(24) | `conversion`（转化）/ `traffic`（流量）/ `engagement`（互动） |
| budget_amount | numeric(18,2) | 日预算（展示预算） |
| budget_currency | char(3) | 默认 USD |
| budget_type | varchar(16) | `daily`（默认）/ `lifetime` |
| targeting | jsonb | 受众配置 |
| targeting_summary | varchar(256) | 受众展示文本（如 US · 25–44 · 家居兴趣） |
| campaign_name | varchar(256) | 广告系列名 |
| adset_name | varchar(256) | 广告组名 |
| ad_name | varchar(256) | 广告名 |
| ad_dimension | varchar(64) NULL | 层级/版位，如 `feed_single_image` / `carousel` / `video_15s` |
| region_codes | text[] | 投放地域，如 `["US","CA","UK"]` |
| schedule_hours | smallint[] | 投放时段（0–23） |
| landing_page_url | text | 落地页 |
| status | varchar(24) | `draft`（草稿）/ `compliance_needs_review`（合规待人工确认）/ `pending_approval`（待审批）/ `approved`（审批通过待发布）/ `publishing`（发布中）/ `published_paused`（已暂停态发布）/ `publish_failed`（发布失败）/ `rejected`（审批拒绝）/ `archived` |
| manual_compliance_confirmed | boolean | 人工合规确认勾选（默认 false） |
| manual_confirmed_by / manual_confirmed_at | uuid / timestamptz NULL | 人工确认留痕 |
| manual_confirm_note | text NULL | 人工合规确认备注 |
| latest_compliance_check_id | uuid NULL FK → compliance_check.id | 最近合规检查（必须对应当前 current creative 版本） |
| copied_from_review | jsonb NULL | 复盘复制来源摘要 `{reference_ids, source_count, regions, hours, weighted_roas, creatives, copied_at}` |
| content_revision | integer | 内容版本（仅在文案/素材/受众/预算/落地页变更时递增；与乐观锁 `version` 独立） |
| approval_id | uuid NULL | 逻辑引用 `platform.approval_request.id`（当前有效审批单） |
| submitted_content_revision | integer NULL | 提交审批时的 `content_revision` 快照 |
| submitted_creative_id | uuid NULL | 提交审批时的当前 `ad_creative.id` 快照 |
| approved_content_revision | integer NULL | 审批通过时的内容版本（必须等于 `submitted_content_revision`，发布前校验） |
| approved_creative_id | uuid NULL | 审批通过时绑定的 `ad_creative.id`（必须等于 `submitted_creative_id`，发布前校验） |
| agent_run_id | uuid NULL | 逻辑引用 Agent 运行 |
| created_by / updated_by | uuid | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 索引：`(store_id, status, updated_at desc)`、`(platform, ad_account_id)`、`(spu_id)`。
- 提交审批门禁：`manual_compliance_confirmed=true`、最新合规检查无 `failed` 项且 `latest_compliance_check_id` 指向当前 `is_current` 的 `ad_creative` 同版本检查（`target_revision=creative.revision`）；否则 `422 MARKETING_COMPLIANCE_CONFIRM_REQUIRED` / `MARKETING_COMPLIANCE_FAILED`。
- 任何编辑（`PATCH /ad-drafts/{id}`、`generate-copy`、`copy-to-draft` 更新已有草稿、切换素材/受众/预算）都会 `content_revision+1` 并重置：`status='draft'`、`manual_compliance_confirmed=false`、`manual_confirmed_*=NULL`、`latest_compliance_check_id=NULL`、`approval_id=NULL`、`submitted_content_revision=NULL`、`submitted_creative_id=NULL`、`approved_content_revision=NULL`、`approved_creative_id=NULL`，并作废旧平台审批单（仅当审批仍 `pending/partially_approved` 时调用平台取消）；重新走合规检查与审批。乐观锁 `version` 每次行更新照常 +1，不参与审批基线比较。
- 审批事件消费：仅当 `event.approval_id = 草稿当前 approval_id`、草稿 `status='pending_approval'`、当前 `content_revision = submitted_content_revision` 且当前 creative `id = submitted_creative_id` 时才处理；不匹配则忽略并告警（`409 MARKETING_APPROVAL_STALE` 场景）。`approved_content_revision`/`approved_creative_id` 只能由审批通过时的 `submitted_*` 快照回填，不能取当前最新值。
- 消费 `platform.approval.cancelled`/`platform.approval.expired`（按 `approval_id` 幂等）：清空 `approval_id`/`submitted_*`/`approved_*` 并置 `status='draft'`，写时间线。
- 发布门禁：审批通过后 `publish` 必须校验当前 `content_revision=approved_content_revision` 且当前 creative `id=approved_creative_id`，不一致返回 `409 MARKETING_APPROVAL_STALE`。
- **状态机**：`draft → compliance_needs_review → pending_approval → approved → publishing → published_paused`；`publish_failed` 可重试；`rejected` 可编辑回到 `draft`；开启广告不由本域提供任何接口。

### 2.3 `marketing.ad_creative`（平台文案/素材版本）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| draft_id | uuid FK → ad_draft.id | 草稿 |
| store_id | uuid NOT NULL | 站点（冗余用于 RLS/索引） |
| platform | varchar(16) | 平台 |
| revision | integer | 文案组合版本，从 1 递增 |
| is_current | boolean | 当前使用版本 |
| headline | varchar(256) | 标题 |
| primary_text | text | 正文 |
| cta | varchar(64) | CTA（如 `立即选购`/`SHOP_NOW`） |
| asset_ids | uuid[] | 逻辑引用 `product.asset.id`（只读引用已入库素材） |
| landing_page_url | text | 落地页快照 |
| generated_by_ai | boolean | 是否 AI 生成 |
| ai_meta | jsonb NULL | `{model_version,prompt_version,confidence,evidence,agent_run_id}` |
| status | varchar(16) | `draft` / `current` / `superseded` / `rejected` |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 唯一索引：`(draft_id, platform, revision)`、部分唯一 `(draft_id) WHERE is_current`。
- 素材只能引用 `product.asset.status='active'` 且 `compliance_status='passed'`；违规素材返回 `422 MARKETING_CREATIVE_ASSET_INVALID`。
- 不可变版本：`PATCH /ad-drafts/{id}` 或 `generate-copy` 修改文案/素材时必须新建 `ad_creative` 并递增 `revision`，旧 revision 不可原地修改（仅置 `superseded`）；已审批发布的 `publication.creative_id` 指向固定 revision。

### 2.4 `marketing.compliance_check`（合规检查）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 站点（冗余用于 RLS/索引） |
| target_type | varchar(24) | `ad_creative` / `email_campaign` / `content` |
| target_id | uuid | 对象 ID |
| target_revision | integer NULL | 被检查对象业务版本（creative `revision` 等） |
| rules_version | varchar(32) | 规则版本，如 `ad_policy@1.2` |
| status | varchar(16) | `passed` / `needs_review` / `failed` |
| checks | jsonb | `[{category:"policy"|"banned_words"|"asset_copyright"|"landing_page"|"trademark", status:"passed"|"needs_review"|"failed", label, message, evidence?}]` |
| checked_at | timestamptz | 检查时间 |
| created_by / created_at | uuid / timestamptz | 审计 |

- 索引：`(store_id, target_type, target_id, checked_at desc)`。人工勾选合规确认后仍保留 `needs_review` 项展示，`failed` 项阻止提交审批；草稿必须引用与当前 creative 版本一致的检查。

### 2.5 `marketing.ad_draft_review_ref`（草稿引用的复盘配置）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| draft_id | uuid FK → ad_draft.id | 草稿 |
| store_id | uuid NOT NULL | 站点（冗余用于 RLS/索引） |
| source_type | varchar(24) | `filter_copy`（筛选复制）/ `single_row`（单条复制）/ `insight`（洞察复制） |
| source_reference_ids | uuid[] | 关联 `ad_review_entry.id` |
| source_count | integer | 来源记录条数 |
| config_snapshot | jsonb | `{regions, hours, campaigns, adsets, ads, creatives, products, weighted_roas, filter}` |
| created_by / created_at | uuid / timestamptz | 审计 |

### 2.6 `marketing.ad_publication`（广告发布记录，暂停态）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| draft_id | uuid FK → ad_draft.id | 广告草稿 |
| creative_id | uuid FK → ad_creative.id | 发布的文案/素材版本 |
| store_id | uuid NOT NULL | 站点 |
| platform | varchar(16) | 平台 |
| ad_account_id | uuid FK → ad_account_ref.id | 广告账户 |
| status | varchar(24) | `queued` / `publishing` / `published_paused`（已发布且暂停）/ `failed` / `cancelled` |
| approval_id | uuid NULL | 逻辑引用平台审批 |
| idempotency_key | varchar(128) UNIQUE | 发布幂等键（重复请求不重复创建广告） |
| paused_state_verified | boolean | 回读校验平台状态为 PAUSED |
| external_campaign_id / external_adset_id / external_ad_id | varchar(128) NULL | 平台返回 ID |
| external_preview_url | text NULL | 广告预览链接 |
| platform_admin_url | text NULL | 平台后台链接（「复制平台后台链接」） |
| mcp_call_id | uuid NULL | 逻辑引用 `agent.tool_call.id` 或 Tool Gateway 调用记录 |
| agent_run_id | uuid NULL | 逻辑引用 |
| failure_code / failure_message | varchar(64) / text NULL | 失败原因 |
| published_at | timestamptz NULL | 暂停态发布成功时间 |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 唯一索引：`(draft_id, creative_id) WHERE status IN ('queued','publishing','published_paused')` 防重复创建（避免 `status` 参与唯一键导致并发重复）；`(idempotency_key)`。失败重试复用同一 publication 或串行锁内新建，已有外部 ID 时禁止重复创建。
- 约束：本域不存在任何 `activate`/`enable`/`unpause`/`update_budget` 接口或状态；若平台回读不是 `PAUSED`，置 `failed`、`paused_state_verified=false`，触发告警与人工处理，不得自动重试为开启。

### 2.7 `marketing.ad_publication_attempt`（发布/回读尝试记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| publication_id | uuid FK → ad_publication.id | |
| store_id | uuid NOT NULL | 站点（冗余用于 RLS/索引） |
| attempt_no | integer | 第几次尝试（唯一：`(publication_id, attempt_no)`） |
| idempotency_key | varchar(128) UNIQUE | 单次尝试幂等键 |
| action | varchar(16) | `create_paused` / `verify_paused` / `retry` |
| status | varchar(16) | `running` / `succeeded` / `failed` |
| request_summary | jsonb | 脱敏请求摘要（不存密钥/完整 token） |
| response_summary | jsonb | 平台响应摘要（ID/状态/告警） |
| tool_call_id | uuid NULL | 逻辑引用 Tool Gateway |
| duration_ms | integer | 耗时 |
| error_code / error_message | varchar(64) / text NULL | |
| created_by / created_at | uuid / timestamptz | 审计 |

### 2.8 `marketing.ad_metric_sync_run`（广告数据采集批次）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NULL | 站点（`NULL` 仅平台管理员执行全量采集，站点角色不可见） |
| platform | varchar(16) | 平台 |
| ad_account_id | uuid NULL FK → ad_account_ref.id | 账户 |
| date_from / date_to | date | 数据范围 |
| granularity | varchar(16) | `hourly` / `daily`（本批次产出粒度） |
| caliber_version | varchar(64) | 指标口径版本（如 `ad_metrics@v1.1`） |
| status | varchar(16) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled` |
| rows_upserted | integer | 写入/更新行数 |
| error_code / error_message | varchar(64) / text NULL | |
| raw_payload_ref | text NULL | 原始响应对象存储引用（可重放） |
| triggered_by | varchar(16) | `schedule` / `manual` / `api` |
| started_at / finished_at | timestamptz NULL | |
| created_by / created_at | uuid / timestamptz | 审计 |

- 唯一部分索引：`(COALESCE(store_id,'00000000-0000-0000-0000-000000000000'::uuid), platform, COALESCE(ad_account_id,'00000000-0000-0000-0000-000000000000'::uuid)) WHERE status IN ('queued','running')`，数据库层保证同一账户/站点同时只有一个排队或运行批次（`409 MARKETING_METRIC_SYNC_RUNNING`）；省略 `ad_account_id` 或 `store_id` 的请求由服务端拆分为具体账户批次，不得生成混合 NULL 批次。

### 2.9 `marketing.ad_metric_fact`（广告历史表现事实表）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | 便于分区/追加 |
| store_id | uuid NOT NULL | 站点 |
| platform | varchar(16) | 平台 |
| ad_account_id | uuid NULL FK → ad_account_ref.id | 账户 |
| stat_date | date | 统计日期 |
| stat_hour | smallint NULL | 小时 0–23（小时维度；按天汇总可为 null） |
| region_code | varchar(16) NULL | 平台回传国家/地区（如 US/CA） |
| campaign_id / campaign_name | varchar(128) / varchar(256) | 广告系列 |
| adset_id / adset_name | varchar(128) / varchar(256) | 广告组 |
| ad_id / ad_name | varchar(128) / varchar(256) | 广告 |
| ad_dimension | varchar(64) NULL | 广告维度/版位（信息流单图/轮播/视频 15s 等） |
| creative_asset_id | uuid NULL | 逻辑引用 `product.asset.id` |
| creative_name | varchar(256) NULL | 素材展示名 |
| spu_id | uuid NULL | 逻辑引用 `product.spu.id` |
| product_name | varchar(256) NULL | 商品维度展示名 |
| spend_amount | numeric(18,2) | 花费 |
| revenue_amount | numeric(18,2) | 归因销售额（用于 ROAS） |
| impressions | bigint | 曝光 |
| clicks | bigint | 点击 |
| conversions | integer | 转化 |
| ctr | numeric(9,6) | 点击率（clicks/NULLIF(impressions,0)，零分母为 NULL） |
| roas | numeric(9,6) | 归因销售额/NULLIF(花费,0) |
| currency | char(3) NOT NULL | 默认 USD |
| attribution_window | varchar(16) | 归因窗口，如 `7d_click_1d_view` |
| granularity | varchar(16) | `hourly` / `daily`（同一批次只产出一种粒度） |
| is_complete | boolean | 数据是否完整（缺字段/延迟标记） |
| collected_at | timestamptz | 采集时间 |
| source_run_id | uuid FK → ad_metric_sync_run.id | 批次 |
| unique_key | varchar(128) UNIQUE | 幂等键：`sha256(store_id|platform|COALESCE(ad_account_id,'')|stat_date|COALESCE(stat_hour,-1)|COALESCE(region_code,'')|COALESCE(campaign_id,'')|COALESCE(adset_id,'')|COALESCE(ad_id,'')|COALESCE(creative_asset_id,'')|COALESCE(spu_id,'')|granularity|attribution_window|currency)` |

- 唯一索引：`UNIQUE NULLS NOT DISTINCT (store_id, platform, ad_account_id, stat_date, stat_hour, region_code, campaign_id, adset_id, ad_id, creative_asset_id, spu_id, granularity, attribution_window, currency)`；索引 `(store_id, granularity, stat_date)`、`(spu_id)`、`(creative_asset_id)`。
- 说明：广告数据规模化优先平台 API 适配器；原始数据留存供重放（`raw_payload_ref`）；缺失数据 `is_complete=false`，复盘结论标注样本量与数据范围。聚合查询必须按 `granularity` 过滤，禁止混用小时/日级行重复汇总。

### 2.10 `marketing.ad_insight`（AI 复盘洞察）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 站点 |
| title | varchar(256) | 洞察标题 |
| scope | jsonb | 筛选条件/分析范围（平台/地域/时段/商品等） |
| period_start / period_end | date | 数据时间范围 |
| sample_size | integer | 样本量（记录数/天数） |
| metrics_summary | jsonb | `{spend, impressions, clicks, ctr, conversions, weighted_roas, best_region, risk_region, peak_hours, low_hours}` |
| conclusion | text | 结论/建议（只读建议） |
| evidence | jsonb | 依据（数据范围/样本量/引用记录） |
| confidence | numeric(9,6) | 置信度（0–1，API 字符串小数） |
| model_version / prompt_version | varchar(64) | 模型/Prompt 版本 |
| agent_run_id | uuid NULL | 逻辑引用 |
| status | varchar(16) | `active` / `archived` |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 索引：`(store_id, period_start, period_end)`、`(store_id, created_at desc)`。
- 归档动作：`POST /review/insights/{id}/actions/archive`。

- **不自动执行**任何投放调整；所有建议只读，人工参考后自行发起广告草稿/审批。

### 2.11 `marketing.ad_review_entry`（复盘参考库条目）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 站点 |
| title | varchar(256) | 条目名 |
| source_type | varchar(24) | `filter_copy`（筛选结果保存）/ `single_row`（单条复制）/ `insight`（洞察保存） |
| insight_id | uuid NULL FK → ad_insight.id | 来源洞察 |
| sample_row_keys | jsonb NULL | 单条/抽样记录键（`source_type='single_row'` 时） |
| filters | jsonb | 筛选条件快照 |
| copy_config | jsonb | 可复制到广告草稿的配置：`{regions, hours, campaigns, adsets, ads, creatives, products}` |
| metrics_summary | jsonb | 汇总指标（花费/曝光/CTR/转化/加权 ROAS） |
| sample_size | integer | 样本量 |
| data_range | jsonb | `{start,end,updated_at,attribution_window,caliber}` |
| note | text NULL | 备注 |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| status | varchar(16) | `active` / `archived` |
| version | integer | 乐观锁 |

- 索引：`(store_id, status, created_at desc)`；归档动作 `POST /review/references/{id}/actions/archive`。

### 2.12 `marketing.email_template`（邮件模板）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NULL | 站点级模板，可空（通用） |
| name | varchar(128) | 模板名 |
| subject_template | varchar(256) | 主题模板 |
| body_template | text | HTML/模板正文 |
| variables | jsonb | 变量定义/示例 |
| status | varchar(16) | `active` / `archived` |
| revision | integer | 版本 |
| created_by / updated_by | uuid | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

### 2.13 `marketing.email_campaign`（邮件活动）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `EM-001` |
| store_id | uuid NOT NULL | 店铺/站点 |
| name | varchar(256) | 活动名（如「黑五预热」） |
| subject | varchar(256) | 主题 |
| template_id | uuid NULL FK → email_template.id | 模板 |
| body_override | text NULL | 活动级正文覆盖（模板变量渲染前） |
| audience_definition | jsonb | 人群筛选定义（只读客户主数据/下单条件等） |
| audience_count | integer NULL | 预估/快照人群人数 |
| sender_identity | jsonb | 发件身份快照 `{store_id, from_name, from_email, domain, spf, dkim, dmarc, verified}`（配置主数据在平台域，本域存快照用于发送前检查） |
| sender_identity_id | uuid NULL | 逻辑引用平台发件身份配置 |
| status | varchar(24) | `draft`（草稿）/ `checks_failed`（发送前检查未通过）/ `pending_approval`（待审批）/ `approved`（审批通过待发送）/ `rejected`（审批拒绝）/ `sending`（发送中）/ `sent`（已发送）/ `partially_failed` / `failed` / `cancelled` |
| scheduled_at | timestamptz NULL | 计划发送 |
| content_revision | integer | 内容版本（仅在主题/正文/模板/受众/发件身份变更时递增；与乐观锁 `version` 独立） |
| approval_id | uuid NULL | 逻辑引用平台审批（当前有效审批单） |
| mail_task_id | uuid NULL | 平台发信任务引用（创建 send-task 后回写，用于回执关联） |
| submitted_content_revision | integer NULL | 提交审批时的 `content_revision` 快照 |
| submitted_template_revision | integer NULL | 提交审批时的模板 `revision` 快照（无模板可空） |
| approved_content_revision | integer NULL | 审批通过时的内容版本（必须等于 `submitted_content_revision`，发信前校验） |
| approved_template_revision | integer NULL | 审批通过时绑定的模板版本（必须等于 `submitted_template_revision`，发信前校验） |
| cancel_reason | text NULL | 取消原因 |
| cancelled_by / cancelled_at | uuid / timestamptz NULL | 取消留痕 |
| latest_send_check_id | uuid NULL FK → email_send_check.id | 最近检查 |
| stats | jsonb | `{delivered_rate, bounce_rate, complaint_rate, unsubscribe_rate, sent_count, delivered_count, bounced_count, complained_count, unsubscribed_count}` |
| started_at / completed_at | timestamptz NULL | |
| created_by / updated_by | uuid | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 索引：`(store_id, status, scheduled_at desc)`。
- **状态机**：`draft → (check) → checks_failed|draft → pending_approval → approved|rejected → sending → sent|partially_failed|failed`；`rejected` 可编辑回 `draft`；`cancelled` 仅允许 `draft/checks_failed/pending_approval/approved/rejected`（不含 `sending/sent/partially_failed/failed`）；`PATCH` 仅允许 `draft/checks_failed/rejected`，编辑后 `content_revision+1` 并重置 `status=draft`、`approval_id=NULL`、`submitted_content_revision=NULL`、`approved_content_revision=NULL`、`latest_send_check_id=NULL`。取消/编辑时：仅当平台审批单仍为 `pending/partially_approved` 时调用 `POST /api/v1/platform/approvals/{id}/actions/cancel`；审批已 `approved/rejected`（平台不可取消）时只本地清空 `approval_id`/`approved_content_revision`（发送门禁校验活动状态，不会误发）。
- 审批事件消费：仅当 `event.approval_id = 当前 approval_id`、`status='pending_approval'` 且 `content_revision = submitted_content_revision` 时处理；`approved_content_revision`/`approved_template_revision` 由 `submitted_*` 回填；`reject` 置活动 `rejected` 并清空 `approval_id`；不匹配则忽略并告警。消费 `platform.approval.cancelled`/`expired` 时清空绑定并回 `draft`。
- 发送门禁：动态校验 `latest_send_check.passed = true`（非审批检查全部通过）且 `status='approved'` 且 `approval_id` 有效且 `content_revision = approved_content_revision` 且模板当前 `revision = approved_template_revision`（`latest_send_check.ready_to_send` 仅为检查时快照，不单独作为永久门禁；模板被修改导致 revision 变化时返回 `409 MARKETING_EMAIL_APPROVAL_STALE`）；发件身份未认证 → 阻止；命中退订/抑制名单自动排除；超限频排队/拒绝；审批通过后才由平台域发信（`MARKETING_EMAIL_APPROVAL_REQUIRED`）；`send` 校验 `content_revision=approved_content_revision`，不一致返回 `409 MARKETING_EMAIL_APPROVAL_STALE`。
- 模板变更：`PATCH /email-templates/{id}` 使 `revision+1`（旧 revision 不可变），同事务将引用该模板的 `pending_approval/approved/rejected` 活动置 `draft`、清空 `submitted_*/approved_*`/`approval_id`/`latest_send_check_id` 并尽力取消待审批平台单，随后需重新检查并提交审批；审批消费时若当前模板 revision 不等于 `submitted_template_revision`，忽略审批结果并告警。

### 2.14 `marketing.email_send_check`（发送前检查）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| campaign_id | uuid FK → email_campaign.id | 活动 |
| store_id | uuid NOT NULL | 站点（冗余用于 RLS/索引） |
| rules_version | varchar(32) | 检查规则版本 |
| target_campaign_version | integer | 被检查活动的 `version` |
| template_revision | integer NULL | 被检查模板的 `revision`（无模板可空） |
| passed | boolean | 非审批检查项是否全部通过（不含 `approval` 项） |
| ready_to_send | boolean | 检查时快照 `passed && approval`（仅展示；发信门禁动态校验 `passed && campaign.approved && version 匹配 && 模板 revision 匹配`） |
| results | jsonb | `[{check:"domain_auth"|"unsubscribe_suppression"|"rate_limit"|"template"|"approval", status:"passed"|"warning"|"failed"|"pending", detail, checked_at}]` |
| checked_at | timestamptz | |
| created_by / created_at | uuid / timestamptz | 审计 |

- 索引：`(store_id, campaign_id, checked_at desc)`。

### 2.15 `marketing.email_send_record`（收件人发送记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| campaign_id | uuid FK → email_campaign.id | 活动 |
| mail_task_id | uuid NULL | 平台发信任务引用（与 `email_campaign.mail_task_id` 一致，用于 `event_recorded` 按 `mail_task_id+email_hash` 匹配） |
| store_id | uuid NOT NULL | 站点（冗余用于 RLS/索引） |
| customer_id | uuid NULL | 逻辑引用 `service.customer.id` |
| email_hash | varchar(128) | 邮箱 HMAC-SHA256（pepper 存 `platform.secret_ref`，不可逆、防字典枚举） |
| email_encrypted | text NULL | 加密邮箱（KMS/SecretRef 加密，按发信需要临时解密；不返回 API） |
| email_masked | varchar(128) NULL | 脱敏邮箱（展示用，如 `w***@example.com`） |
| status | varchar(16) | `queued` / `sent` / `delivered` / `bounced` / `complained` / `unsubscribed` / `suppressed` / `failed` |
| provider_message_id | varchar(128) NULL | 邮件服务商消息 ID |
| sent_at / delivered_at | timestamptz NULL | |
| error_code / error_message | varchar(64) / text NULL | |
| unique_key | varchar(128) UNIQUE | `campaign_id + email_hash` 幂等 |
| created_by / created_at | uuid / timestamptz | 审计 |
| updated_at | timestamptz | 审计 |

- 索引：`(store_id, campaign_id, status, created_at desc)`、`(mail_task_id, email_hash)`；API 列表/导出只返回 `email_masked`/`email_hash`，永不返回 `email_encrypted`。平台 `event_recorded` 按 `mail_task_id + email_hash` 定位本表；`sent/failed` 按 `mail_task_id` 更新 `email_campaign`。

### 2.16 `marketing.email_send_event`（发送事件流水）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| send_record_id | bigint FK → email_send_record.id | |
| store_id | uuid NOT NULL | 站点（冗余用于 RLS/索引） |
| event_type | varchar(24) | `queued` / `sent` / `delivered` / `bounced` / `complained` / `unsubscribed` / `rejected` |
| occurred_at | timestamptz | |
| payload | jsonb | 服务商回调摘要（脱敏） |
| created_at | timestamptz | 只追加 |

### 2.17 `marketing.email_suppression`（退订/抑制名单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 按店铺维护 |
| email_hash | varchar(128) | 邮箱 HMAC-SHA256（去重/匹配） |
| email_encrypted | text NULL | 加密邮箱（按需最小化解密，不返回 API） |
| email_masked | varchar(128) NULL | 脱敏邮箱展示（如 `w***@example.com`） |
| reason | varchar(24) | `unsubscribe` / `bounce` / `complaint` / `manual` |
| source_campaign_id | uuid NULL FK → email_campaign.id | 来源活动 |
| note | text NULL | 手动加入/撤销备注 |
| status | varchar(16) | `active` / `revoked` |
| created_by / created_at | uuid / timestamptz | 审计 |
| revoked_by / revoked_at | uuid / timestamptz NULL | 撤销留痕 |
| revoked_reason | text NULL | 撤销原因 |

- 唯一索引：`(store_id, email_hash) WHERE status='active'`；发信前按此表排除；退信/投诉回调更新此表并写事件。撤销动作：`POST /email-suppressions/{id}/actions/revoke`（写审计与 `marketing.email.suppression_updated`）。

### 2.18 `marketing.outbox_events` / `marketing.event_inbox`

Outbox/Inbox 表结构按 `../../data-model-conventions.md` 通用约定建表；生产事件清单见 `./api-design.md`。本域消费 `platform.approval.decided`，在 `marketing.event_inbox` 以 `event_id` 唯一去重后按 `object_type/object_id` 回写草稿/活动的审批状态并推进状态机。

---

---

## 3. 待确认项

1. 广告账户 `ad_account_ref` 的同步方式：由平台域连接适配器定时刷新并推送/或营销域按连接 id 拉取；需在平台连接契约确认。
2. 广告历史表现是否补充日级/小时级汇总表：当前事实表保留 `granularity`，复杂看板查询可由数据域物化视图承接。
3. 邮件人群筛选是否只读客服域客户主数据 + 订单投影；人群快照是否另建表（当前 `audience_definition + audience_count`，发送时按 batch 解析）。
4. ~~`manual_compliance_confirmed` 在文案重新生成后是否自动重置为 false~~（已定稿：任何编辑/重新生成/切换素材均自动重置合规确认、检查与审批绑定，见 `ad_draft` 说明）。
5. 邮件发送回执（送达/投诉/退信）的平台回调入口与签名校验由平台域发信适配器定义，营销域仅消费事件/更新记录。
