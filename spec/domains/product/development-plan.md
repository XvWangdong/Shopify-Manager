# 商品域（Product）开发任务与开发计划

> 位置：`spec/domains/product/development-plan.md`
> 版本：v1.0（2026-12-28）
> 依据：`./implementation-design.md`（v1.1）、`./api-design.md`、`./data-model-design.md`
> 目标：按纵向切片交付可运行的商品域后端（API + 服务 + 数据模型 + 本地适配器/Agent 工具/子图流程 + 自动化测试）。
> 当前实现约定：本地/测试默认 SQLite（`DATABASE_URL=sqlite:///./product.db`），生产通过 `DATABASE_URL` 切 PostgreSQL（可选 `PRODUCT_DB_SCHEMA`）；外部平台/LLM/抓取/ComfyUI/Agent 运行时先提供可替换的本地适配器（stub），接口契约与设计文档一致。
> 进度说明：本文件为初始开发拆分参考；**当前进度以 `steps/status.md` 与 `steps/*/tasks.md` 的勾选为准**（步骤 00–04 已完成，步骤 05 前端接入未开始）。

---

## 1. 任务拆分与子任务分配

### 1.1 子任务分组（可并行/依赖）

| 子任务组 | 负责范围 | 主要产出 | 依赖 |
|---|---|---|---|
| **G0 基础组** | 工程骨架、配置、DB/会话、鉴权、统一信封/错误、分页、时间线/Outbox 基础 | `backend/pyproject.toml`、`app/config.py`、`app/database.py`、`app/auth.py`、`app/envelope.py`、`app/errors.py` | — |
| **G1 选品组** | 抓取模板/任务/预览/确认、候选库、去重、来源适配器 | `models/crawl.py`、`models/candidate.py`、`services/crawl.py`、`services/candidates.py`、`api/crawl.py`、`api/candidates.py` | G0 |
| **G2 尽调/商品库组** | 尽调测算/提交/保存商品库、手动上传、商品库、站点 SEO | `models/due_diligence.py`、`models/catalog.py`、`services/due_diligence.py`、`services/catalog.py`、相关 API | G0、G1（候选） |
| **G3 内容/素材组** | 详情页生成/检查/发布、素材生成任务/候选/选用、素材库 | `models/content.py`、`services/content.py`、`services/media.py`、相关 API | G0、G2（SPU/站点 SEO） |
| **G4 上架/审批组** | Listing 发布/审批/重试/下架、平台适配器 stub、审批事件 Inbox | `models/listing.py`、`services/listing.py`、`adapters/platform.py`、`api/listing.py`、`api/dev_platform.py` | G0、G3（内容/素材） |
| **G5 Agent 组** | Product AgentCard/路由/工具注册与网关、5 个子图流程、尽调 AI 建议/内容生成 stub | `agent/*`、`tools/*`、`adapters/llm.py`、`adapters/agent_runtime.py` | G1–G4 服务层 |
| **G6 质量组** | pytest 测试、统一验证脚本、README、冒烟 | `backend/tests/*`、`backend/README.md`、各目录 README | G0–G5 |

### 1.2 里程碑

| 里程碑 | 内容 | 验收 |
|---|---|---|
| M0 | 工程骨架 + 基础能力 + 模型/请求模型 | `/healthz` 可启动；统一信封/错误/鉴权可用；模型建表成功 |
| M1 | 选品链路（抓取→预览→确认→候选） | 单 URL/演示来源抓取→确认入库→候选列表/详情/转尽调可用 |
| M2 | 尽调 + 商品库 + 站点 SEO | 测算/提交/保存商品库、手动上传、SKU/留痕、站点 SEO CRUD |
| M3 | 内容与素材 | 详情页生成/检查/发布；素材任务→候选→选用入库→素材库 |
| M4 | 上架与审批 | 单店直接发布、批量/Agent 审批、审批通过/拒绝恢复、重试/下架 |
| M5 | Agent 工具/子图 | 工具注册与门禁、路由、尽调 AI 建议与内容生成 stub、子图流程函数 |
| M6 | 测试/收口 | 全量 pytest 通过；README 完整；可本地快速验证 |

---

## 2. 任务清单（按实现顺序）

