# 步骤 04 子任务：T4-INTEGRATION-TESTS

> 子代理：**F-Integration**；子计划：`./plan.md`；状态文件：`./status.md`；依赖：步骤 00–03
> 文件所有权：`app/main.py`、`tests/*`、`backend/README.md`、剩余目录 README；若发现步骤 00–03 小幅 bug 可最小修复并在返回中列出。

## 子任务清单

- [x] **T4.1 FastAPI 入口**：`app/main.py`：`create_app()`；加入 `RequestContextMiddleware`；include 所有 router（crawl/candidates/due_diligence/catalog/content/media/listing/dev_platform）；异常处理器（DomainError→error_envelope；RequestValidationError→400 VALIDATION_ERROR details；Exception→500 INTERNAL_ERROR）；`GET /healthz`；`init_db()`；模块级 `app = create_app()`。
- [x] **T4.2 测试基建**：`tests/conftest.py`：在 import app 前设置临时 SQLite 文件 `DATABASE_URL`；`Base.metadata.drop_all/create_all` 每测试；`platform_stub.reset()`、`agent_runtime_stub.reset()`；TestClient fixture；headers fixture（admin 无站点限制、受限 site headers、agent source headers）。
- [x] **T4.3 单元测试**：`tests/test_calc.py`：`calculate_dd` 空值/正常/分母 0/负 contribution/缺失输入。
- [x] **T4.4 核心流程测试**：`tests/test_product_flow.py`：
  - 抓取 meta demo→preview→confirm→candidates；再次抓取重复 skip；低置信 needs_review；确认重复调用幂等。
  - 尽调转创建→PATCH 输入→派生值→save-draft(ops shelvable)→submit→save-to-library 得到 SPU/SKU/provenance；非 shelvable/未提交拒绝。
  - 手动上传 reason 必填/成功留痕/重复 SKU 409；商品详情含 provenance。
  - PUT SEO→详情页生成→PATCH 后 check→未 confirmed 发布 422→confirmed 发布；旧 published archived。
  - 登记 asset→media task（参考图/参数）→候选→select→asset/product_asset；参数错误码。
  - Listing：单店发布 published；批量/agent 审批 approve→published；reject 恢复 previous_status；重复 Idempotency-Key 不重复；retry/unpublish。
  - 站点限制 `X-Site-Ids: other-store` 访问 store-s01 资源 403；outbox 表中存在对应事件。
- [x] **T4.5 Agent 测试**：`tests/test_agent.py`：`PRODUCT_TOOL_SPECS` 33 个且 ToolSpec 校验通过；`invoke_tool` R0 搜索可用；human_confirm 未确认拒绝、`human_confirmed=True` 可过门禁；R3 拒绝（构造/调用）；`route_request` direct/auto/fallback；`agent_runtime_stub.create_direct_run` 尽调 AI 建议落库（或经 `/due-diligences/{id}/actions/generate-ai` 验证）。
- [x] **T4.6 README 补全**：`backend/README.md`（启动、测试、dev headers、stub/限制、API 前缀）；检查所有新建目录存在 README.md，缺失则补充（中文说明目录与文件作用）。
- [x] **T4.7 全量验证**：`cd backend && uv run pytest -q` 与 `uv run python -m compileall -q app`；修复测试失败（必要时小改步骤 00–03 文件并记录）；返回测试结果与修改摘要。

## 完成定义

- pytest 全绿；`main.py` 可导入并可建表；所有 README 存在；返回明确的测试数量/结果与已知限制。
