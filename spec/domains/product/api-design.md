# 商品域（Product）API 设计

> 位置：`spec/domains/product/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F1–F5）、`../../domain-module-design.md`（4.1）、`../../agent-design.md`（5.1 Product Agent 子图）、`../../ui-draft/page-designs.md`（3.2 商品域）、`../../api-conventions.md`、`./data-model-design.md`
> 前端页面：`frontend/src/pages/product.tsx`
> 说明：本文定义 `/api/v1/product` API 接口、JSON 数据格式、错误码、事件与页面动作映射；表结构见 `./data-model-design.md`；通用 API 约定见 `../../api-conventions.md`。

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

## 2. 关键数据结构（JSON Schema 摘要）

### 2.1 `CrawlTaskCreateRequest`

```json
{
  "template_id": "uuid-or-null",
  "source_type": "meta_ad_library",
  "query": { "keyword": "protein powder", "country": "US", "language": "en", "active_days_min": 14, "creative_type": "all", "sort": "hot" },
  "max_items": 50,
  "dedupe_scope": "candidate_pool_and_batch",
  "low_confidence_threshold": "0.800",
  "duplicate_policy": "skip",
  "target_store_id": null,
  "save_as_template": false,
  "template_name": null
}
```

### 2.2 `MediaGenParams`（`product-media-gen` 全部参数）

```json
{
  "spu_id": "uuid",
  "store_id": "uuid-or-null",
  "core_selling_points": ["轻便", "耐用", "高性价比"],
  "product_details": "白色哑光外壳",
  "reference_images": [
    { "asset_id": "uuid", "role": "main", "is_primary": true },
    { "asset_id": "uuid", "role": "detail", "is_primary": false }
  ],
  "reference_usage": "subject_fidelity",
  "reference_strength": "0.65",
  "style_preset": "real_scene",
  "style_extra": "warm sunlight, cozy kitchen",
  "avoid_elements": ["文字乱码", "商品变形", "水印"],
  "background_type": "scene",
  "background_color": null,
  "background_scene": "明亮现代厨房台面，浅木纹，绿植点缀，柔和自然光",
  "composition": "center_whitespace",
  "asset_type": "image",
  "aspect_ratio": "1:1",
  "resolution": 1536,
  "count": 4,
  "workflow_template": "product_scene_v2",
  "workflow_version": "2.3.1"
}
```

- 枚举：`reference_usage`=`subject_fidelity|appearance_composition|style_transfer`；`style_preset`=`real_scene|minimal_studio|premium|ugc_mobile|infographic|holiday_promo`；`background_type`=`solid|scene|gradient|transparent|keep_original`；`composition`=`center_whitespace|image_left_text_right|image_right_text_left|full_bleed`；`asset_type`=`image|video`（video 为 P1）。
- 校验：`spu_id` 必填、参考图 1–5 张且首张为主参考、`count` 1–8、`background_color` 需合法 HEX 且仅 `solid/gradient` 生效、`background_scene` 仅 `scene` 生效；未选参考图 `422 PRODUCT_MEDIA_REF_IMAGE_REQUIRED`；未选商品 `422 PRODUCT_MEDIA_SPU_REQUIRED`；合规词检查失败 `422 PRODUCT_MEDIA_COMPLIANCE_FAILED`。

---

---

## 3. API 接口（`/api/v1/product`）

> 请求/响应均包统一信封；分页/过滤/幂等/版本见总纲。所有写操作需 `Idempotency-Key`（推荐）；需要审批的动作返回 `approval_id`。

### 3.1 抓取与候选

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/crawl-templates` | 模板列表 | `product:read` | `source_type,q,page` | 模板列表（含 query 摘要） |
| POST | `/crawl-templates` | 保存模板 | `product:write` | `name,source_type,query,max_items,...` | 模板对象 |
| DELETE | `/crawl-templates/{id}` | 删除模板 | `product:write` | — | 204 |
| POST | `/crawl-tasks` | 开始抓取并预览（异步） | `product:write` | `CrawlTaskCreateRequest` | `202 {task_id,status,poll_url}` |
| GET | `/crawl-tasks` | 最近任务列表 | `product:read` | `source_type,status,page` | 任务列表（stats/progress） |
| GET | `/crawl-tasks/{id}` | 任务详情/进度 | `product:read` | — | 任务 + steps + stats + 最近预览摘要 |
| POST | `/crawl-tasks/{id}/actions/cancel` | 取消任务 | `product:write` | — | 任务状态 `cancelled` |
| GET | `/crawl-tasks/{id}/preview` | 预览结果（待确认） | `product:read` | `page,decision` | 预览项（含 confidence/dedupe/decision） |
| POST | `/crawl-tasks/{id}/actions/confirm` | 确认入库选中项 | `product:write` | `{preview_item_ids: [...], decisions?: {id: "import"|"needs_review"|"skip"}}` | `{imported_count, needs_review_count, skipped_duplicate_count, candidates: [...]}` |
| POST | `/crawl-tasks/{id}/actions/discard` | 放弃预览结果 | `product:write` | — | 任务 `status=cancelled`、`stage=completed`/已清理预览 |
| GET | `/candidates` | 候选库列表 | `product:read` | `status,source_type,category,confidence_min,confidence_max,q,sort,page,page_size` | 分页候选 + 统计？统计单独字段见下 |
| GET | `/candidates/summary` | 候选库视图计数 | `product:read` | `q,source_type,category,confidence_min,confidence_max` | `{all,pending,needs_review,transferred,duplicate}` |
| GET | `/candidates/{id}` | 候选详情 | `product:read` | — | 候选 + `parsed_fields` + `field_confidence` + `sources[]` + `dedupe` + `related_dd` + `timeline[]` |
| POST | `/candidates/{id}/actions/transfer-to-dd` | 转尽调（创建/复用尽调草稿） | `product:dd` | `{target_store_id?}` | `{candidate, due_diligence}` |
| POST | `/candidates/{id}/actions/request-manual-review` | 转人工复核 | `product:write` | `{note?}` | 候选（`status=needs_review`） |
| POST | `/candidates/{id}/actions/mark-duplicate` | 标记重复 | `product:write` | `{matched_candidate_id?, note?}` | 候选（`status=duplicate`） |
| POST | `/candidates/actions/batch-transfer-dd` | 批量转尽调 | `product:dd` | `{ids: [...]}` | 批量结果 `[{id, ok, due_diligence_id?, code?}]` |
| POST | `/candidates/actions/batch-mark-duplicate` | 批量标记重复 | `product:write` | `{ids: [...], note?}` | 批量结果 |
| GET | `/candidates/{id}/raw-artifacts` | 原页面/快照引用 | `product:read` | — | 快照列表 + 可下载引用 |