### T0 工程骨架与共享基础
**文件**：`backend/pyproject.toml`、`app/main.py`、`app/config.py`、`app/database.py`、`app/auth.py`、`app/envelope.py`、`app/errors.py`、`app/clock.py`。
- [ ] 创建 uv 项目与依赖（fastapi、uvicorn、sqlalchemy、pydantic-settings、httpx；dev：pytest、httpx）。
- [ ] `config.py`：`DATABASE_URL`（默认 sqlite）、`PRODUCT_DB_SCHEMA`、`INLINE_TASKS`、`DEV_AUTH`、`APP_ENV`。
- [ ] `database.py`：SQLAlchemy 2 `DeclarativeBase`、`SessionLocal`、`get_db`、mixins、`Table` schema 可选。
- [ ] `auth.py`：`ActorContext`、权限矩阵、`get_actor`（开发用 Header：`X-User-Id`/`X-Roles`/`X-Site-Ids`/`X-Permissions`）、`require_perm`。
- [ ] `envelope.py`/`errors.py`：`OK` 信封、`request_id/trace_id` 中间件、`DomainError` 异常映射、分页、金额/时间序列化工具。
- [ ] `/healthz` 冒烟测试。

### T1 数据模型与 Pydantic 请求模型
**文件**：`app/models/{base,crawl,candidate,due_diligence,catalog,content,listing}.py`、`app/models/__init__.py`、`app/schemas.py`。
- [ ] 按 `data-model-design.md` 建表（SQLite 兼容：UUID 存 `String(36)`、数组用 `JSON`、金额 `Numeric`），字段/状态/索引与文档一致。
- [ ] `outbox_events`、`event_inbox`、`timeline_events`。
- [ ] 请求模型：`CrawlTaskCreate`、`CrawlConfirmRequest`、`DueDiligencePatch`、`ManualUploadRequest`、`ContentDraftCreate/Patch`、`MediaGenParams`、`ListingPublishRequest`、模板/商品/站点 SEO 等。
- [ ] 测试：模型建表、只追加/唯一约束（candidate dedupe、dd is_latest、listing unique）。

### T2 选品链路（G1）
**文件**：`app/adapters/crawl.py`、`app/services/common.py`、`app/services/crawl.py`、`app/services/candidates.py`、`app/api/crawl.py`、`app/api/candidates.py`。
- [ ] `code` 生成、去重键规范化、`emit_event`/`add_timeline` 工具。
- [ ] 来源适配器：`single_url`（httpx + SSRF 校验 + 简单解析）、`meta_ad_library`/`sellersprite`/`competitor_list_page`（本地演示 stub，可后续替换真实 MCP）。
- [ ] 抓取模板 CRUD；`POST /crawl-tasks`（202/幂等/配额）→ 后台/内联处理（抓取→预览→去重→stats→preview_ready/awaiting_confirm）。
- [ ] `GET preview`、`confirm`（事务入库 + 唯一冲突兜底 + 幂等重放）、`cancel`、`discard`、任务列表/详情。
- [ ] 候选列表/统计/详情/转尽调/人工复核/标记重复/批量/原始快照。
- [ ] 测试：抓取→预览→确认→候选 E2E；重复跳过；低置信待确认；确认幂等；站点范围。

### T3 尽调与商品库（G2）
**文件**：`app/services/calc.py`、`app/services/due_diligence.py`、`app/services/catalog.py`、`app/api/due_diligence.py`、`app/api/catalog.py`、`app/api/site_seo.py`。
- [ ] `calc.py` 纯计算（空值/分母 0 返回 NULL）与单测。
- [ ] 尽调创建/历史/统计/详情/PATCH/save-draft/submit/return/adopt-suggested-price/evidence/save-to-library。
- [ ] `save-to-library` 门禁（pending_confirm + shelvable）→ SPU/SKU/provenance；重复请求幂等返回。
- [ ] 商品库列表/详情/PATCH/SKU/来源/SKU 列表；`POST /products/manual-uploads`（reason 必填、留痕）。
- [ ] 站点 SEO GET/PUT（未配置 404 / 生成 422）。
- [ ] 测试：计算口径、入商品库门禁、SKU 冲突、手动上传留痕、站点范围。

### T4 内容与素材（G3）
**文件**：`app/adapters/llm.py`、`app/services/content.py`、`app/services/media.py`、`app/api/content.py`、`app/api/media.py`、`app/api/assets.py`。
- [ ] `LLMStub`：尽调建议、详情页草稿、素材参数建议（确定性可测，接口可替换真实 LiteLLM）。
- [ ] 详情页：生成（版本、content_hash、checks、ai_meta）、列表/详情/PATCH（清 checks 置 draft）、check、publish（confirm=true + checks 匹配 + 归档旧 published）。
- [ ] 素材：参数草稿、任务提交（MediaGenParams 校验/配额基础/幂等键）、本地生成 worker（候选/合规通过/进度/outbox）、取消/重试/拒绝/选用（平台文件登记 stub 取 file_id → asset）。
- [ ] 素材库 list/register/PATCH；商品素材关联。
- [ ] 测试：生成→检查→发布；人工编辑后发布被拦截；素材任务→候选→选用→素材库；素材参数校验错误码。

