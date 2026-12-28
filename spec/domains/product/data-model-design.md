# 商品域（Product）数据表设计

> 位置：`spec/domains/product/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F1–F5）、`../../domain-module-design.md`（4.1）、`../../agent-design.md`（5.1 Product Agent 子图）、`../../ui-draft/page-designs.md`（3.2 商品域）、`../../data-model-conventions.md`、`./api-design.md`
> 前端页面：`frontend/src/pages/product.tsx`
> 说明：本文定义 product 域 `product` schema 的数据表、字段类型、索引约束与数据归属；API 接口、JSON 请求/响应格式、错误码与事件见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。

---

## 1. 域边界与页面映射

- schema：`product`
- 子模块：选品（crawl/candidates）、尽调（due_diligence）、公司商品库（catalog）、内容与素材（content/media）、上架（listing）。
- 只读引用：平台域站点/连接/文件（`store_id`、`connection_id`、`file_id` 为逻辑引用）；AI 运行记录引用 `agent.run_id`；素材上传/生成文件存对象存储。
- 不负责：店铺连接与凭证（platform）、广告/邮件（marketing）、SKU 库存（trade）、商品成本入账（finance 只读消费）。
- 权限点建议：`product:read`、`product:write`、`product:dd`、`product:catalog`、`product:publish`、`product:asset_select`、`product:listing`。

| 页面路由 | 页面 | 对应 API 资源 |
|---|---|---|
| `/product-discovery` | 商品抓取动作 | `/crawl-tasks`、`/crawl-templates` |
| `/product-candidates` | 商品候选库 | `/candidates` |
| `/product-candidate-detail` | 查看候选库详情 | `/candidates/{id}` |
| `/product-due-diligence` | 尽调 | `/due-diligences` |
| `/product-dd-records` | 尽调历史记录 | `/due-diligences` |
| `/product-dd-detail` | 尽调详情 | `/due-diligences/{id}` |
| `/product-products` | 商品库 | `/products` |
| `/product-manual-upload` | 手动上传商品 | `/products/manual-uploads` |
| `/product-detail` | 商品详情 | `/products/{id}` |
| `/product-content` | 详情页 | `/products/{id}/contents`、`/contents/{id}` |
| `/product-media-gen` | 素材生成 | `/media-gen/tasks`、`/media-gen/drafts` |
| `/product-listing` | 上架 | `/listings` |

---

---

## 2. 数据表（schema `product`）

> 通用约定：主键 `id uuid`；审计字段 `created_at/created_by/updated_at/updated_by/version` 见总纲；公司级共享表 `store_id` 可空；站点化表 `store_id not null` + RLS。所有表带 `CREATE INDEX` 建议见各表说明。

### 2.1 `product.crawl_template`（采集模板）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 模板 ID |
| name | varchar(128) | 模板名，如「Meta·protein powder」 |
| source_type | varchar(32) | `meta_ad_library` / `sellersprite` / `single_url` / `competitor_list_page` |
| query | jsonb | 来源差异化查询条件（见下方查询结构） |
| max_items | integer | 抓取数量上限，默认 50，范围 1–2000 |
| dedupe_scope | varchar(16) | `candidate_pool_and_batch`（候选库+本次，默认）/ `batch_only`（仅本次） |
| low_confidence_threshold | numeric(4,3) | 低置信阈值，默认 0.800 |
| duplicate_policy | varchar(16) | `skip`（默认跳过）/ `review`（标记待确认） |
| target_store_id | uuid NULL | 可选目标站点 |
| owner_id | uuid | 创建人，逻辑引用 platform.user |
| created_at/updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

**`query` 结构按来源：**

```json
// meta_ad_library
{ "keyword": "protein powder", "country": "US", "language": "en", "advertiser_page": null, "landing_page": null, "active_days_min": 14, "creative_type": "all", "sort": "hot" }
// sellersprite
{ "keyword": "kitchen organizer", "category": null, "asins": [], "monthly_sales_min": 300, "bsr_max": 5000, "price_min": null, "price_max": null, "marketplace": "US" }
// single_url
{ "urls": ["https://example.com/product/1"] }
// competitor_list_page
{ "urls": ["https://example.com/collections/best-sellers"], "max_pages": 3 }
```

### 2.2 `product.crawl_task`（抓取任务）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 任务 ID |
| code | varchar(32) UNIQUE | 如 `CR-20261118-001` |
| source_type | varchar(32) | 同上 |
| query | jsonb | 本次查询条件快照 |
| query_hash | varchar(64) | 查询条件哈希（幂等/模板匹配用） |
| max_items | integer | 上限 |
| duplicate_policy | varchar(16) | `skip`（默认跳过）/ `review`（标记待确认）；任务级快照，worker 读取本列而非模板当前值 |
| dedupe_scope | varchar(16) | 同上 |
| low_confidence_threshold | numeric(4,3) | 低置信阈值 |
| target_store_id | uuid NULL | 目标站点（可选） |
| status | varchar(24) | 统一任务状态：`queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled`（确认入库完成置 `succeeded`，放弃置 `cancelled`） |
| stage | varchar(24) | 业务阶段：`parsing` / `deduping` / `preview_ready` / `awaiting_confirm`（待确认入库）/ `completed`（列表展示阶段；与统一状态并存） |
| progress | integer | 0–100 |
| stats | jsonb | `{fetched, parsed_ok, low_confidence, duplicates_skipped, failed, pending_confirm}` |
| error_code | varchar(64) NULL | 失败原因码（`PRODUCT_META_EMPTY_SUSPECTED`、`PRODUCT_SELLERSPRITE_QUOTA_EXCEEDED`） |
| error_message | text NULL | 可展示错误信息 |
| idempotency_key | varchar(128) UNIQUE | 提交抓取时的幂等键 |
| agent_run_id | uuid NULL | 逻辑引用 `agent.run` |
| created_by | uuid | 操作人 |
| started_at / finished_at | timestamptz NULL | 时间 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 说明：空结果不直接判为「无广告」；Meta 返回空且无错误时 `status=failed` 或 `stats.empty_suspected=true`，`error_code=PRODUCT_META_EMPTY_SUSPECTED`（对应 AC-F1-06）；API 返回的 `error_code` 与存储值一致。

**`stats` 示例**：`{ "fetched": 50, "parsed_ok": 47, "low_confidence": 3, "duplicates_skipped": 3, "failed": 2, "pending_confirm": 3 }`

### 2.3 `product.crawl_artifact`（原始响应/页面快照）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 快照 ID |
| task_id | uuid FK → crawl_task.id | 所属任务 |
| source_type | varchar(32) | 来源渠道 |
| source_url | text | 原始 URL |
| artifact_type | varchar(16) | `api_json` / `html` / `screenshot` / `list_page` |
| object_ref | text | S3 对象引用（bucket/key），不存大文本 |
| sha256 | varchar(64) | 内容哈希 |
| mime_type | varchar(64) | 内容类型 |
| size_bytes | bigint | 大小 |
| fetched_at | timestamptz | 抓取时间 |
| http_status | integer NULL | HTTP 状态 |
| request_meta | jsonb | 代理/UA/限流摘要（不含密钥） |
| replayable | boolean | 是否可重放，默认 true |

### 2.4 `product.crawl_preview_item`（抓取预览项）

抓取结果先入预览，人工勾选确认后才写入候选库（先预览不污染候选库）。

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 预览项 ID |
| task_id | uuid FK | 任务 |
| artifact_id | uuid NULL FK | 原始快照 |
| source_type | varchar(32) | 来源 |
| source_item_id | varchar(128) NULL | 来源商品 ID（如 ASIN） |
| source_url | text | 商品 URL |
| title | varchar(512) | 标题 |
| price_amount | numeric(18,2) NULL | 价格 |
| currency | char(3) | 默认 USD |
| category | varchar(128) NULL | 类目 |
| brand | varchar(128) NULL | 品牌 |
| images | jsonb | 图片 URL 列表 / object_ref 列表 |
| normalized_fields | jsonb | 统一字段集合（标题/价格/类目/规格等） |
| field_confidence | jsonb | `{title: 0.95, price: 0.93, images: 0.91, category: 0.88}` |
| confidence | numeric(4,3) | 综合置信度 0–1 |
| dedupe_key | varchar(128) | 去重键（来源 ID/URL、标题+品牌+价格、图片哈希组合） |
| dedupe_status | varchar(16) | `new` / `duplicate` / `needs_review` |
| matched_candidate_id | uuid NULL | 命中的已有候选 |
| decision | varchar(16) | `pending` / `selectable`（可入库）/ `needs_review`（待确认）/ `skip`（重复跳过） |
| raw_artifact_ref | uuid NULL | 原始响应引用 |
| created_at | timestamptz | 时间 |

- 唯一索引：`(task_id, source_url)`；预览项不直接对外长期保留，确认/放弃后按保留策略归档。

### 2.5 `product.candidate`（候选商品）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 候选 ID（`code` 展示） |
| code | varchar(32) UNIQUE | 如 `C-1001` |
| title | varchar(512) | 标题 |
| brand | varchar(128) NULL | 品牌 |
| category | varchar(128) NULL | 类目 |
| source_type | varchar(32) | 主来源（多条来源见 `candidate_source`） |
| source_url | text | 主来源 URL |
| source_item_id | varchar(128) NULL | 来源商品 ID / ASIN |
| thumbnail_url | text NULL | 缩略图（可存对象存储/CDN URL） |
| images | jsonb | 图片列表 |
| price_amount | numeric(18,2) NULL | 价格 |
| currency | char(3) | 默认 USD |
| confidence | numeric(4,3) | 综合解析置信度 |
| field_confidence | jsonb | 字段级置信度 |
| parsed_fields | jsonb | 归一后的商品字段（标题/卖点/规格/变体等） |
| status | varchar(24) | `pending`（待处理）/ `needs_review`（待确认）/ `transferred`（已转尽调）/ `duplicate`（重复）/ `rejected`（已忽略） |
| dedupe_key | varchar(128) | 去重键 |
| dedupe_status | varchar(16) | `new` / `duplicate` / `merged` |
| dedupe_group_key | varchar(128) NULL | 疑似重复分组（人工复核） |
| matched_candidate_id | uuid NULL | 重复时命中的已有候选（逻辑自引用） |
| target_store_id | uuid NULL | 目标站点（可选） |
| crawl_task_id | uuid NULL | 来源任务 |
| raw_artifact_id | uuid NULL | 主原始快照 |
| review_note | text NULL | 复核/标记重复备注 |
| transferred_dd_id | uuid NULL | 最近一次转尽调的尽调记录 ID |
| created_by | uuid | 创建人/系统 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 索引：`(status, confidence)`、`(source_type)`、`(category)`、`(dedupe_key)`、`(dedupe_group_key)`、`(target_store_id, status)`；`dedupe_key` 在非重复状态下唯一（部分唯一索引：`WHERE status <> 'duplicate'`）。
- 候选库只保存商品信息，不存预估毛利/潜力分/结论；这些属于尽调记录。

### 2.6 `product.candidate_source`（候选多来源）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| candidate_id | uuid FK → candidate.id | 候选 |
| source_type | varchar(32) | 来源 |
| source_url | text | URL |
| source_item_id | varchar(128) NULL | 来源商品 ID |
| crawl_task_id | uuid NULL | 来源任务 |
| raw_artifact_id | uuid NULL | 原始响应 |
| first_seen_at / last_seen_at | timestamptz | 首次/最近采集时间 |
| extra | jsonb | 来源特有信息（如 Meta 在投天数、卖家精灵月销） |

- 唯一索引：`(candidate_id, source_type, COALESCE(source_item_id, source_url))`。

### 2.7 `product.candidate_dedupe_log`（去重记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| task_id | uuid FK | 抓取任务 |
| preview_item_id | uuid NULL | 预览项 |
| dedupe_key | varchar(128) | 去重键 |
| source_type | varchar(32) | 来源 |
| source_url | text | 来源 URL |
| matched_candidate_id | uuid NULL | 已存在的候选 |
| outcome | varchar(24) | `imported` / `skipped_duplicate` / `needs_review` |
| created_at | timestamptz | 时间 |

- 对应 AC-F1-05：重复记录必须保留 `matched_candidate_id` 与来源，可供审计/回放。

### 2.8 `product.due_diligence`（尽调记录，多版本）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 尽调 ID |
| code | varchar(32) UNIQUE | 如 `DD-2001` |
| candidate_id | uuid FK → candidate.id | 关联候选 |
| target_store_id | uuid NULL | 目标站点（创建尽调时可选；仅记录于尽调，不回写候选） |
| revision | integer | 同一候选的业务版本号，从 1 递增（不覆盖历史） |
| is_latest | boolean | 是否最新业务版本；部分唯一索引 `(candidate_id) WHERE is_latest` |
| status | varchar(24) | `draft`（草稿）/ `pending_confirm`（待确认，`submit` 后进入）/ `in_library`（已入商品库）/ `returned`（已退回候选） |
| product_cost | numeric(18,4) NULL | 产品成本（USD；草稿可空，提交必填） |
| logistics_cost | numeric(18,4) NULL | 物流成本（USD；草稿可空） |
| sale_price | numeric(18,4) NULL | 当前/建议售价（USD；草稿可空，提交必填且 >0） |
| target_roas | numeric(8,3) NULL | 目标 ROAS（提交必填且 >0） |
| platform_fee_pct | numeric(6,4) NULL | 平台/支付费率（如 0.03） |
| refund_rate_pct | numeric(6,4) NULL | 退款率预估（如 0.02） |
| currency | char(3) | 默认 USD |
| gross_profit | numeric(18,4) NULL | 预估毛利（计算保存；输入缺失时为 NULL） |
| unit_net_profit | numeric(18,4) NULL | 单件净利（计算保存） |
| net_margin | numeric(9,6) NULL | 净利率（如 0.192；`price=0` 时为 NULL） |
| breakeven_roas | numeric(8,3) NULL | 保本 ROAS（`price / contribution`，不可行/分母<=0 时为 NULL） |
| ad_cost_per_unit | numeric(18,4) NULL | 广告费/单（售价 ÷ 目标 ROAS；`target_roas=0` 时为 NULL） |
| potential_score | integer | 潜力分 0–100（AI 输出，可空） |
| risk_checks | jsonb | `[{key, label, status: pass|warn|fail, note}]`（侵权/商标、合规认证、物流适配、类目退货率、供应链、竞争强度） |
| ai_suggestion | jsonb | AI 建议快照，见下 |
| ops_suggestion | jsonb | 运营建议，见下 |
| saved_to_spu_id | uuid NULL | 保存到商品库生成的 SPU |
| agent_run_id | uuid NULL | 逻辑引用 Agent 运行记录 |
| created_by / updated_by | uuid | 操作人 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁（每次更新 +1） |

**`ai_suggestion` 结构：**

```json
{
  "status": "generated",
  "conclusion": "shelvable_with_note",
  "conclusion_label": "可上架（需人工确认商标）",
  "suggested_price": "21.99",
  "risk_level": "low",
  "potential_score": 86,
  "confidence": "0.82",
  "evidence": ["同类均价 $21.99", "历史 ROAS 2.8", "毛利测算净利率 19.2%"],
  "risk_summary": [{ "key": "trademark", "status": "warn", "note": "待确认商标" }],
  "disclaimer": "侵权初筛仅作风险初筛，不构成法律意见",
  "model_version": "gpt-x-2026-11",
  "prompt_version": "due_diligence@1.2.0",
  "generated_at": "2026-11-18T10:22:00Z"
}
```

**`ops_suggestion` 结构：** `{ "competitor_price": "19.99", "infringement_check": "trademark_pending", "conclusion": "shelvable|need_more|not_recommended", "note": "..." , "updated_by": "uuid", "updated_at": "..." }`

- 计算口径（与前端一致）：输入缺失时所有派生字段存 NULL；否则 `gross = price - product_cost - logistics_cost`；`fee = price * platform_fee_pct`；`refund = price * refund_rate_pct`；`contribution = price - product_cost - logistics_cost - fee - refund`；`ad_cost = price / target_roas`（`target_roas=0` 时为 NULL）；`net = contribution - ad_cost`；`margin = net / price`（`price=0` 时为 NULL）；`breakeven_roas = price / contribution`（保本即 `net=0`，反推 `ROAS = price / contribution`；`contribution <= 0` 时视为不可行，`breakeven_roas` 存 NULL）。**成本/售价缺失不允许完成尽调**（保存草稿允许不完整，`submit`/入商品库校验必填且 `target_roas>0`、`sale_price>0`）。
- 门禁：`POST /due-diligences/{id}/actions/submit` 校验成本/售价等必填并将 `draft → pending_confirm`；`POST /due-diligences/{id}/actions/save-to-library` 仅允许 `pending_confirm` 进入，要求 `ops_suggestion.conclusion=shelvable` 且 AI/运营两类建议并存（AI 可为 `unavailable`，需运营确认）；否则 `422 PRODUCT_DD_NOT_COMPLETED` / `PRODUCT_DD_NOT_SHELVABLE` / `PRODUCT_DD_OPS_CONCLUSION_REQUIRED`。

### 2.9 `product.spu`（公司商品主数据）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `SPU-1001` |
| name | varchar(512) | 商品名称 |
| category | varchar(128) | 类目 |
| brand | varchar(128) NULL | 品牌 |
| supplier | varchar(128) NULL | 供应商（手动上传可填，写入 SPU 与来源快照） |
| source_type | varchar(24) | `dd_import`（尽调导入）/ `manual_upload`（自主研发直传） |
| source_dd_id | uuid NULL FK → due_diligence.id | 尽调导入时必填 |
| source_candidate_id | uuid NULL | 来源候选 |
| status | varchar(16) | `normal`（正常）/ `incomplete`（待完善）/ `inactive`（停用） |
| cost_price | numeric(18,4) | 成本基线 |
| suggested_price | numeric(18,4) | 建议售价 |
| currency | char(3) | 默认 USD |
| core_selling_points | text[] | 核心卖点 |
| specs | jsonb | 规格 |
| images | jsonb | 主图/细节图/场景图（`[{file_id|asset_id, role, url}]`） |
| created_by / updated_by | uuid | |
| created_at / updated_at | timestamptz | |
| version | integer | |

- 约束：`source_type='dd_import'` 必须有 `source_dd_id` 且对应尽调 `status='in_library'`；`source_type='manual_upload'` 免尽调免审核但需在 `catalog_provenance` 记录上传人/时间/原因。
- 说明：SPU 为公司级主数据（无 `store_id`）；索引 `(status, category)`、`(source_dd_id)`。

### 2.10 `product.sku`

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| spu_id | uuid FK → spu.id | |
| code | varchar(64) UNIQUE | 如 `SKU-001`（冲突时拒绝并提示 `PRODUCT_SKU_DUPLICATE`） |
| name | varchar(256) NULL | SKU 名称/规格 |
| attributes | jsonb | 颜色/尺寸/材质等规格 |
| cost_baseline | numeric(18,4) | 成本基线 |
| suggested_price | numeric(18,4) NULL | 建议售价 |
| status | varchar(16) | `active` / `inactive` |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 说明：一个 SPU 至少 1 个 SKU；交易/财务通过 `sku_id` 引用。自主研发上传确认后生成 `spu + sku + catalog_provenance`（免尽调、免审核直传，留痕）。

### 2.11 `product.catalog_provenance`（入库/上传留痕）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| spu_id | uuid FK | |
| source_type | varchar(24) | `dd_import` / `manual_upload` |
| source_dd_id | uuid NULL | 尽调记录 |
| uploaded_by | uuid | 上传人/导入人 |
| uploaded_at | timestamptz | 时间 |
| reason | text | 上传/导入原因（`manual_upload` 必填） |
| files | jsonb | 上传文件列表（主图/细节图/规格资料 `file_id`） |
| snapshot | jsonb | 关键字段快照（名称/成本/售价/卖点） |
| created_at | timestamptz | |

### 2.12 `product.site_seo`（站点 SEO 配置）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid UNIQUE | 逻辑引用平台站点；非空 |
| store_code | varchar(16) | 展示用短码 `S01`（由平台同步/冗余） |
| locale | varchar(16) | 语言，如 `en-US` |
| site_name | varchar(128) | 站点名 |
| primary_color | varchar(16) NULL | 站点主色（素材默认） |
| default_aspect_ratio | varchar(8) | 默认画幅，如 `1:1` |
| title_template | varchar(256) NULL | SEO 标题模板 |
| description_template | varchar(512) NULL | SEO 描述模板 |
| keywords | text[] | 关键词 |
| compliance_words | text[] | 合规词/禁用词 |
| timezone | varchar(64) | 站点时区 |
| status | varchar(16) | `active` / `inactive` |
| created_at | timestamptz | 创建时间 |
| updated_by / updated_at | uuid / timestamptz | 审计 |
| version | integer | 乐观锁 |

- 说明：站点 SEO 未配置时，生成站点化详情页返回 `422 PRODUCT_SITE_SEO_NOT_CONFIGURED`；仅入素材库可继续（PRD F4.2 边界）。

### 2.13 `product.content_draft`（详情页草稿/版本）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| spu_id | uuid FK → spu.id | |
| store_id | uuid NOT NULL | 站点化内容 |
| revision | integer | 业务版本号，从 1 递增 |
| is_latest | boolean | 最新业务版本 |
| status | varchar(24) | `draft`（草稿）/ `generated`（已生成待确认）/ `published`（已发布）/ `compliance_failed`（合规未通过）/ `archived` |
| title | varchar(512) | 详情页标题 |
| body | jsonb | 区块化正文（或 `blocks`/`html`），引用 `asset_id` |
| seo | jsonb | `{title, description, keywords, slug}` |
| required_seo_snapshot | jsonb | 生成时站点 SEO 快照（可追溯） |
| referenced_asset_ids | uuid[] | 只读引用的已入库素材 ID |
| checks | jsonb | `{seo: {status, issues[]}, compliance: {status, issues[]}, checked_at, rules_version}` |
| generated_by_ai | boolean | 是否 AI 生成 |
| ai_meta | jsonb NULL | `{model_version, prompt_version, confidence, evidence, agent_run_id}` |
| published_at / published_by | timestamptz / uuid NULL | 发布信息 |
| created_by / updated_by | uuid | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁（每次更新 +1） |

- 发布门禁：`PATCH /contents/{id}` 必须清空 `checks` 或记录 `check_version`；`publish` 校验 `checks` 覆盖当前内容版本（否则 `422 PRODUCT_CONTENT_COMPLIANCE_FAILED` 并重新 `check`）。
- 唯一索引：`(spu_id, store_id, revision)`、部分唯一 `(spu_id, store_id) WHERE status='published'`。
- 发布事务：`publish` 时同事务将同 `(spu_id, store_id)` 原 `published` 版本置 `archived`，再将目标版本置 `published`，避免再次发布违反部分唯一索引。
- 生成前提：`site_seo` 已配置；合规未通过禁止发布（`422 PRODUCT_CONTENT_COMPLIANCE_FAILED`）。发布需人工确认，AI 不自动发布。

### 2.14 `product.media_gen_draft`（素材参数草稿）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| spu_id | uuid FK | 关联商品 |
| store_id | uuid NULL | 目标站点 |
| params | jsonb | 完整参数快照（见 `./api-design.md` 的 `MediaGenParams`） |
| updated_by / updated_at | uuid / timestamptz | 审计 |
| created_at | timestamptz | 创建时间 |

### 2.15 `product.media_gen_task`（素材生成任务）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| spu_id | uuid FK | 关联商品 |
| store_id | uuid NULL | 目标站点 |
| params | jsonb | 提交时参数快照（参考图、风格、背景、输出、工作流版本、卖点/规格微调等），字段见 `./api-design.md` 的 `MediaGenParams` |
| reference_images | jsonb | `[{asset_id|file_id|url, role: "main"|"detail"|"scene"|"competitor", is_primary, sort}]`，首张为主参考（≤5 张） |
| workflow_template | varchar(64) | 如 `product_scene_v2` |
| workflow_version | varchar(32) | 工作流锁定版本 |
| candidate_count | integer | 生成数量 1–8 |
| status | varchar(24) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled`（参数草稿仅存 `media_gen_draft`，不在本表） |
| progress | integer | 0–100 |
| succeeded_count / failed_count | integer | 候选完成统计 |
| error_code / error_message | varchar(64) / text NULL | 失败原因 |
| idempotency_key | varchar(128) UNIQUE | 提交幂等键（重复提交不产生重复任务/素材） |
| agent_run_id | uuid NULL | 逻辑引用 |
| created_by | uuid | |
| created_at / started_at / finished_at | timestamptz | |