**`POST /crawl-tasks` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "task_id": "0193f3a1-7c3e-7c1a-9b1e-2e3f4a5b6c7d",
    "code": "CR-20261118-001",
    "status": "queued",
    "poll_url": "/api/v1/product/crawl-tasks/0193f3a1-7c3e-7c1a-9b1e-2e3f4a5b6c7d"
  },
  "request_id": "req_01J8Z9...",
  "trace_id": "4bf92f35..."
}
```

**`GET /candidates` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [
      {
        "id": "0193f3a1-7c3e-7c1a-9b1e-000000001005",
        "code": "C-1005",
        "title": "Example E",
        "source_type": "meta_ad_library",
        "frame_label": "meta_ad_library",
        "source_label": "Meta 广告库",
        "thumbnail_url": "https://cdn.example.com/thumb/c-1005.jpg",
        "price_amount": "29.99",
        "currency": "USD",
        "category": "家居",
        "confidence": "0.940",
        "status": "pending",
        "dedupe_status": "new",
        "source_url": "https://example.com/products/e",
        "crawl_task_id": "0193f3a1-7c3e-7c1a-9b1e-2e3f4a5b6c7d",
        "created_at": "2026-11-18T10:20:00Z",
        "updated_at": "2026-11-18T10:20:00Z"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 9,
    "has_next": false
  },
  "request_id": "req_01J8Z9...",
  "trace_id": "4bf92f35..."
}
```

**`POST /crawl-tasks/{id}/actions/confirm` 请求/响应示例**

```json
// Request
{ "preview_item_ids": ["uuid-1", "uuid-2", "uuid-3"], "decisions": { "uuid-2": "needs_review" } }
// Response data
{
  "task_id": "uuid",
  "status": "succeeded",
  "stage": "completed",
  "imported_count": 2,
  "needs_review_count": 1,
  "skipped_duplicate_count": 0,
  "candidates": [
    { "id": "uuid", "code": "C-1005", "title": "Example E", "status": "pending", "confidence": "0.940" }
  ]
}
```

