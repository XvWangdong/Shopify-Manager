# 步骤 04 子计划：集成、测试与总验证

## 1. 目标

将步骤 00–03 的模块集成为可启动的 FastAPI 应用，补齐自动化测试与目录 README，运行 `uv run pytest -q` 全绿，并与 PRD/前端设计的核心流程验收对齐。

## 2. 依据

- **PRD F1–F5**：关键流程与边界条件（重复跳过、低置信、未完成尽调拒绝、合规未通过阻止发布、素材人工选用、上架重复识别/重试/审批）。
- **前端设计 3.2**：各页面动作对应的 API 均可被调用（抓取/确认/候选/尽调/保存商品库/手动上传/详情页/素材/上架）。
- **API 设计**：`../api-design.md` 接口路径/响应字段/错误码/事件；`../api-conventions.md` 信封/分页/错误/幂等/站点隔离。
- **实现方案**：`../implementation-design.md` §3.7 API 清单映射、§5 测试与评估、§6 实施计划。

## 3. 交付物与文件

- `backend/app/main.py`：`create_app()`、`RequestContextMiddleware`、挂载全部 routers、异常处理器、`/healthz`、`init_db()`、模块级 `app`。
- `backend/tests/conftest.py`：临时 `DATABASE_URL`（import app 前设置）、每测试 reset DB、reset `platform_stub`/`agent_runtime_stub`、TestClient、dev headers 工具。
- `backend/tests/test_calc.py`：`calculate_dd` 单测（空值→NULL、正常、分母 0、负 contribution）。
- `backend/tests/test_product_flow.py`：E2E 流程测试（见验收）。
- `backend/tests/test_agent.py`：33 工具规格/门禁/路由/尽调 AI 建议。
- `backend/README.md` 与所有新建目录 `README.md`（AGENTS.md 要求）。

## 4. 测试覆盖要求

1. **F1**：抓取 demo（`meta_ad_library`）→ 预览→确认→候选；同查询再次抓取重复 `skipped_duplicate`；低置信 `needs_review`；确认幂等重放；取消/放弃。
2. **F2**：候选转尽调→PATCH 输入→派生计算→save-draft（ops shelvable）→submit→save-to-library→SPU/SKU/Provenance；未完成/非 shelvable 拒绝。
3. **F3**：手动上传（reason 必填、留痕）；SKU 冲突 409；商品详情包含 provenance。
4. **F4.1**：PUT 站点 SEO→生成详情页→PATCH 编辑后 checks 失效→check→未 confirmed 发布被拒→confirmed 发布成功（旧 published archived）。
5. **F4.2**：登记素材→媒体任务（含参考图、参数合法）→候选→select 候选→Asset/ProductAsset；非法参数错误码（spu 必填/参考图必填/数量/HEX）。
6. **F5**：单店直接发布→published；双店或 `X-Actor-Source: agent` → awaiting_approval→dev approve→published；dev reject→恢复 previous_status；重复 Idempotency-Key 不重复创建；retry/unpublish。
7. **Agent/隔离**：`test_agent.py`；`X-Site-Ids` 受限 actor 访问他站 store 的写入/资源返回 `403 SITE_SCOPE_DENIED`；Outbox 事件记录存在。

## 5. 验收标准

- `cd backend && uv sync --extra dev && uv run pytest -q` 全绿（允许主协调者在步骤 05 修复极小问题）。
- 应用可 `uv run uvicorn app.main:app` 启动，`GET /healthz` 返回 ok。
- 所有路由前缀与 `api-design.md` 一致：`/api/v1/product/*`、dev `/api/v1/platform/approvals/*`。
- 所有新建目录有 README.md；backend/README 含启动、测试、dev headers、stub 说明。