### 2.16 `product.media_gen_candidate`（素材候选）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| task_id | uuid FK → media_gen_task.id | |
| seq | integer | 候选序号 1..n |
| status | varchar(24) | `pending` / `generated`（待挑选）/ `compliance_failed` / `selected`（已选用入库）/ `rejected`（人工弃用）/ `failed` / `expired`（清理） |
| compliance_status | varchar(16) | `checking` / `passed` / `failed` |
| compliance_issues | jsonb | 违规项/说明 |
| object_ref | text NULL | 生成结果对象存储引用（图片/视频） |
| thumbnail_ref | text NULL | 缩略图引用 |
| width / height | integer NULL | 分辨率 |
| mime_type / size_bytes | varchar / bigint NULL | 文件信息 |
| prompt_used | text NULL | 规范化后的实际 prompt（可复现） |
| seed | bigint NULL | 随机种子 |
| duration_ms | integer NULL | 耗时 |
| error_code / error_message | varchar / text NULL | 失败原因 |
| retry_count | integer | 重试次数 |
| selected_asset_id | uuid NULL FK → asset.id | 选用后生成的素材资产 |
| selected_by / selected_at | uuid / timestamptz NULL | 人工选用留痕 |
| created_at / updated_at | timestamptz | |

- **候选不进入素材库，直到人工 `select`**；未选用候选按保留策略清理，不可被详情页/广告引用（AC-F4-04）。

