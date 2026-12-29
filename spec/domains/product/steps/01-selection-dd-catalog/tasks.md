# 步骤 01 子任务：T1-SELECTION-DD-CATALOG

> 子代理：**F-SelectionDD**；子计划：`./plan.md`；状态文件：`./status.md`；依赖：步骤 00 完成
> 文件所有权：仅写 `app/services/{common,calc,crawl,candidates,due_diligence,catalog}.py`、`app/adapters/crawl.py`、`app/api/{crawl,candidates,due_diligence,catalog}.py` 与相关 README；不改 `main.py`/tests/步骤 00 文件。

## 子任务清单

- [x] **T1.1 common 工具**：`services/common.py`：`utcnow`/`new_id`/`next_code`/`get_or_404`/`add_timeline`/`emit_event`/`normalize_url`/`sha256_json`/`make_dedupe_key`。
- [x] **T1.2 尽调计算**：`services/calc.py`：`calculate_dd(inputs)`。
- [x] **T1.3 抓取适配器**：`adapters/crawl.py`：`FetchedItem`、`ADAPTERS/get_adapter/register_adapter`；`single_url`（httpx + SSRF 私网拦截 + title/og:price/og:image 解析）；`meta_ad_library`（demo 4 条 confidence 0.94/0.91/0.62/0.95、稳定 source_item_id）、`sellersprite`（demo 2 条）、`competitor_list_page`（urls→条目）。
- [x] **T1.4 抓取任务服务**：`services/crawl.py`：模板 CRUD；`create_task`（幂等键/模板合并/outbox `product.crawl.requested`）；`process_task(task_id)`（独立 Session；抓取→CrawlArtifact→CrawlPreviewItem→去重→stats→stage awaiting_confirm；错误→failed + outbox `product.crawl.failed`；meta 空 `PRODUCT_META_EMPTY_SUSPECTED`）；list/get/preview；`confirm_task`（事务入库、唯一冲突兜底、重复 skip、低置信 needs_review、幂等重放、outbox）；`cancel_task`/`discard_task`/`list_raw_artifacts`。
- [x] **T1.5 候选库服务**：`services/candidates.py`：list（筛选/排序/分页）/summary/详情（sources/dedupe/related_dd/timeline）/transfer_to_dd/request_manual_review/mark_duplicate/batch_transfer_to_dd/batch_mark_duplicate/raw_artifacts。
- [x] **T1.6 尽调服务**：`services/due_diligence.py`：`create_from_candidate`（revision+is_latest+候选 transferred）、create/list/summary/get/patch/save-draft/submit/return_to_candidate/adopt_suggested_price/evidence/save_to_library/save_ai_suggestion；门禁与错误码按 API 文档；outbox `product.due_diligence.completed` / `product.product.created`。
- [x] **T1.7 公司商品库与站点 SEO 服务**：`services/catalog.py`：导出 `spu_brief/sku_to_dict/provenance_to_dict/asset_to_dict`；manual_upload（reason 必填、SKU 冲突 `PRODUCT_SKU_DUPLICATE`、留痕）；products list/detail/patch/provenance/assets/link/skus/add_sku；site SEO get（404 `PRODUCT_SITE_SEO_NOT_FOUND`）/upsert。
- [x] **T1.8 API 路由**：`api/crawl.py`、`api/candidates.py`、`api/due_diligence.py`、`api/catalog.py`：覆盖 `api-design.md` 所列端点（抓取模板/任务/预览/确认/取消/放弃/raw；候选列表/统计/详情/转尽调/人工复核/标重/批量/raw；尽调列表/统计/创建/详情/PATCH/generate-ai/save-draft/submit/return/save-to-library/adopt-suggested-price/evidence；商品列表/手动上传/详情/PATCH/provenance/assets/skus；站点 SEO GET/PUT）；统一 `ok(request, data)`、权限依赖、幂等 Header；`POST /crawl-tasks` 202 + BackgroundTasks `process_task`；`generate-ai` 通过 `agent_runtime_stub`（若未就绪则 try-import 并返回明确错误/TODO，由步骤 04 接入）。
- [x] **T1.9 验证**：`cd backend && uv run python -m compileall -q app` 通过；自查与步骤 00 契约、`api-design.md` 字段/错误码一致；补充 services/adapters/api 目录 README（如缺）。

## 下游依赖契约

- 供步骤 02 使用：`catalog_service.{spu_brief, asset_to_dict, sku_to_dict, provenance_to_dict}`。
- 供步骤 03 使用：`crawl_service.create_task/process_task/confirm_task/get_task/list_preview/list_tasks/cancel_task/discard_task/list_raw_artifacts`；`candidates_service.list_candidates/get_candidate`；`dd_service.create_dd/get_dd/list_dd/save_ai_suggestion/save_to_library/submit_dd/evidence`；`catalog_service.list_products/get_product/get_site_seo`；`calc.calculate_dd`。
- 服务风格：`fn(db: Session, actor: ActorContext, ...)`；服务内权限/站点校验与事务提交。
