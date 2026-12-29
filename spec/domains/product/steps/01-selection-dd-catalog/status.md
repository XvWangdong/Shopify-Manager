# 步骤 01 开发状态与进度

- **步骤**：01-selection-dd-catalog（选品/候选/尽调/公司商品库/站点 SEO）
- **当前状态**：已完成（代码与 `compileall` 通过；运行期依赖 foundation 补齐 `app/models/__init__.py`）
- **进度**：100%
- **负责子代理**：F-SelectionDD
- **最近更新**：2026-12-28

## 任务进度

| 任务 | 状态 | 备注 |
|---|---|---|
| T1.1 common 工具 | 已完成 | `services/common.py`：utcnow/new_id/next_code/get_or_404/add_timeline/emit_event/normalize_url/sha256_json/make_dedupe_key 等 |
| T1.2 尽调计算 | 已完成 | `services/calc.py`：`calculate_dd` |
| T1.3 抓取适配器 | 已完成 | `adapters/crawl.py`：FetchedItem/ADAPTERS/get_adapter/register_adapter + 四来源适配器（single_url SSRF 校验 + httpx） |
| T1.4 抓取任务服务 | 已完成 | `services/crawl.py`：模板 CRUD、任务创建/处理/确认/取消/放弃/raw artifacts |
| T1.5 候选库服务 | 已完成 | `services/candidates.py`：列表/统计/详情/转尽调/人工复核/标重/批量/raw artifacts |
| T1.6 尽调服务 | 已完成 | `services/due_diligence.py`：创建/复用/版本/测算/草稿/提交/退回/采纳建议价/证据/入商品库/AI 建议 |
| T1.7 公司商品库与站点 SEO | 已完成 | `services/catalog.py`：导出函数 + 手动上传 + 商品/SKU/素材/留痕 + SEO GET/PUT |
| T1.8 API 路由 | 已完成 | `api/{crawl,candidates,due_diligence,catalog}.py` 全部端点，统一信封/权限/Idempotency-Key/BackgroundTasks/generate-ai 接入点 |
| T1.9 验证 | 已完成 | `cd backend && uv run python -m compileall -q app` 通过 |

## 已完成产出

- `backend/app/services/common.py`
- `backend/app/services/calc.py`
- `backend/app/services/crawl.py`
- `backend/app/services/candidates.py`
- `backend/app/services/due_diligence.py`
- `backend/app/services/catalog.py`
- `backend/app/adapters/crawl.py`
- `backend/app/api/crawl.py`
- `backend/app/api/candidates.py`
- `backend/app/api/due_diligence.py`
- `backend/app/api/catalog.py`

## 偏差与风险

- **阻塞（foundation）**：当前 `backend/app/models/__init__.py` 为 0 字节空文件，未包含模型定义；本步骤所有服务均按契约 `from app.models import ...` 导入，运行期导入/集成测试须待 foundation 补齐模型文件。字段按 `spec/domains/product/data-model-design.md` 与既有模型契约实现。
- `generate-ai` 通过 `from app.adapters.agent_runtime import agent_runtime_stub` 懒加载调用；步骤 03 未就绪时返回 `503 DEPENDENCY_UNAVAILABLE`（ImportError 触发），已有 AI 建议且 `force=false` 时返回 200 `status="existing"`。
- 细粒度子资源列表 API（raw-artifacts/provenance/assets/skus）`data` 采用 `{"items": [...]}` 并在相应端点附带别名键（如 `artifacts`/`assets`/`skus`），服务层返回 list。
- 状态码：`POST /crawl-tasks` 202、`POST /products/manual-uploads` 201、`POST /products/{id}/skus` 201、`DELETE /crawl-templates/{id}` 204；其余 POST/PATCH/PUT 默认 200。
- 事件 Outbox 已在关键写路径同事务写入：`product.crawl.requested`、`product.crawl.preview_ready`、`product.crawl.failed`、`product.candidate.imported`、`product.candidate.duplicate_skipped`、`product.due_diligence.completed`、`product.product.created`。
- 未修改 `spec/` 下除本状态文件与 `steps/status.md` 以外的任何文件。

## 变更记录

- 2026-12-28：F-SelectionDD 完成步骤 01 全部文件与 compileall 验证；更新状态并记录 models 空文件阻塞。