### 2.17 `product.asset`（素材库资产）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `AST-1001` |
| asset_type | varchar(16) | `image` / `video` / `document` |
| source | varchar(24) | `media_gen`（素材生成选用）/ `manual_upload`（本地上传）/ `product_image`（商品图） |
| file_id | uuid | 逻辑引用 `platform.file`；对象存储文件 |
| object_ref | text | 冗余对象引用（便于展示） |
| thumbnail_ref | text NULL | 缩略图 |
| mime_type | varchar(64) | |
| size_bytes | bigint | |
| width / height / duration_ms | integer NULL | 媒体信息 |
| store_id | uuid NULL | 站点归属（素材生成指定站点时）；公司级素材可空 |
| compliance_status | varchar(16) | `pending` / `passed` / `failed` |
| compliance_issues | jsonb | 合规问题 |
| usage_scope | jsonb | 允许用途/来源任务/工作流版本/参考图/参数快照引用（可追溯） |
| status | varchar(16) | `active` / `archived` |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 索引：`(store_id, asset_type, status)`、`(source)`、`(file_id)`。已入库素材可被详情页/广告只读引用；`compliance_status=failed` 不允许被引用（`422 PRODUCT_ASSET_NOT_USABLE`）。

### 2.18 `product.product_asset`（商品-素材关联）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| spu_id | uuid FK | |
| sku_id | uuid NULL | 可选 SKU |
| asset_id | uuid FK → asset.id | |
| role | varchar(16) | `cover`（主图）/ `detail`（细节图）/ `scene`（场景图）/ `spec`（规格资料） |
| sort | integer | 排序 |
| created_at | timestamptz | |