### 3.2 尽调

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/due-diligences` | 尽调历史列表 | `product:read` | `status,candidate_id,q,sort,page` | 分页尽调（code/candidate/score/gross/price/conclusion/status/updated_at） |
| GET | `/due-diligences/summary` | 历史记录计数 | `product:read` | `q` | `{all,draft,pending_confirm,in_library,returned}` |
| POST | `/due-diligences` | 从候选开始尽调（幂等） | `product:dd` | `{candidate_id, target_store_id?}` | 尽调草稿（若已有草稿则返回现有） |
| GET | `/due-diligences/{id}` | 尽调详情 | `product:read` | — | 全量字段 + AI/运营建议 + 风险检查 + 时间线 |
| PATCH | `/due-diligences/{id}` | 保存输入/运营建议 | `product:dd` | `product_cost,logistics_cost,sale_price,target_roas,platform_fee_pct,refund_rate_pct,ops_suggestion,version` | 重算后的尽调 |
| POST | `/due-diligences/{id}/actions/generate-ai` | 生成 AI 建议（异步/Agent） | `product:dd` | `{force?: false}` | `202 {run_id, task_id, status, poll_url}` 或已有建议；轮询 `poll_url`（通常为 `/api/v1/agent/runs/{run_id}`）或 `GET /due-diligences/{id}` |
| POST | `/due-diligences/{id}/actions/save-draft` | 保存草稿 | `product:dd` | `{ops_suggestion?: {conclusion, note}, version}` | 尽调（`status=draft`） |
| POST | `/due-diligences/{id}/actions/submit` | 提交尽调确认 | `product:dd` | `{version}`（校验成本/售价等必填） | 尽调 `draft → pending_confirm`，发 `product.due_diligence.completed` |
| POST | `/due-diligences/{id}/actions/return-to-candidate` | 退回候选 | `product:dd` | `{reason, version}` | 尽调（`status=returned`）+ 候选恢复可处理 |
| POST | `/due-diligences/{id}/actions/save-to-library` | 按建议保存到公司商品库（仅 `pending_confirm` 可入） | `product:dd` | `{skus?: [{code, attributes, cost_baseline, suggested_price}], confirm_ai_unavailable?, version}` | `{due_diligence, spu, skus, provenance}` |
| POST | `/due-diligences/{id}/actions/adopt-suggested-price` | 采纳建议售价（便捷） | `product:dd` | `version` | 更新 `sale_price` 后的尽调 |
| GET | `/due-diligences/{id}/evidence` | AI 依据/原始依据 | `product:read` | — | `{evidence[], model_version, prompt_version, agent_run_id, artifacts[]}` |

**`POST /due-diligences/{id}/actions/save-to-library` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "due_diligence": {
      "id": "uuid-dd-2004",
      "code": "DD-2004",
      "status": "in_library",
      "ops_suggestion": { "conclusion": "shelvable", "note": "可上架" },
      "saved_to_spu_id": "uuid-spu-1001"
    },
    "spu": {
      "id": "uuid-spu-1001",
      "code": "SPU-1001",
      "name": "Example A",
      "source_type": "dd_import",
      "source_dd_id": "uuid-dd-2004",
      "status": "normal",
      "cost_price": "6.8000",
      "suggested_price": "21.9900",
      "currency": "USD"
    },
    "skus": [
      { "id": "uuid-sku-001", "code": "SKU-001", "spu_id": "uuid-spu-1001", "cost_baseline": "6.8000", "suggested_price": "21.9900" }
    ],
    "provenance": {
      "source_type": "dd_import",
      "source_dd_id": "uuid-dd-2004",
      "uploaded_by": "uuid-user",
      "uploaded_at": "2026-11-18T10:30:00Z"
    }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

- 门禁错误：未完成尽调不允许入商品库（`422 PRODUCT_DD_NOT_COMPLETED`）；运营结论非 `shelvable`（`422 PRODUCT_DD_NOT_SHELVABLE`）；SKU 重复（`409 PRODUCT_SKU_DUPLICATE`）；字段非法（`400 VALIDATION_ERROR`）。

### 3.3 公司商品库

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/products` | 商品库列表 | `product:read` | `q,source_type,status,page,page_size` | 分页 SPU（含 sku 数、站点数、素材数、关联尽调） |
| POST | `/products/manual-uploads` | 手动上传自主研发商品（直传，留痕） | `product:catalog` | `{name,category,brand,supplier,sku_code,cost_price,suggested_price,core_selling_points,reason,files:[{file_id,role}]}`（`reason` 必填，写 `catalog_provenance.reason`） | `201 {spu,skus,provenance}` |
| GET | `/products/{id}` | 商品详情 | `product:read` | — | SPU + SKUs + 来源留痕 + 素材 + 关联尽调 + 时间线 |
| PATCH | `/products/{id}` | 编辑商品主数据 | `product:catalog` | 可改字段 + `version` | SPU |
| GET | `/products/{id}/provenance` | 来源/上传留痕 | `product:read` | — | 留痕列表 |
| GET | `/products/{id}/assets` | 商品素材 | `product:read` | `role` | 素材列表 |
| POST | `/products/{id}/assets` | 关联已入库素材 | `product:catalog` | `{asset_ids:[...], role, sort?}` | 关联结果 |
| GET | `/products/{id}/skus` | SKU 列表 | `product:read` | — | SKU 列表 |
| POST | `/products/{id}/skus` | 新增 SKU | `product:catalog` | SKU 字段 | `201 SKU` |

