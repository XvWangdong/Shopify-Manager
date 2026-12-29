# 步骤 02 子计划：详情页 / 素材生成 / 上架与审批

## 1. 目标

交付 F4/F5 后端服务与 API：站点 SEO 驱动的详情页草稿→检查→人工确认发布；素材参数表单/任务/候选/人工选用入库/素材库；商品×店铺 Listing 发布/审批/重试/下架与开发审批 stub。

## 2. 依据

- **PRD F4.1**：站点 SEO + 商品信息 → 详情页草稿 → SEO/合规检查 → 人工确认发布；SEO 未配置阻止；只读引用已入库素材。
- **PRD F4.2**：完整参数（关联商品必填、目标站点、卖点、细节、参考图 1–5 首张主参考、参考用途/强度、风格预设/补充/避免元素、背景类型/颜色/场景/构图、素材类型/画幅/清晰度/数量 1–8/工作流模板）；异步生成候选 + 合规检查；人工「选用入库」；参数草稿/任务快照/幂等/重试/取消；未选候选不入素材库。
- **PRD F5**：校验店铺授权与商品完整性；商品×店铺 Listing 发布；失败记录重试；下架与状态同步；重复上架识别已有 Listing 更新。
- **前端设计 3.2**：详情页（站点 SEO/草稿/引用素材/合规/版本/生成/确认/发布）、素材生成（左侧全部参数+参数说明+常用填写，右侧候选/进度/工作流/AI 建议，逐参数校验与联动）、上架（矩阵/状态/失败原因/重试/下架/发布记录）。
- **API**：`../api-design.md` §3.4 站点 SEO 与详情页、§3.5 素材生成与素材库、§3.6 上架、§4 错误码、§5 事件。
- **实现方案**：`../implementation-design.md` §3.4.3/3.4.4/3.4.5、§4.5.3/4.5.4/4.5.5、PlatformGateway/LLM stub 约定。

## 3. 交付物与文件

- 适配器：`app/adapters/llm.py`（确定性 stub：`suggest_due_diligence`、`generate_content_draft`、`suggest_media_params`）、`app/adapters/platform.py`（`PlatformStub`+`platform_stub`）。
- 服务：`app/services/content.py`、`app/services/media.py`、`app/services/listing.py`。
- API：`app/api/content.py`、`app/api/media.py`、`app/api/listing.py`、`app/api/dev_platform.py`。
- 依赖步骤 01：`catalog_service.{spu_brief, asset_to_dict, sku_to_dict, provenance_to_dict}`、`spu/sku/asset/content_draft/listings` 表与 schemas。

## 4. 关键实现要点

1. **详情页**：`content_hash(title,body,seo)`；checks 包含 `seo/compliance/rules_version/checked_at/content_hash`；生成版本 `revision=max+1`、旧 `is_latest=False`、状态 `generated|compliance_failed`；PATCH 清 checks 并置 `draft`；发布需 `confirmed=true` + `product:publish` + `checks.content_hash` 匹配 + 两项 passed；发布归档旧 `published`；错误码 `PRODUCT_SITE_SEO_NOT_CONFIGURED`、`PRODUCT_CONTENT_COMPLIANCE_FAILED`、`PRODUCT_CONTENT_CONFIRM_REQUIRED`。
2. **素材**：`MediaGenParams` 服务校验（`PRODUCT_MEDIA_SPU_REQUIRED`、`PRODUCT_MEDIA_REF_IMAGE_REQUIRED`、`PRODUCT_MEDIA_REF_IMAGE_LIMIT`、`PRODUCT_MEDIA_COMPLIANCE_FAILED`、`PRODUCT_ASSET_NOT_FOUND`、`PRODUCT_ASSET_NOT_USABLE`）；任务创建幂等键 + `product.media.requested`；`process_task` 生成候选（object_ref/thumbnail_ref、compliance passed、计数、outbox `product.media.task_finished`）；取消发 task_finished(cancelled)；retry/reject/select；select 先幂等检查，再 `platform_stub.register_generated` 取 `file_id` 创建 Asset(`AST-*`) + ProductAsset + candidate selected + outbox `product.assets.selected`。
3. **上架**：`precheck_listing` 校验站点范围/连接/已发布详情页/可用素材/已有 Listing；`needs_approval = len(items)>1 or actor.source=="agent"`；`POST /listings/publish` 必须 `Idempotency-Key`；record key 稳定 `{key}:{spu_id}:{store_id}` 幂等；无审批 queued/publishing，后台 `process_record`；有审批：record 占位 `awaiting_approval` + `platform_stub.create_approval(idempotency_key=f"product.listing_publish:{record.id}")` 回写 `approval_id`；`process_record` 校验审批 approved（fail closed）、外部幂等 upsert、成功 published + outbox `product.listing.published`、失败 failed + outbox `product.listing.failed`；`handle_approval_decision` 写 EventInbox 幂等：approve→queued/publishing，reject/cancelled/expired→record failed + listing 恢复 `previous_status`，transferred 仅 timeline。
4. **Dev 审批接口**：`/api/v1/platform/approvals/{id}`（GET）、`/actions/approve`、`/actions/reject`：调用 `platform_stub.decide_approval` 后调 `listing.handle_approval_decision`，approve 后对 record 调 `process_record`。
5. **事件**：`product.content.generated/published`、`product.media.requested/task_finished`、`product.assets.selected`、`product.listing.publish_requested?`（内部可按设计）、`product.listing.published/failed`。

## 5. 验收

- 详情页：PUT SEO→生成草稿→PATCH 编辑后 check 失效→action check→未 confirmed 发布被拒→confirmed 发布成功、旧版 archived。
- 素材：register asset（file_id）→ POST media-gen/tasks（参考图+参数）→ 候选生成→ select 生成 Asset/ProductAsset；参数非法返回对应错误码；重复提交幂等。
- 上架：单店直接发布→published；双店/Agent 发起→awaiting_approval→dev approve→published；dev reject→恢复 previous_status；重复 Idempotency-Key 不重复创建；重试/下架流程可用。
- 站点范围越权 403；`uv run python -m compileall -q app` 通过。