- 唯一索引：`(spu_id, asset_id, role)`。

### 2.19 `product.listing`（商品×店铺 Listing）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| spu_id | uuid FK | 商品 |
| sku_id | uuid NULL | 默认 SKU（可选） |
| store_id | uuid NOT NULL | 目标店铺（站点） |
| content_draft_id | uuid NULL FK | 发布使用的详情页版本 |
| status | varchar(16) | `not_published`（未上架）/ `awaiting_approval`（待审批发布）/ `publishing`（发布中）/ `published`（已上架）/ `failed`（失败）/ `unpublished`（已下架） |
| previous_status | varchar(16) NULL | 进入 `awaiting_approval` 前的状态（首次发布为 `not_published`，更新已上架 Listing 为 `published`；审批拒绝时据此恢复） |
| platform | varchar(24) | `shopify` |
| platform_product_id | varchar(128) NULL | Shopify 商品 ID |
| platform_handle | varchar(256) NULL | 店铺 handle |
| platform_admin_url | text NULL | 后台链接（可复制） |
| failure_code / failure_message | varchar(64) / text NULL | 最近失败原因 |
| last_published_at / last_synced_at | timestamptz NULL | |
| published_by | uuid NULL | |
| created_at / updated_at | timestamptz | |
| version | integer | |

