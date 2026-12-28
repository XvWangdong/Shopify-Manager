# 营销域（Marketing）API 设计

> 位置：`spec/domains/marketing/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F6–F8）、`../../domain-module-design.md`（4.2）、`../../agent-design.md`（5.2 Marketing Agent 子图、6 Tool Gateway）、`../../ui-draft/page-designs.md`（3.3 营销域）、`../../api-conventions.md`、`./data-model-design.md`
> 前端页面：`frontend/src/pages/marketing.tsx`
> 说明：本文定义 `/api/v1/marketing` API 接口、JSON 数据格式、错误码、事件与页面动作映射；表结构见 `./data-model-design.md`；通用 API 约定见 `../../api-conventions.md`。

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

## 2. 关键数据结构

### 2.1 广告草稿创建/更新请求

```json
{
  "store_id": "uuid-s01",
  "spu_id": "uuid-spu-1001",
  "platform": "meta",
  "ad_account_id": "uuid-account-ref",
  "objective": "conversion",
  "budget_amount": "50.00",
  "budget_currency": "USD",
  "budget_type": "daily",
  "targeting": { "regions": ["US"], "age_min": 25, "age_max": 44, "interests": ["home_organization"] },
  "targeting_summary": "US · 25–44 · 家居兴趣",
  "campaign_name": "Meta·家居收纳A",
  "adset_name": "US·25–44·兴趣",
  "ad_name": "A-1 信息流单图",
  "ad_dimension": "feed_single_image",
  "region_codes": ["US", "CA", "UK"],
  "schedule_hours": [11, 20],
  "landing_page_url": "https://s01.example.com/products/example-a",
  "creative": {
    "headline": "Example A · 轻便耐用家用好物",
    "primary_text": "真实场景展示，轻便耐用，高性价比。",
    "cta": "SHOP_NOW",
    "asset_ids": ["uuid-asset-scene-a", "uuid-asset-detail-b"]
  },
  "copied_from_review_ids": []
}
```

- 响应 `201`：`{ id, code, status:"draft", manual_compliance_confirmed:false, creative:{...}, latest_compliance_check:null, created_at, version:1 }`。

### 2.2 合规检查状态示例

```json
{
  "status": "needs_review",
  "rules_version": "ad_policy@1.2",
  "checks": [
    { "category": "policy", "status": "passed", "label": "平台政策" },
    { "category": "banned_words", "status": "passed", "label": "禁用词" },
    { "category": "asset_copyright", "status": "needs_review", "label": "素材版权", "message": "素材版权待人工确认" },
    { "category": "landing_page", "status": "passed", "label": "落地页" },
    { "category": "trademark", "status": "needs_review", "label": "商标侵权", "message": "商标侵权待确认" }
  ]
}
```

---

---

## 3. API 接口（`/api/v1/marketing`）

### 3.1 广告草稿与发布

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/ad-drafts` | 广告草稿/发布列表 | `marketing:read` | `status,platform,ad_account_id,store_id,q,page,page_size` | 分页草稿（含 creative 摘要、合规状态、审批/发布状态） |
| POST | `/ad-drafts` | 新建广告草稿（可带复盘复制配置） | `marketing:write` | §2.1 | `201` 草稿 |
| GET | `/ad-drafts/{id}` | 草稿详情/预览数据 | `marketing:read` | — | 草稿 + current creative + compliance + publication + copied_from_review |
| PATCH | `/ad-drafts/{id}` | 保存草稿字段（仅 `draft/compliance_needs_review/publish_failed/rejected`） | `marketing:write` | 可改设置/creative 字段 + `version` | 编辑后重置合规确认/检查/审批绑定，`status=draft` |
| POST | `/ad-drafts/{id}/actions/generate-copy` | AI 重新生成文案/素材组合（R1；仅 `draft/compliance_needs_review/publish_failed/rejected`） | `marketing:write` | `{platform?, tone?, asset_ids?, instructions?, count?, version}` | 新 `ad_creative`（`revision` 递增）；重置合规确认/检查/审批绑定，`status=draft`；其他状态返回 `422 MARKETING_AD_DRAFT_INVALID_STATE`；不自动发布 |
| POST | `/ad-drafts/{id}/actions/check-compliance` | 执行合规检查 | `marketing:write` | — | `compliance_check` 结果（绑定当前 creative `target_revision`）+ 更新 `latest_compliance_check_id` |
| POST | `/ad-drafts/{id}/actions/confirm-compliance` | 人工合规确认 | `marketing:write` | `{confirmed:true, note?, version}` | 草稿 `manual_compliance_confirmed=true`、`manual_confirm_note` 留痕 |
| POST | `/ad-drafts/{id}/actions/submit-approval` | 提交审批（R2） | `marketing:ad_publish` | `{note?, version}` | `{status:"pending_approval", approval_id, approval_url}`；生成 `approval_request` 并记录 `submitted_content_revision`/`submitted_creative_id`，审批通过消费事件时回填 `approved_content_revision`/`approved_creative_id` |
| POST | `/ad-drafts/{id}/actions/publish` | 审批通过后暂停态发布 | `marketing:ad_publish` | `{version}` | `202 {task_id, publication_id, status:"queued", poll_url}`；未提交审批 `422 MARKETING_APPROVAL_REQUIRED`；待审批 `409 MARKETING_APPROVAL_PENDING`；审批后变更 `409 MARKETING_APPROVAL_STALE`；已发布/状态不允许 `422 MARKETING_AD_DRAFT_INVALID_STATE` |
| GET | `/ad-publications` | 发布记录列表 | `marketing:read` | `store_id,platform,status,page` | 分页发布记录 |
| GET | `/ad-publications/{id}` | 发布详情（暂停态） | `marketing:read` | — | 记录 + attempts + `paused_state_verified` + 平台链接 |
| POST | `/ad-publications/{id}/actions/retry` | 发布失败重试（仍暂停态；仅 `draft.status='publish_failed'` 且审批/creative 基线仍有效） | `marketing:ad_publish` | `{version}` + 幂等键 | 新 attempt；校验 `content_revision=approved_content_revision`、当前 creative id/revision 对应 `publication.creative_id`，否则 `409 MARKETING_APPROVAL_STALE`/`422 MARKETING_AD_DRAFT_INVALID_STATE`；编辑失败草稿会使旧 publication 失效 |
| GET | `/ad-drafts/{id}/preview` | 广告预览 | `marketing:read` | — | 预览数据（headline/body/cta/assets/landing_page, `paused_after_publish: true`） |
| GET | `/ad-accounts` | 可用广告账户（引用 + 连接状态） | `marketing:read` | `store_id,platform` | 账户列表（含平台/币种/状态；不含凭证） |