**`POST /products/manual-uploads` 请求示例**

```json
{
  "name": "自主研发新品 A",
  "category": "家居",
  "brand": "自有品牌",
  "supplier": "自有工厂",
  "sku_code": "SKU-OWN-001",
  "cost_price": "6.80",
  "suggested_price": "19.99",
  "core_selling_points": ["轻便", "耐用", "适合家庭场景"],
  "reason": "自主研发，免尽调直传",
  "files": [
    { "file_id": "uuid-file-1", "role": "cover" },
    { "file_id": "uuid-file-2", "role": "detail" }
  ]
}
```

- 响应：`201`；`data: {spu, skus, provenance}`（`source_type="manual_upload"`，`provenance.uploaded_by/uploaded_at/reason` 必填）；字段非法 `400`；SKU 冲突 `409 PRODUCT_SKU_DUPLICATE`。

### 3.4 站点 SEO 与详情页

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/sites/{store_id}/seo` | 读取站点 SEO | `product:read` | — | SEO 配置（未配置返回 `404 PRODUCT_SITE_SEO_NOT_FOUND`） |
| PUT | `/sites/{store_id}/seo` | 配置/更新站点 SEO | `product:write` | locale/site_name/title_template/description_template/keywords/compliance_words/default_aspect_ratio/timezone | SEO 配置 |
| GET | `/products/{id}/contents` | 商品各站点详情页列表 | `product:read` | `store_id,status` | 内容草稿列表 |
| POST | `/products/{id}/contents` | 创建/生成站点化详情页草稿 | `product:write` | `{store_id, instructions?, use_assets?: [...]}` | `201` 同步返回草稿（MVP 不提供 202 异步分支；返回 `revision`） |
| GET | `/contents/{id}` | 详情页详情 | `product:read` | — | 内容 + checks + referenced assets + AI meta |
| PATCH | `/contents/{id}` | 人工编辑草稿（清空既有 checks） | `product:write` | `title, body, seo, version` | 更新后的草稿；`checks` 清空或标记过期，须重新执行 `check` 后才能发布（编辑后不视为 AI 草稿） |
| POST | `/contents/{id}/actions/check` | 重新执行 SEO/合规检查 | `product:write` | — | checks 结果 |
| POST | `/contents/{id}/actions/publish` | 人工确认发布 | `product:publish` | `{confirmed: true, note?, version}` | 草稿 `status=published` + 时间线 |

**`POST /products/{id}/contents` 响应示例（同步模式）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-content-1",
    "spu_id": "uuid-spu-1001",
    "store_id": "uuid-s01",
    "store_code": "S01",
    "revision": 1,
    "status": "generated",
    "title": "Example A - Lightweight Home Essential | S01",
    "body": { "blocks": [{ "type": "hero", "asset_id": "uuid-asset-cover", "text": "..." }] },
    "seo": { "title": "Example A ...", "description": "...", "keywords": ["example", "home"], "slug": "example-a" },
    "referenced_asset_ids": ["uuid-asset-cover", "uuid-asset-detail"],
    "checks": {
      "seo": { "status": "passed", "issues": [] },
      "compliance": { "status": "passed", "issues": [] },
      "rules_version": "compliance@1.0",
      "checked_at": "2026-11-18T10:40:00Z"
    },
    "generated_by_ai": true,
    "ai_meta": { "model_version": "gpt-x-2026-11", "prompt_version": "content_draft@1.1.0", "confidence": "0.84", "agent_run_id": "uuid-run" },
    "created_at": "2026-11-18T10:40:00Z"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

- 错误：SEO 未配置 `422 PRODUCT_SITE_SEO_NOT_CONFIGURED`；合规未通过 `422 PRODUCT_CONTENT_COMPLIANCE_FAILED`；未人工确认 `422 PRODUCT_CONTENT_CONFIRM_REQUIRED`。

### 3.5 素材生成与素材库

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/assets` | 素材库列表 | `product:read` | `store_id,asset_type,source,spu_id,status,page` | 分页素材 |
| POST | `/assets` | 注册上传素材（先经 platform 上传取 file_id） | `product:write` | `{file_id, asset_type, store_id?, role?, spu_id?, sku_id?}` | `201 asset` |
| PATCH | `/assets/{id}` | 归档/元数据修改 | `product:write` | `status,usage_scope,version` | asset |
| GET | `/media-gen/drafts` | 参数草稿列表 | `product:read` | `spu_id,store_id` | 草稿列表 |
| POST | `/media-gen/drafts` | 保存参数草稿 | `product:write` | `{spu_id,store_id,params}` | 草稿 |
| GET | `/media-gen/drafts/{id}` | 参数草稿详情 | `product:read` | — | 草稿 |
| POST | `/media-gen/tasks` | 提交素材生成（ComfyUI 异步） | `product:write` | `MediaGenParams`（`draft_id` 可选） | `202 {task_id,status,queue:"product.media",poll_url}` |
| GET | `/media-gen/tasks` | 任务列表 | `product:read` | `spu_id,store_id,status,page` | 分页任务 |
| GET | `/media-gen/tasks/{id}` | 任务详情/进度/候选 | `product:read` | — | 任务 + progress + candidates[] |
| POST | `/media-gen/tasks/{id}/actions/cancel` | 取消任务 | `product:write` | — | 任务（`cancelled`）；已选用/完成候选不受影响 |
| POST | `/media-gen/candidates/{candidate_id}/actions/retry` | 单候选重试 | `product:write` | — | 新候选/任务进度 |
| POST | `/media-gen/candidates/{candidate_id}/actions/select` | 人工「选用入库」 | `product:asset_select` | `{spu_id?, role?, store_id?}` | `{candidate, asset}` |
| POST | `/media-gen/candidates/{candidate_id}/actions/reject` | 人工弃用候选 | `product:write` | `{reason?}` | 候选（`rejected`） |
| POST | `/media-gen/ai-suggest` | AI 参数/风格建议（R1，只读建议） | `product:read` | `{spu_id,store_id?,current_params?}` | `{suggestion, evidence[], confidence, model_version, prompt_version}` |
| DELETE | `/media-gen/tasks/{id}` | 删除草稿/已取消任务 | `product:write` | — | 204 |