- 唯一索引：`(spu_id, store_id)`（识别已有 Listing，重复上架提示更新而非重复创建，AC-F5-01）；部分唯一 `(store_id, platform_product_id)`。
- 店铺未授权/连接异常时发布返回 `422 PRODUCT_STORE_NOT_CONNECTED`；限流/失败进入重试记录，不重复创建。

### 2.20 `product.listing_publish_record`（发布/重试记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| listing_id | uuid FK | |
| action | varchar(16) | `publish` / `retry` / `unpublish` / `sync` |
| attempt_no | integer | 第几次尝试 |
| idempotency_key | varchar(128) UNIQUE | 幂等键（防止重复创建外部 Listing） |
| status | varchar(16) | `awaiting_approval` / `queued` / `running` / `succeeded` / `failed` |
| request_summary | jsonb | 请求摘要（不存密钥） |
| response_summary | jsonb | 平台返回摘要（ID/状态） |
| error_code / error_message | varchar(64) / text NULL | 失败原因 |
| approval_id | uuid NULL | 批量/高风险上架审批（逻辑引用 platform.approval_request） |
| agent_run_id | uuid NULL | 逻辑引用 |
| operator_id | uuid | 操作人 |
| started_at / finished_at | timestamptz NULL | |
| created_at | timestamptz | |

