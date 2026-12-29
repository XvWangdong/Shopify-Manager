# 步骤 00 子任务：T0-FOUNDATION

> 子代理：**F-Foundation**；子计划：`./plan.md`；状态文件：`./status.md`
> 文件所有权：仅创建/修改本任务列出的基础层文件，不写 services/api/adapters/tools/agent 业务代码，不写 main.py/tests。

## 子任务清单

- [x] **T0.1 工程初始化**：创建 `backend/pyproject.toml`（uv；deps：fastapi、uvicorn、sqlalchemy、httpx；optional dev：pytest；`[tool.pytest.ini_options] testpaths=["tests"] pythonpath=["."]`），`uv sync --extra dev`。
- [x] **T0.2 配置与数据库**：`app/config.py`；`app/database.py`（Base metadata 可选 schema、engine、SessionLocal、get_db、init_db、reset_db、utcnow、JSONType；SQLite FK PRAGMA）。
- [x] **T0.3 错误与信封**：`app/errors.py`（DomainError + 工厂）；`app/envelope.py`（Middleware、ok/error_envelope/page_result、dec_str/money_str/rate_str/dt_str）。
- [x] **T0.4 鉴权与站点范围**：`app/auth.py`（ActorContext frozen、ROLE_PERMISSIONS、get_actor Header、require_perm、ensure_site_access、system_actor）。
- [x] **T0.5 数据模型（crawl）**：`models/base.py` + `models/crawl.py`（CrawlTemplate/CrawlTask/CrawlArtifact/CrawlPreviewItem）。
- [x] **T0.6 数据模型（candidate/DD）**：`models/candidate.py`（Candidate/CandidateSource/CandidateDedupeLog/DueDiligence）。
- [x] **T0.7 数据模型（catalog/content/listing）**：`models/catalog.py`（Spu/Sku/CatalogProvenance/SiteSeo）、`models/content.py`（ContentDraft/MediaGenDraft/MediaGenTask/MediaGenCandidate/Asset/ProductAsset）、`models/listing.py`（Listing/ListingPublishRecord/TimelineEvent/OutboxEvent/EventInbox）。
- [x] **T0.8 模型导出**：`models/__init__.py` 导出全部模型，确保 `init_db()` 建表；创建全部包 `__init__.py`。
- [x] **T0.9 请求模型**：`app/schemas.py` 覆盖：CrawlTemplateCreate、CrawlTaskCreate、CrawlConfirmRequest、BatchIdsRequest、CandidateTransferRequest、ManualReviewRequest、MarkDuplicateRequest、ReturnToCandidateRequest、DueDiligenceCreate/Patch/Draft/Action、SaveToLibraryRequest/Sku、GenerateAiRequest、ManualUploadRequest/File、ProductPatch、SkuCreate、ProductAssetLink、SiteSeoUpsert、ContentDraftCreate/Patch、ContentPublishRequest、ReferenceImage、MediaGenParams、MediaTaskCreate、MediaDraftCreate、MediaSelectRequest、MediaRejectRequest、MediaSuggestRequest、AssetRegisterRequest、AssetPatch、ListingPublishItem/Request、ListingActionRequest。
- [x] **T0.10 README 与验证**：为 `backend/app` 及所有新建子目录创建中文 `README.md`；`compileall` 验证；返回文件清单与验证结果。

## 接口契约（下游依赖）

- `ActorContext(user_id, roles, site_ids, permissions, source, request_id, trace_id, agent_run_id)`；`ensure_site_access(actor, store_id)`；`require_perm(permission)`；`get_actor`。
- `DomainError(code, message, http_status=400, details=None)`；`validation_error/not_found/forbidden/conflict/business_error`。
- `ok(request, data)`、`error_envelope(request, code, message, details=None)`、`page_result(items, page, page_size, total)`、`dec_str/money_str/rate_str/dt_str`。
- `Base`、`SessionLocal`、`get_db`、`init_db`、`reset_db`、`utcnow`、`JSONType`。
- 模型字段/表名严格按 `../data-model-design.md`。

## 完成定义

- 以上复选框全部完成；`uv sync --extra dev` + `uv run python -m compileall -q app` 成功；所有目录有 README。