**`POST /media-gen/tasks` 请求示例**

```json
{
  "spu_id": "uuid-spu-1001",
  "store_id": "uuid-s01",
  "core_selling_points": ["轻便", "耐用", "高性价比"],
  "product_details": "白色哑光外壳",
  "reference_images": [
    { "asset_id": "uuid-asset-main", "role": "main", "is_primary": true },
    { "asset_id": "uuid-asset-detail", "role": "detail", "is_primary": false }
  ],
  "reference_usage": "subject_fidelity",
  "reference_strength": "0.65",
  "style_preset": "real_scene",
  "style_extra": "warm sunlight, cozy kitchen",
  "avoid_elements": ["文字乱码", "商品变形", "水印"],
  "background_type": "scene",
  "background_scene": "明亮现代厨房台面，浅木纹，绿植点缀，柔和自然光",
  "composition": "center_whitespace",
  "asset_type": "image",
  "aspect_ratio": "1:1",
  "resolution": 1536,
  "count": 4,
  "workflow_template": "product_scene_v2",
  "workflow_version": "2.3.1"
}
```

**`GET /media-gen/tasks/{id}` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-task",
    "spu_id": "uuid-spu-1001",
    "store_id": "uuid-s01",
    "status": "succeeded",
    "progress": 100,
    "queue": "product.media",
    "workflow_template": "product_scene_v2",
    "workflow_version": "2.3.1",
    "candidate_count": 4,
    "succeeded_count": 4,
    "failed_count": 0,
    "candidates": [
      {
        "id": "uuid-cand-1",
        "seq": 1,
        "status": "generated",
        "compliance_status": "passed",
        "object_ref": "s3://media/candidates/1.png",
        "thumbnail_ref": "s3://media/candidates/1-thumb.jpg",
        "width": 1536,
        "height": 1536,
        "selected_asset_id": null,
        "selected_at": null
      }
    ],
    "started_at": "2026-11-18T10:50:00Z",
    "finished_at": "2026-11-18T10:51:20Z",
    "created_at": "2026-11-18T10:50:00Z"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /media-gen/candidates/{id}/actions/select` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "candidate": { "id": "uuid-cand-1", "status": "selected", "selected_asset_id": "uuid-asset-9", "selected_by": "uuid-user", "selected_at": "2026-11-18T10:55:00Z" },
    "asset": {
      "id": "uuid-asset-9",
      "code": "AST-1001",
      "asset_type": "image",
      "source": "media_gen",
      "store_id": "uuid-s01",
      "file_id": "uuid-file-9",
      "object_ref": "s3://media/assets/1.png",
      "compliance_status": "passed",
      "status": "active",
      "created_at": "2026-11-18T10:55:00Z"
    }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

- 错误码：未选商品 `422 PRODUCT_MEDIA_SPU_REQUIRED`；未选参考图 `422 PRODUCT_MEDIA_REF_IMAGE_REQUIRED`；参考图 >5 或格式不支持 `422 PRODUCT_MEDIA_REF_IMAGE_LIMIT`；背景色非法 `400 VALIDATION_ERROR`；数量越界 `400 VALIDATION_ERROR`；合规失败 `422 PRODUCT_MEDIA_COMPLIANCE_FAILED`；重复提交 `Idempotency-Key` 复用返回首次任务。

### 3.6 上架（Listing）

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/listings` | 商品×店铺矩阵/列表 | `product:read` | `spu_ids` 或 `q,store_id,status,page` | 矩阵行 `{spu, listings:[{store_id,store_code,status,failure_message,...}]}` |
| POST | `/listings/publish` | 发布/更新 Listing | `product:listing` | `{spu_id, store_id, content_draft_id?, mode:"publish"|"update"}` 或 `{spu_id, items:[{store_id, content_draft_id?}], mode}`（服务端校验每个 `content_draft` 的 `spu_id/store_id` 与目标站点一致；省略时取该站点最新已发布草稿） | 逐站点结果 `[{store_id, listing_id, record_id, status, approval_id?}]`；批量/高风险需审批 |
| POST | `/listings/{id}/actions/retry` | 失败重试 | `product:listing` | 幂等键 | 新 `publish_record`，不创建重复 Listing |
| POST | `/listings/{id}/actions/unpublish` | 下架 | `product:listing` | `{reason?, confirm:true}` | 新记录 + 状态 `unpublished` |
| GET | `/listings/{id}` | Listing 详情 | `product:read` | — | Listing + 平台引用 + 最近记录 |
| GET | `/listings/{id}/records` | 发布记录 | `product:read` | `page` | 发布/重试记录列表 |