### 2.21 `product.timeline_events`（对象时间线）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| entity_type | varchar(32) | `candidate` / `due_diligence` / `spu` / `content` / `media_task` / `listing` |
| entity_id | uuid | 对象 ID |
| event_type | varchar(64) | 如 `crawl.completed`、`ai.parsed`、`dedupe.passed`、`dd.ai_generated`、`dd.ops_submitted`、`catalog.saved`、`content.published`、`asset.selected`、`listing.published` |
| summary | varchar(512) | 展示摘要 |
| payload | jsonb | 附加上下文（引用/差异，脱敏） |
| actor_type | varchar(16) | `user` / `agent` / `system` |
| actor_id | uuid NULL | 用户/Agent 运行 |
| store_id | uuid NULL | 站点（用于 RLS/过滤） |
| created_at | timestamptz | |

- 索引：`(entity_type, entity_id, created_at)`、`(store_id, created_at)`。

### 2.22 `product.outbox_events`（Outbox）/ `product.event_inbox`

Outbox 表结构按 `../../data-model-conventions.md` 通用约定建表；生产事件清单见 `./api-design.md`。本域消费 `platform.approval.decided`（固定 `object_type='product.listing'`、`object_id=listing.id`），以及 `platform.approval.cancelled`/`platform.approval.expired`，按 `event_id` 写入 `product.event_inbox` 唯一去重，并通过 `listing_publish_record.approval_id` 定位本次发布记录：`approve` 驱动上架发布并推进 `listing.status`（`awaiting_approval → publishing`）；`reject`/`cancelled`/`expired` 置本次记录 `failed`/`cancelled` 并恢复 Listing 原状态（`previous_status`）后写时间线；按 `approval_id` 幂等。

---

---

## 3. 待确认项

1. 候选库是否按站点隔离：本文按公司级共享 + 可选 `target_store_id` 设计；若要求销售/运营严格只见本站点候选，需在 `candidate` 加 `store_id` 并调整 RLS（与 AC-NFR-01 核对）。
2. 商品图片/素材的 `file_id` 与 `asset_id` 关系：上传先落 `platform.file`，由商品域登记为 `asset`；商品主图是否直接复用 `asset` 待实现确认。
3. 素材生成工作流参数模板（`product_scene_v2` 等）注册表由平台/商品域维护尚未定；本文先以 `workflow_template + workflow_version` 字符串快照记录。
4. 详情页编辑器的 `body` 结构（blocks vs html）按 UI 实现确定，接口保留 jsonb 兼容。
5. 批量上架/审批阈值（几个店铺以上需要审批）待与产品/审批矩阵确认。
