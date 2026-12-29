# 步骤 01 子计划：选品 / 尽调 / 公司商品库 / 站点 SEO

## 1. 目标

交付 F1/F2/F3 全链路后端服务与 API：四渠道选品抓取→预览→确认→候选库；候选转尽调→测算→AI/运营建议→提交→保存商品库；手动上传直传；站点 SEO 配置。

## 2. 依据

- **PRD F1**：Meta 广告库/卖家精灵/单链接/竞品列表页；原始响应留存；AI 解析置信度；`dedupe_key` 去重（重复不保存、记录 `matched_candidate_id`）；低置信 `needs_review`；任务摘要（新增/重复跳过/失败/待确认）；Meta 空结果不得判无广告（`PRODUCT_META_EMPTY_SUSPECTED`）。
- **PRD F2**：成本/物流/售价/ROAS/费率/退款率 → 毛利/净利/净利率/保本 ROAS/广告费；AI 建议含依据/置信度/风险/侵权初筛声明；AI 与运营建议并存；成本/售价缺失不得完成；重复尽调生成新版本；保存商品库要求 `pending_confirm` + 运营结论 shelvable。
- **PRD F3**：外部商品必须有已完成尽调；自主研发直传免尽调但留上传人/时间/原因/文件；SKU 冲突提示。
- **前端设计 3.2**：商品抓取动作（来源差异化条件/配额/任务进度/预览确认/最近任务/保存模板/批量导入链接）、候选库（视图漏斗/搜索/筛选/批量转尽调/标记重复/候选快览）、候选详情（来源快照/字段置信度/去重/时间线/关联尽调）、尽调（实时测算/AI 建议/运营建议/采纳建议售价/退回）、尽调历史/详情、商品库/手动上传/商品详情。
- **API**：`../api-design.md` §3.1 抓取与候选、§3.2 尽调、§3.3 公司商品库、§3.4 站点 SEO、§4 错误码、§5 事件。
- **实现方案**：`../implementation-design.md` §3.4.1/3.4.2、§4.5.1/4.5.2、`calc.py`/`dedupe.py` 口径。

## 3. 交付物与文件

- 服务：`app/services/{common,calc,crawl,candidates,due_diligence,catalog}.py`
- 抓取适配器：`app/adapters/crawl.py`（`single_url`、`meta_ad_library`、`sellersprite`、`competitor_list_page`；本地确定性 demo 适配器可替换）
- API：`app/api/{crawl,candidates,due_diligence,catalog}.py`（含 `/api/v1/product/sites/{store_id}/seo`）
- 依赖步骤 00：`ActorContext/ensure_site_access`、`DomainError`、`ok`、模型与 schemas。

## 4. 关键实现要点

1. **任务状态机**：`queued→running(parsing→deduping→preview_ready→awaiting_confirm)→succeeded/completed`；失败 `failed`，取消/放弃 `cancelled`；`awaiting_confirm` 不占 worker 且 reaper 不误杀；确认入库后 `status=succeeded, stage=completed`。
2. **确认入库**：逐预览项二次去重，重复写 `candidate_dedupe_log(outcome=skipped_duplicate)` + 发射 `product.candidate.duplicate_skipped`；新项创建 Candidate、CandidateSource、DedupeLog，写 `product.candidate.imported`；重复请求幂等重放。
3. **尽调计算**：`calculate_dd` 单一实现（输入缺失派生 NULL；`gross/fee/refund/contribution/ad_cost/net/margin/breakeven`）；PATCH/save-draft 重算；submit 校验必填并发射 `product.due_diligence.completed`；save-to-library 生成 SPU+SKU+Provenance，发射 `product.product.created`，已 `in_library` 幂等返回。
4. **站点 SEO**：GET 未配置返回 `PRODUCT_SITE_SEO_NOT_FOUND`；生成内容时未配置返回 `PRODUCT_SITE_SEO_NOT_CONFIGURED`；`store_code` 可由 `store-s01` → `S01`（后续可接 platform_stub）。
5. **事件/时间线**：写操作同事务写 TimelineEvent 与 OutboxEvent（`product.crawl.requested/preview_ready/failed`、`product.candidate.imported/duplicate_skipped`、`product.due_diligence.completed`、`product.product.created`）。
6. **站点范围**：store 级资源（target_store_id、SiteSeo、DD target）用 `ensure_site_access` 校验，越权 403 `SITE_SCOPE_DENIED`。

## 5. 验收

- 抓取 demo 来源→任务 awaiting_confirm→preview→confirm→candidates；同查询再次抓取重复 skipped；低置信项 needs_review。
- 尽调创建→PATCH 输入→派生计算正确→save-draft(ops shelvable)→submit→save-to-library 生成 SPU/SKU/Provenance；未完成/非 shelvable 拒绝；SKU 重复 409。
- 手动上传 reason 必填、留痕完整；站点 SEO GET/PUT 正常；受限站点头访问他站 403。
- 所有 API 包统一 `{code,message,data,request_id,trace_id}` 信封；`uv run python -m compileall -q app` 通过。