**`POST /listings/publish` 请求示例**

```json
{
  "spu_id": "uuid-spu-1001",
  "items": [
    { "store_id": "uuid-s01", "content_draft_id": "uuid-content-s01" },
    { "store_id": "uuid-s02" }
  ],
  "mode": "publish"
}
```

**响应示例（部分需要审批时）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "results": [
      { "store_id": "uuid-s01", "store_code": "S01", "listing_id": "uuid-listing-1", "record_id": "uuid-rec-1", "status": "queued" },
      { "store_id": "uuid-s02", "store_code": "S02", "listing_id": "uuid-listing-2", "record_id": "uuid-rec-2", "status": "awaiting_approval", "approval_id": "uuid-ap-1" }
    ],
    "approval_ids": ["uuid-ap-1"]
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

- 错误：店铺未授权/连接异常 `422 PRODUCT_STORE_NOT_CONNECTED`；商品缺详情页或素材 `422 PRODUCT_LISTING_CONTENT_REQUIRED`；重复上架提示已有 Listing 并转为 `mode=update`；`409 PRODUCT_LISTING_VERSION_CONFLICT`。

---

---

## 4. 错误码（域内）

| 错误码 | HTTP | 含义 |
|---|---|---|
| `PRODUCT_CRAWL_SOURCE_INVALID` | 400 | 来源类型/查询条件不合法 |
| `PRODUCT_META_EMPTY_SUSPECTED` | 422 | Meta 广告库返回空，需人工确认非「无广告」 |
| `PRODUCT_SELLERSPRITE_QUOTA_EXCEEDED` | 422 | 卖家精灵配额/密钥异常 |
| `PRODUCT_CANDIDATE_NOT_FOUND` | 404 | 候选不存在 |
| `PRODUCT_CANDIDATE_DUPLICATE` | 409 | 候选重复（已有候选） |
| `PRODUCT_CANDIDATE_INVALID_STATE` | 422 | 候选当前状态不允许该操作（如重复/已转尽调） |
| `PRODUCT_DD_NOT_FOUND` | 404 | 尽调不存在 |
| `PRODUCT_DD_NOT_COMPLETED` | 422 | 尽调未完成（未处于 `pending_confirm`）不允许入商品库 |
| `PRODUCT_DD_INVALID_STATE` | 422 | 尽调状态不允许当前操作 |
| `PRODUCT_DD_NOT_SHELVABLE` | 422 | 运营结论非「可上架」 |
| `PRODUCT_DD_OPS_CONCLUSION_REQUIRED` | 422 | 缺少运营结论 |
| `PRODUCT_DD_COST_MISSING` | 422 | 成本/售价缺失 |
| `PRODUCT_SKU_DUPLICATE` | 409 | SKU 重复冲突 |
| `PRODUCT_PRODUCT_NOT_FOUND` | 404 | SPU 不存在 |
| `PRODUCT_SITE_SEO_NOT_FOUND` | 404 | 站点 SEO 配置不存在 |
| `PRODUCT_SITE_SEO_NOT_CONFIGURED` | 422 | 站点 SEO 未配置 |
| `PRODUCT_CONTENT_NOT_FOUND` | 404 | 详情页草稿不存在 |
| `PRODUCT_CONTENT_COMPLIANCE_FAILED` | 422 | 合规/SEO 未通过，禁止发布 |
| `PRODUCT_CONTENT_CONFIRM_REQUIRED` | 422 | 需人工确认后发布 |
| `PRODUCT_MEDIA_SPU_REQUIRED` | 422 | 未选关联商品 |
| `PRODUCT_MEDIA_REF_IMAGE_REQUIRED` | 422 | 未选参考图 |
| `PRODUCT_MEDIA_REF_IMAGE_LIMIT` | 422 | 参考图超限/格式不支持 |
| `PRODUCT_MEDIA_COMPLIANCE_FAILED` | 422 | 素材内容合规未通过（幂等重放不产生新错误码：返回首次结果 + 响应头 `Idempotent-Replayed: true`） |
| `PRODUCT_ASSET_NOT_FOUND` | 404 | 素材不存在 |
| `PRODUCT_ASSET_NOT_USABLE` | 422 | 素材未入库/合规未通过，不可引用 |
| `PRODUCT_LISTING_NOT_FOUND` | 404 | Listing 不存在 |
| `PRODUCT_STORE_NOT_CONNECTED` | 422 | 店铺未授权或连接异常 |
| `PRODUCT_LISTING_CONTENT_REQUIRED` | 422 | 缺少已发布详情页/必要素材 |
| `PRODUCT_LISTING_VERSION_CONFLICT` | 409 | Listing 并发更新冲突（`version` 不匹配） |
| `PRODUCT_APPROVAL_REQUIRED` | 422 | 需要审批（未通过前不得发布） |

