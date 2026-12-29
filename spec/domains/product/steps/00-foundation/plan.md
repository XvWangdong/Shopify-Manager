# 步骤 00 子计划：基础层与共享内核（Foundation）

## 1. 目标

将清空后的 `backend/` 骨架重新搭建为可导入、可建表、可测试的商品域后端基础层，为后续 F1–F5 服务/API/Agent 提供统一契约。

## 2. 依据

- API 约定：`spec/api-conventions.md`（统一信封、错误码、分页、站点隔离、幂等）
- 数据模型约定：`spec/data-model-conventions.md`
- 商品域表：`../data-model-design.md` §2.1–2.22
- 实现方案：`../implementation-design.md` §1.3（D1–D9）、§2.2 目录、§3.2 请求链路、§3.3 数据库实现、§4.6 ToolSpec 字段
- PRD/前端设计：F1–F5 所需全部实体与页面字段的基础数据承载（见 UI 3.2）

## 3. 交付物

| 文件/目录 | 责任 |
|---|---|
| `backend/pyproject.toml` | uv 项目；fastapi、uvicorn、sqlalchemy、httpx；dev pytest；pytest `pythonpath=["."]` |
| `backend/app/config.py` | Settings：`DATABASE_URL`（默认 SQLite）、`PRODUCT_DB_SCHEMA`、`INLINE_TASKS`、`DEV_AUTH`、`DEFAULT_SITE_IDS`、`CRAWLER_TIMEOUT_S`、`LLM_STUB` |
| `backend/app/database.py` | Base/engine/SessionLocal/get_db/init_db/reset_db/utcnow/JSONType；SQLite PRAGMA |
| `backend/app/errors.py` | DomainError + 工厂 |
| `backend/app/envelope.py` | RequestContextMiddleware、ok/error_envelope/page_result、Decimal/时间字符串化 |
| `backend/app/auth.py` | ActorContext、开发 Header 鉴权、角色权限、require_perm、ensure_site_access、system_actor |
| `backend/app/models/*` | 全部商品域表（SQLite 兼容，字段对齐数据模型） |
| `backend/app/schemas.py` | 全部请求 Pydantic 模型（含 MediaGenParams、ListingPublishRequest） |
| `backend/app/{models,services,api,adapters,tools,agent}/__init__.py` | 包初始化 |
| 各新建目录 `README.md` | AGENTS.md 要求 |

## 4. 关键约束

1. **表/字段**：`crawl_template`、`crawl_task`、`crawl_artifact`、`crawl_preview_item`、`candidate`、`candidate_source`、`candidate_dedupe_log`、`due_diligence`、`spu`、`sku`、`catalog_provenance`、`site_seo`、`content_draft`、`media_gen_draft`、`media_gen_task`、`media_gen_candidate`、`asset`、`product_asset`、`listing`、`listing_publish_record`、`timeline_events`、`outbox_events`、`event_inbox`。
2. **唯一约束/索引**：`crawl_task.code/idempotency_key`、`crawl_preview_item(task_id,source_url)`、`candidate.code`、`candidate.dedupe_key` 索引、`due_diligence(candidate_id,revision)` + `is_latest` 索引、`sku.code`、`spu.code`、`asset.code`、`content_draft(spu_id,store_id,revision)`、`media_gen_task.idempotency_key`、`media_gen_candidate(task_id,seq)`、`product_asset(spu_id,asset_id,role)`、`listing(spu_id,store_id)` 唯一、`listing_publish_record.idempotency_key` 唯一、`outbox_events.event_id/idempotency_key` 唯一、`event_inbox.event_id` 唯一。
3. **SQLite 兼容**：UUID 用 `String(36)` + `new_id()`（uuid4 字符串）；金额 `Numeric(18,4)/(18,2)`；比率 `Numeric(9,6)/(6,4)/(4,3)`；数组用 JSON；`CandidateSource.first_seen_at/last_seen_at` 的 default 用可调用 `utcnow`。
4. **鉴权**：开发 Header `X-User-Id`、`X-Roles`（默认 admin）、`X-Site-Ids`（逗号分隔；空且无 default 则 None=不限制）、`X-Permissions`、`X-Actor-Source`；权限集合包含 `product:read/write/dd/catalog/publish/asset_select/listing`、`agent:use`。
5. **Schemas 特别约定**：`MediaGenParams.spu_id: str | None = None`、`reference_images` 默认空（由服务报 `PRODUCT_MEDIA_SPU_REQUIRED`/`PRODUCT_MEDIA_REF_IMAGE_REQUIRED`）、`count` 1–8、`background_color` HEX 校验、`ListingPublishRequest` 要求 `store_id` 或 `items`、`CrawlConfirmRequest.decisions: dict[str, Literal["import","needs_review","skip"]]`。

## 5. 验收标准

- `cd backend && uv sync --extra dev` 成功；
- `uv run python -m compileall -q app` 通过；
- `init_db()` 在临时 SQLite 可建出全部表；
- 所有新建目录有 README.md；
- 下游可 `from app.auth import ActorContext, ...`、`from app.models import ...`、`from app.schemas import ...`。