### T5 上架与审批（G4）
**文件**：`app/adapters/platform.py`、`app/services/listing.py`、`app/api/listing.py`、`app/api/dev_platform.py`。
- [ ] 本地 `PlatformStub`：approval create(幂等)/get/decide/cancel；store connection；files.register_generated；shopify upsert/unpublish（外部幂等键）。
- [ ] Listing 列表（商品×店铺矩阵）/详情/records。
- [ ] publish：归一化 items → 校验（站点/详情页/素材）→ 幂等锚点（必须 Idempotency-Key）→ 无审批入队发布 / 审批占位+平台建单 + 回写 → 发布成功/失败事件。
- [ ] 审批事件消费：`product.event_inbox` 幂等；approve → 发布；reject/cancelled/expired → 恢复 previous_status；transferred 仅时间线。
- [ ] retry / unpublish；重复上架转更新、外部幂等不重复创建。
- [ ] Dev 审批接口（仅开发环境）：`/api/v1/platform/approvals/{id}`、`/actions/approve|reject`。
- [ ] 测试：单店直接发布；批量/Agent 审批通过/拒绝；重复 key 重放；重试/下架。

### T6 Product Agent 与工具（G5）
**文件**：`app/tools/specs.py`、`app/tools/handlers.py`、`app/tools/registry.py`、`app/agent/agent_card.py`、`app/agent/router.py`、`app/agent/state.py`、`app/agent/subgraphs.py`、`app/adapters/agent_runtime.py`。
- [ ] `ToolSpec`（平台 `approval_policy` 枚举 + `gate_type` + `idempotency` 默认 `not_required`）；33 个工具规格与权限/风险/门禁。
- [ ] Tool Gateway 执行器：权限/风险/R3/人工确认上下文校验、幂等键、审计桩；核心工具 handler 调服务层。
- [ ] AgentCard（页面、子图、工具、prompt keys）；Router（direct 页面映射、意图关键词→子图、fallback）；validators。
- [ ] 子图流程函数：Discovery（创建抓取任务/摘要）、DueDiligence（计算+AI 建议落库）、ContentDraft（生成草稿）、AssetGeneration（提交任务）、ListingPublish（预检/提交审批，仅单店）。
- [ ] `AgentRuntimeStub.create_direct_run` 幂等执行子图；`POST /due-diligences/{id}/actions/generate-ai` 接入。
- [ ] 测试：工具规格完整性/门禁；路由；尽调 AI 建议；各子图关键路径。

### T7 质量与收口（G6）
- [ ] `/api/v1/product` 全路由冒烟测试；跨站点越权用例；幂等重放用例；Outbox 事件断言。
- [ ] `backend/README.md` 与所有新建目录 README（AGENTS.md 要求）。
- [ ] `uv run pytest` 全绿；`uv run python -m compileall app` 通过。
- [ ] 更新本计划任务勾选状态与已知限制（stub 适配器/未接入真实 Keycloak/RabbitMQ/Postgres RLS 等）。

---

## 3. 执行与验证命令

```powershell
cd backend
uv sync --extra dev
uv run pytest -q
uv run python -m compileall app
uv run uvicorn app.main:app --reload --port 8000
```

联调快速验证（dev 模式默认全部权限；可用 `X-Site-Ids` 限制站点）：

```powershell
$h = @{ "X-Roles" = "admin"; "Idempotency-Key" = "demo-crawl-1" }
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/product/crawl-tasks -Headers $h -ContentType 'application/json' -Body '{"source_type":"single_url","query":{"urls":["https://example.com/product/1"]},"max_items":10}'
```

## 4. 范围与已知限制（首版）

- 本地适配器（抓取/LLM/ComfyUI/Shopify/Approval/Agent Runtime）为可替换 stub；真实 MCP/ComfyUI/Keycloak/RabbitMQ/Celery/LangGraph 后续按 `implementation-design.md` 接入。
- SQLite 本地默认不启用 PostgreSQL RLS；站点范围在服务/API 层强制校验；生产 PostgreSQL 通过 `PRODUCT_DB_SCHEMA` 与 RLS 迁移补齐。
- 仅实现商品域后端；前端商品页面接入与跨域事件投递（RabbitMQ）不在本计划首版。