---

---

## 5. 事件（Outbox，生产）

| 事件 | 触发 | payload 关键字段 |
|---|---|---|
| `product.crawl.preview_ready` | 抓取+解析+去重完成 | `task_id, source_type, stats, preview_count, error_code?` |
| `product.candidate.imported` | 确认入库/自动入库 | `candidate_id, code, source_type, confidence, dedupe_key` |
| `product.candidate.duplicate_skipped` | 去重跳过 | `task_id, dedupe_key, source_type, source_url, matched_candidate_id` |
| `product.due_diligence.completed` | 尽调提交确认（`draft → pending_confirm`，仅此触发） | `dd_id, code, candidate_id, status, conclusion, suggested_price` |
| `product.product.created` | 尽调导入/手动上传成功 | `spu_id, code, source_type, sku_codes[], source_dd_id?` |
| `product.content.generated` | 详情页草稿生成 | `content_id, spu_id, store_id, revision, status` |
| `product.content.published` | 详情页人工确认发布 | `content_id, spu_id, store_id, revision, published_by` |
| `product.media.task_finished` | 素材任务完成/部分失败 | `task_id, spu_id, store_id, status, succeeded_count, failed_count` |
| `product.assets.selected` | 素材候选选用入库 | `asset_id, candidate_id, task_id, spu_id, store_id` |
| `product.listing.published` | Listing 发布成功 | `listing_id, spu_id, store_id, platform_product_id, record_id` |
| `product.listing.failed` | 发布失败 | `listing_id, spu_id, store_id, record_id, error_code, retryable` |