**`POST /ad-drafts/{id}/actions/submit-approval` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "draft_id": "uuid-draft-88",
    "code": "AD-88",
    "status": "pending_approval",
    "approval_id": "uuid-ap-02",
    "approval_status": "pending",
    "approval_url": "/platform-approvals?focus=uuid-ap-02",
    "publish_policy": { "mode": "paused_only", "auto_activate": false, "manual_activate_note": "审批通过后由平台域暂停态发布；开启必须由运营在平台后台手动完成" }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /ad-drafts/{id}/actions/publish` 响应示例（202）**

```json
{
  "code": "OK",
  "message": "accepted",
  "data": {
    "task_id": "uuid-pub-1",
    "publication_id": "uuid-pub-1",
    "status": "queued",
    "poll_url": "/api/v1/marketing/ad-publications/uuid-pub-1",
    "paused_only": true
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.2 复盘参考库

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/review/metrics` | 广告历史表现（一张多维表 + KPI + 口径） | `marketing:read` | `store_id,platform,ad_account_id,region_code,stat_hour,campaign_id,adset_id,ad_id,creative_asset_id,spu_id,granularity,q,date_from,date_to,sort,page,page_size`（`granularity` 默认 `daily`，`summary` 仅聚合同一粒度） | `{items[], summary{kpi...}, page, page_size, total, has_next, meta{data_range,sample_size,attribution_window,caliber_version,updated_at}}` |
| POST | `/review/metrics/actions/sync` | 同步历史数据（手动刷新 / 定时） | `marketing:review_sync` | `{store_id?, platform, ad_account_id?, granularity?, date_from, date_to}`（`platform` 必填、`granularity` 默认 `daily`；省略 `ad_account_id`/`store_id` 时服务端按具体账户/授权站点拆分为多个 queued 批次，不允许生成混合 NULL 批次；同账户已有 `queued/running` 批次返回 `409 MARKETING_METRIC_SYNC_RUNNING`） | `202 {task_id, sync_run_ids[], status:"queued", poll_url}`（单批次时同时返回 `sync_run_id`） |
| GET | `/review/sync-runs/{id}` | 同步进度 | `marketing:read` | — | 批次状态/写入行数/错误 |
| GET | `/review/insights` | AI 历史表现建议 | `marketing:read` | `store_id,date_from,date_to,page,page_size` | 洞察列表（含 scope/样本量/置信度/依据） |
| POST | `/review/insights/actions/generate` | 生成复盘洞察（R0/R1 只读建议） | `marketing:write` | 筛选条件 + 日期范围 | `202 {task_id, status:"queued", poll_url}`；完成后生成洞察，不自动改投放 |
| POST | `/review/insights/{id}/actions/archive` | 归档洞察 | `marketing:write` | `{version}` | 洞察 `status=archived` |
| GET | `/review/references` | 参考库条目列表 | `marketing:read` | `store_id,q,page,page_size` | 参考条目分页 |
| POST | `/review/references` | 将筛选结果/单条记录/洞察保存为参考条目 | `marketing:write` | `{source_type:"filter_copy"|"single_row"|"insight", insight_id?, filters, sample_row_keys?, note?}` | `201 ad_review_entry` |
| POST | `/review/references/{id}/actions/archive` | 归档参考条目 | `marketing:write` | `{version}` | 条目 `status=archived` |
| POST | `/review/references/{id}/actions/copy-to-draft` | 复制参考条目到广告发布草稿 | `marketing:write` | `{draft_id?, version?}`（传入已有 `draft_id` 时 `version` 必填；仅 `draft/compliance_needs_review/publish_failed/rejected` 可写，按编辑语义重置合规/审批） | `{draft_id, draft, copied_from_review}` |
| POST | `/review/metrics/actions/copy-to-draft` | 复制当前筛选结果到广告发布草稿 | `marketing:write` | 同 `/review/metrics` 筛选 + `draft_id?, version?`（传入已有 `draft_id` 时 `version` 必填并同样重置） | `{draft_id, draft, copied_from_review}` |

**`GET /review/metrics` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [
      {
        "id": "12345",
        "store_id": "uuid-s01",
        "platform": "meta",
        "stat_date": "2026-11-17",
        "stat_hour": 11,
        "region_code": "US",
        "campaign_id": "meta-home-a",
        "campaign_name": "Meta·家居收纳A",
        "adset_id": "us-25-44-int",
        "adset_name": "US·25–44·兴趣",
        "ad_id": "a-1",
        "ad_name": "A-1 信息流单图",
        "ad_dimension": "feed_single_image",
        "creative_asset_id": "uuid-asset-scene-a",
        "creative_name": "场景图 A",
        "spu_id": "uuid-spu-1001",
        "product_name": "Example A",
        "spend_amount": "420.00",
        "revenue_amount": "1092.00",
        "impressions": 12000,
        "clicks": 520,
        "conversions": 22,
        "ctr": "0.0433",
        "roas": "2.6000",
        "currency": "USD",
        "granularity": "hourly",
        "is_complete": true
      }
    ],
    "summary": {
      "spend_amount": "1430.00",
      "impressions": 39500,
      "clicks": 1480,
      "ctr": "0.0375",
      "conversions": 60,
      "weighted_roas": "2.29"
    },
    "page": 1,
    "page_size": 20,
    "total": 4,
    "has_next": false,
    "meta": {
      "data_range": { "start": "2026-11-11", "end": "2026-11-17" },
      "sample_size": 4,
      "attribution_window": "7d_click_1d_view",
      "caliber_version": "ad_metrics@v1.1",
      "updated_at": "2026-11-18T08:30:00Z"
    }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /review/references/{id}/actions/copy-to-draft` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "draft_id": "uuid-draft-88",
    "draft": {
      "id": "uuid-draft-88",
      "code": "AD-88",
      "status": "draft",
      "platform": "meta",
      "campaign_name": "Meta·家居收纳A",
      "adset_name": "US·25–44·兴趣",
      "ad_name": "A-1 信息流单图",
      "region_codes": ["US"],
      "schedule_hours": [11, 20],
      "copied_from_review": {
        "reference_ids": ["uuid-ref-1"],
        "source_count": 4,
        "regions": ["US", "CA"],
        "hours": [11, 19, 20],
        "weighted_roas": "2.29",
        "creatives": ["场景图 A", "细节图 B"],
        "copied_at": "2026-11-18T09:00:00Z"
      }
    }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.3 邮件营销

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/email-campaigns` | 活动列表/统计 | `marketing:read` | `status,store_id,date_from,date_to,q,page` | 分页活动 + `summary{total,pending_approval,sent,avg_delivery_rate,complaint_rate}` |
| POST | `/email-campaigns` | 新建活动（草稿） | `marketing:write` | `store_id,name,subject,template_id,audience_definition,scheduled_at?,sender_identity_id?` | `201` 活动（`status=draft`） |
| GET | `/email-campaigns/{id}` | 活动详情/发送前检查/预览 | `marketing:read` | — | 活动 + latest_send_check + 预览（主题/模板变量/发件人） |
| PATCH | `/email-campaigns/{id}` | 编辑活动（仅 `draft/checks_failed/rejected`） | `marketing:write` | 可改字段 + `version` | 编辑后 `content_revision+1` 并重置合规/审批绑定，`status=draft` |
| POST | `/email-campaigns/{id}/actions/check` | 发送前检查 | `marketing:write` | — | `email_send_check`（域名认证/退订抑制/频控/模板/审批），返回 `passed` 与 `ready_to_send` |
| POST | `/email-campaigns/{id}/actions/submit-approval` | 提交审批 | `marketing:email_send` | `{note?, version}` | 活动 `pending_approval` + `approval_id`，记录 `submitted_content_revision`/`submitted_template_revision`；审批通过消费事件时回填 `approved_content_revision`/`approved_template_revision` |
| POST | `/email-campaigns/{id}/actions/send` | 审批通过后发送（平台域发信，创建 `mail_task_id`） | `marketing:email_send` | `{version}` | `202 {task_id, campaign_id, mail_task_id, status:"queued", poll_url}`；未审批 `422 MARKETING_EMAIL_APPROVAL_REQUIRED`，审批后变更/模板 revision 不一致 `409 MARKETING_EMAIL_APPROVAL_STALE` |
| POST | `/email-campaigns/{id}/actions/cancel` | 取消（仅 `draft/checks_failed/pending_approval/approved/rejected`） | `marketing:write` | `{reason, version}` | 活动 `cancelled`，记录 `cancel_reason/cancelled_by/cancelled_at`；其他状态 `422 MARKETING_EMAIL_INVALID_STATE`；若审批未终结先调用平台取消 |
| GET | `/email-campaigns/{id}/records` | 收件人发送记录（仅脱敏邮箱/哈希） | `marketing:read` | `status,page,page_size` | 分页 `email_send_record`（永不返回 `email_encrypted`） |
| GET | `/email-templates` | 模板列表（仅授权站点模板或全局模板） | `marketing:read` | `store_id,status,page,page_size` | 模板列表 |
| POST | `/email-templates` | 新建模板（`store_id` 省略/空为全站通用模板，需 `site_scope=all` + `marketing:template_global`） | `marketing:write`（全局模板另需 `marketing:template_global`） | `name,subject_template,body_template,variables,store_id?` | `201` 模板；非全站用户必须绑定授权范围内的非空 `store_id` |
| PATCH | `/email-templates/{id}` | 编辑模板（`revision` 递增；模板变更会失效引用中的待审批/已批准活动） | `marketing:write`（全局模板另需 `marketing:template_global`） | 可改字段 + `version` | 更新后的模板；同事务将引用该模板的 `pending_approval/approved/rejected` 活动置 `draft`、清空审批/检查绑定并作废平台旧审批（仅 pending/partially 可取消） |
| GET | `/email-suppressions` | 退订/抑制名单 | `marketing:read` | `store_id,reason,status,q,page,page_size` | 分页名单（邮箱脱敏/哈希） |
| POST | `/email-suppressions` | 手动加入抑制名单 | `marketing:suppression_manage` | `{store_id,email,reason,note?}` | `201 suppression` |
| POST | `/email-suppressions/{id}/actions/revoke` | 撤销抑制 | `marketing:suppression_manage` | `{reason}` | suppression `status=revoked` + 审计/事件 |

**`POST /email-campaigns/{id}/actions/check` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-check-1",
    "campaign_id": "uuid-email-2",
    "passed": true,
    "ready_to_send": false,
    "results": [
      { "check": "domain_auth", "status": "passed", "detail": "SPF / DKIM / DMARC 已通过；发件身份 mail.s02.com" },
      { "check": "unsubscribe_suppression", "status": "passed", "detail": "已排除 12 个退订/抑制地址" },
      { "check": "rate_limit", "status": "passed", "detail": "当前并发/频控窗口内可发送" },
      { "check": "template", "status": "passed", "detail": "模板变量完整，主题非空" },
      { "check": "approval", "status": "pending", "detail": "待审批通过后由平台域发信" }
    ],
    "checked_at": "2026-11-18T09:20:00Z"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /email-campaigns/{id}/actions/send` 响应示例（202）**

```json
{
  "code": "OK",
  "message": "accepted",
  "data": {
    "task_id": "uuid-send-1",
    "campaign_id": "uuid-email-2",
    "status": "queued",
    "resource_status": "sending",
    "channel": "platform.email_gateway",
    "poll_url": "/api/v1/marketing/email-campaigns/uuid-email-2"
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
| `MARKETING_AD_DRAFT_NOT_FOUND` | 404 | 广告草稿不存在 |
| `MARKETING_AD_DRAFT_INVALID_STATE` | 422 | 当前状态不允许该动作（如已审批/已发布） |
| `MARKETING_AD_ACCOUNT_REQUIRED` | 422 | 缺少广告账户/预算/受众 |
| `MARKETING_CREATIVE_ASSET_INVALID` | 422 | 引用的素材未入库/不合规 |
| `MARKETING_COMPLIANCE_CONFIRM_REQUIRED` | 422 | 未勾选人工合规确认 |
| `MARKETING_COMPLIANCE_FAILED` | 422 | 合规检查存在 blocking 失败项 |
| `MARKETING_APPROVAL_REQUIRED` | 422 | 需先提交审批 |
| `MARKETING_APPROVAL_PENDING` | 409 | 审批尚未通过，不可发布 |
| `MARKETING_APPROVAL_STALE` | 409 | 审批通过后草稿/creative 已变更，需重新审批 |
| `MARKETING_PUBLICATION_NOT_FOUND` | 404 | 发布记录不存在 |
| `MARKETING_PUBLICATION_ALREADY_EXISTS` | 409 | 同一草稿/版本已有发布记录 |
| `MARKETING_PLATFORM_REJECTED` | 422 | 平台 MCP/API 拒绝创建 |
| `MARKETING_PAUSED_STATE_UNVERIFIED` | 503 | 平台回读非暂停态，已标记失败并告警（不自动重试为开启） |
| `MARKETING_METRIC_SYNC_RUNNING` | 409 | 已有同步批次运行中 |
| `MARKETING_REVIEW_REFERENCE_NOT_FOUND` | 404 | 参考条目不存在 |
| `MARKETING_EMAIL_CAMPAIGN_NOT_FOUND` | 404 | 邮件活动不存在 |
| `MARKETING_EMAIL_DOMAIN_NOT_VERIFIED` | 422 | 发件域名/发件身份未认证 |
| `MARKETING_EMAIL_CHECKS_FAILED` | 422 | 发送前检查未通过 |
| `MARKETING_EMAIL_APPROVAL_REQUIRED` | 422 | 邮件发送需审批 |
| `MARKETING_EMAIL_APPROVAL_STALE` | 409 | 审批通过后活动已变更，需重新审批 |
| `MARKETING_EMAIL_RATE_LIMITED` | 429 | 发送频控超限 |
| `MARKETING_EMAIL_INVALID_STATE` | 422 | 当前状态不允许操作 |
| `MARKETING_SUPPRESSION_INVALID` | 400 | 抑制名单参数非法 |

---

---

## 5. 事件（Outbox，生产）

| 事件 | 触发 | payload 关键字段 |
|---|---|---|
| `marketing.ad.draft_created` | 创建广告草稿 | `draft_id, code, store_id, platform, spu_id, status` |
| `marketing.ad.draft_updated` | 更新广告草稿 | `draft_id, code, store_id, version, status` |
| `marketing.ad.copy_generated` | AI 文案/素材生成 | `draft_id, creative_id, platform, revision, generated_by_ai` |
| `marketing.ad.compliance_checked` | 合规检查完成 | `draft_id, creative_id, check_id, status, blocking_count` |
| `marketing.ad.submitted_approval` | 提交广告审批 | `draft_id, approval_id, store_id, version` |
| `marketing.ad.published_paused` | 暂停态发布成功并回读校验 | `publication_id, draft_id, store_id, platform, external_ad_id, paused_state_verified` |
| `marketing.ad.publish_failed` | 发布失败 | `publication_id, draft_id, error_code, retryable` |
| `marketing.ad.metrics_synced` | 历史数据同步批次完成 | `sync_run_id, store_id, platform, granularity, rows_upserted, status` |
| `marketing.ad.insight_created` | 复盘洞察生成 | `insight_id, store_id, scope, confidence, period_start, period_end, sample_size` |
| `marketing.ad.reference_created` | 保存参考库条目 | `reference_id, store_id, source_type, sample_size` |
| `marketing.email.submitted_approval` | 邮件提交审批 | `campaign_id, approval_id, store_id, version` |
| `marketing.email.sent` | 发送批次完成 | `campaign_id, store_id, stats, status` |
| `marketing.email.complaint_recorded` | 投诉/退信回调处理 | `campaign_id, store_id, email_hash, event_type` |
| `marketing.email.suppression_updated` | 退订/抑制名单变更 | `suppression_id, store_id, email_hash, reason, status` |

- 消费事件：`platform.email.event_recorded` 按 `mail_task_id + email_hash` 定位 `email_send_record` 更新收件人状态与抑制名单；`platform.email.sent`/`platform.email.failed` 按 `mail_task_id`（或 `source_ref_id=campaign_id`）更新活动批次状态。

- 消费事件：仅消费 `platform.approval.decided`（`object_type` 为 `marketing.ad_draft` / `marketing.email_campaign`），按 `event_id` 写入 `marketing.event_inbox` 幂等后回写审批结果（`approve` 才置 `approved`，`reject` 置 `rejected`，`transfer` 不改业务状态）；处理前校验 `approval_id` 为当前有效审批单、状态为 `pending_approval`、当前 `content_revision`/creative 与 `submitted_*` 快照一致，`approved_content_revision`/`approved_creative_id` 只能由提交快照回填；不匹配则忽略并告警。编辑/取消时若审批仍 `pending/partially_approved` 调用平台 `POST /api/v1/platform/approvals/{id}/actions/cancel` 作废旧审批。消费 `platform.approval.cancelled`/`platform.approval.expired` 时按 `approval_id` 清空绑定并回 `draft`（广告草稿/邮件活动）并写时间线。审批事件本身由平台域生产，本域不重复生产 `approval_decided` 事件。
- 消费事件：`platform.email.event_recorded`（收件人级回执：`mail_task_id, store_id, email_hash, provider_message_id, event_type, occurred_at`），按 `event_id` 幂等、按 `mail_task_id + email_hash` 定位 `email_send_record`，更新其状态、`email_send_event`、退订/抑制名单及发 `marketing.email.complaint_recorded`；`platform.email.sent`/`platform.email.failed` 按 `mail_task_id` 更新 `email_campaign` 发送批次结果。
- 幂等键示例：`ad.published_paused:{publication_id}`、`ad.metrics_synced:{sync_run_id}`、`email.sent:{campaign_id}:{completed_at}`；消费者（数据域/财务/工作台）不得因重放重复入账或重复提醒。

---

---

## 6. 页面动作 ↔ API 映射

| 前端动作 | 页面 | API |
|---|---|---|
| 保存草稿 / 重新生成文案 / 去素材生成 | 广告 | `PATCH /ad-drafts/{id}`、`POST /ad-drafts/{id}/actions/generate-copy`、跳转 `/product-media-gen` |
| 引用复盘建议 / 复制筛选结果到广告发布 | 广告 / 复盘参考库 | `POST /review/references/{id}/actions/copy-to-draft`、`POST /review/metrics/actions/copy-to-draft` |
| 人工合规确认 / 提交审批 | 广告 | `POST /ad-drafts/{id}/actions/confirm-compliance`、`POST /ad-drafts/{id}/actions/submit-approval` |
| 查看审批中心 / 复制平台后台链接 | 广告 | `GET /api/v1/platform/approvals/{id}`、`GET /ad-publications/{id}`（`platform_admin_url`） |
| 同步历史数据 / 导出当前筛选 | 复盘参考库 | `POST /review/metrics/actions/sync`、`POST /api/v1/platform/exports`（report_type=`ad_metrics`, filters） |
| 单条/筛选复制到发布 / 加入参考库 | 复盘参考库 | `POST /review/metrics/actions/copy-to-draft`、`POST /review/references` |
| 新建活动 / 提交审批 / 发送预览 / 退订抑制名单 | 邮件营销 | `POST /email-campaigns`、`POST /email-campaigns/{id}/actions/submit-approval`、`GET /email-campaigns/{id}`、`GET /email-suppressions` |
| 审批通过后发送 | 邮件营销 | 平台审批通过后 `POST /email-campaigns/{id}/actions/send`（或由审批回调触发） |

---

---

## 7. 待确认项

1. 广告账户 `ad_account_ref` 的同步方式：由平台域连接适配器定时刷新并推送/或营销域按连接 id 拉取；需在平台连接契约确认。
2. 广告历史表现是否补充日级/小时级汇总表：当前事实表保留 `granularity`，复杂看板查询可由数据域物化视图承接。
3. 邮件人群筛选是否只读客服域客户主数据 + 订单投影；人群快照是否另建表（当前 `audience_definition + audience_count`，发送时按 batch 解析）。
4. ~~`manual_compliance_confirmed` 在文案重新生成后是否自动重置为 false~~（已定稿：任何编辑/重新生成/切换素材均自动重置合规确认、检查与审批绑定）。
5. 邮件发送回执（送达/投诉/退信）的平台回调入口与签名校验由平台域发信适配器定义，营销域仅消费事件/更新记录。
