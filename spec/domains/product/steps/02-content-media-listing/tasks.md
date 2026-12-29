# 步骤 02 子任务：T2-CONTENT-MEDIA-LISTING

> 子代理：**F-ContentMedia**；子计划：`./plan.md`；状态文件：`./status.md`；依赖：步骤 00、步骤 01（服务契约）
> 文件所有权：仅写 `app/adapters/{llm,platform}.py`、`app/services/{content,media,listing}.py`、`app/api/{content,media,listing,dev_platform}.py` 与相关 README；不改步骤 00/01 文件。

## 子任务清单

- [x] **T2.1 LLM stub**：`adapters/llm.py`：`suggest_due_diligence(candidate, dd)`（status/conclusion/suggested_price/potential_score/confidence/evidence/risk_summary/disclaimer/model_version/prompt_version/generated_at）；`generate_content_draft(spu, seo_cfg, assets, instructions)`（title/body/seo/referenced_asset_ids/ai_meta）；`suggest_media_params(spu, current)`。
- [x] **T2.2 平台 stub**：`adapters/platform.py`：approvals create(幂等 key)/get/decide/cancel；`register_generated` 返回 file_id；`get_store`（`store-s01`→`S01`）；`get_store_connection`（含 `offline` 未连接）；`upsert_shopify_product`（按 idempotency_key 幂等）；`unpublish_shopify_product`；`reset`。
- [x] **T2.3 详情页服务**：`services/content.py`：`content_hash`/`run_checks`/`generate_draft`（版本/checks/状态/outbox `product.content.generated`）/list/get/patch/check/publish（门禁/归档/outbox `product.content.published`）。
- [x] **T2.4 素材服务**：`services/media.py`：drafts；`validate_params`；`create_task`（幂等/outbox `product.media.requested`）；`process_task`（候选/计数/outbox `product.media.task_finished`）；list/get/cancel/delete；retry/reject/select（`register_generated`→Asset+ProductAsset+outbox `product.assets.selected`）；ai-suggest；assets list/register/patch。
- [x] **T2.5 上架服务**：`services/listing.py`：`precheck_listing`/`publish_listings`（Idempotency-Key 必填、稳定 record key、审批占位+platform approval 回写）/`process_record`（approval approved 校验、幂等 upsert、published/failed 事件、unpublish）/`handle_approval_decision`（EventInbox 幂等、approve/reject/cancelled/expired/transferred）/list/detail/records/retry/unpublish。
- [x] **T2.6 API 路由**：`api/content.py`（`/products/{id}/contents`、`/contents/{id}*`）、`api/media.py`（`/assets*`、`/media-gen/*`）、`api/listing.py`（`/listings*`）、`api/dev_platform.py`（`/api/v1/platform/approvals/*` dev stub）。统一 `ok(request,data)`、权限依赖、Idempotency-Key Header；`POST /media-gen/tasks` 202 + BackgroundTasks `process_task`；`POST /listings/publish` 对 queued record 加 BackgroundTasks `process_record`；approve 后处理 record。
- [x] **T2.7 验证**：`cd backend && uv run python -m compileall -q app`；自查与步骤 01 服务契约、API 错误码一致；补目录 README。

## 下游依赖契约

- 供步骤 03 使用：`media_service.create_task/get_task/select_candidate/ai_suggest`；`content_service.generate_draft/get_content/check_content/publish_content`；`listing_service.precheck_listing/publish_listings/retry_listing/unpublish_listing/get_listing`；`adapters.llm.suggest_due_diligence/generate_content_draft/suggest_media_params`；`platform_stub`。
- 步骤 01 依赖：`app.services.catalog.{spu_brief, asset_to_dict, sku_to_dict, provenance_to_dict}`。