- 消费事件：`platform.approval.decided`（固定 `object_type='product.listing'`、`object_id=listing.id`，按 `approval_id` 幂等，先写 `product.event_inbox`，通过 `listing_publish_record.approval_id` 定位本次记录）：`approve` 时推进 Listing `awaiting_approval → publishing` 并执行平台发布流程；`reject` 时仅将本次 `listing_publish_record.status → failed`，并将 Listing 恢复为 `previous_status`（首次发布为 `not_published`，更新已上架 Listing 仍为 `published`）并写 `failure_code/failure_message` 与时间线，允许重新 `publish`/`retry`。`platform.approval.cancelled`/`platform.approval.expired` 同样按 `record.approval_id` 匹配后置记录 `failed`/`cancelled`、Listing 恢复 `previous_status` 并写时间线。`transfer` 仅由 `platform.approval.transferred` 记录时间线，不在 `decided` 处理。
- 所有事件消费幂等键示例：`candidate_imported:{candidate_id}`、`listing_published:{listing_id}:{published_at}`；消费者按 Schema 版本兼容（`version` 字段）。

---

---

## 6. 页面动作 ↔ API 映射（前端对照）

| 前端动作 | 页面 | API |
|---|---|---|
| 开始抓取并预览 | 商品抓取动作 | `POST /crawl-tasks`，轮询 `GET /crawl-tasks/{id}` |
| 确认入库 N 条 | 商品抓取动作 | `POST /crawl-tasks/{id}/actions/confirm` |
| 保存模板 / 批量导入链接 | 商品抓取动作 | `POST /crawl-templates` / `POST /crawl-tasks`（query.urls 多 URL） |
| 候选库 tab/筛选/搜索 | 商品候选库 | `GET /candidates`、`GET /candidates/summary` |
| 转尽调 / 批量转尽调 | 商品候选库、候选详情 | `POST /candidates/{id}/actions/transfer-to-dd` / `POST /candidates/actions/batch-transfer-dd` |
| 转人工复核 / 标记重复 | 商品候选库、候选详情 | `POST /candidates/{id}/actions/request-manual-review` / `mark-duplicate` |
| 尽调表单实时测算 | 尽调 | 前端本地即时计算；保存走 `PATCH /due-diligences/{id}` / `save-draft`，服务端重算校验 |
| 采纳建议售价 | 尽调 | `POST /due-diligences/{id}/actions/adopt-suggested-price` |
| 根据建议保存到商品库 | 尽调/尽调详情 | `POST /due-diligences/{id}/actions/save-to-library` |
| 手动上传商品 | 手动上传商品 | `POST /products/manual-uploads`（文件先走 `/api/v1/platform/files`） |
| 生成详情页 / 确认发布 | 详情页 | `POST /products/{id}/contents`、`POST /contents/{id}/actions/publish` |
| 素材生成 / 选用入库 | 素材生成 | `POST /media-gen/tasks`、`GET /media-gen/tasks/{id}`、`POST /media-gen/candidates/{id}/actions/select` |
| 上架 / 重试 / 下架 | 上架 | `POST /listings/publish`、`/listings/{id}/actions/retry`、`/unpublish` |

---

---

## 7. 待确认项

1. 候选库是否按站点隔离：本文按公司级共享 + 可选 `target_store_id` 设计；若要求销售/运营严格只见本站点候选，需在 `candidate` 加 `store_id` 并调整 RLS（与 AC-NFR-01 核对）。
2. 商品图片/素材的 `file_id` 与 `asset_id` 关系：上传先落 `platform.file`，由商品域登记为 `asset`；商品主图是否直接复用 `asset` 待实现确认。
3. 素材生成工作流参数模板（`product_scene_v2` 等）注册表由平台/商品域维护尚未定；本文先以 `workflow_template + workflow_version` 字符串快照记录。
4. 详情页编辑器的 `body` 结构（blocks vs html）按 UI 实现确定，接口保留 jsonb 兼容。
5. 批量上架/审批阈值（几个店铺以上需要审批）待与产品/审批矩阵确认。
