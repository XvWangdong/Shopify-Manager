# 步骤 02 开发状态与进度

- **步骤**：02-content-media-listing（详情页/素材生成/上架与审批）
- **当前状态**：已完成（待步骤 04 集成验证）
- **进度**：100%
- **负责人/子代理**：F-ContentMedia
- **最近更新**：2026-12-28

## 任务进度

| 任务 | 状态 | 备注 |
|---|---|---|
| T2.1 LLM stub | 已完成 | `adapters/llm.py`：DD/内容草稿/素材参数确定性 stub |
| T2.2 平台 stub | 已完成 | `adapters/platform.py`：审批/文件/店铺/Shopify 内存幂等实现 |
| T2.3 详情页服务 | 已完成 | `services/content.py`：生成/编辑/检查/发布门禁/归档 |
| T2.4 素材服务 | 已完成 | `services/media.py`：参数校验/任务/候选/选用入库/素材库 |
| T2.5 上架服务 | 已完成 | `services/listing.py`：预检/发布/审批/消费/重试/下架 |
| T2.6 API 路由 | 已完成 | `api/content.py`、`media.py`、`listing.py`、`dev_platform.py` |
| T2.7 验证 | 已完成 | `compileall -q app` 通过；临时副本冒烟测试通过 |

## 已完成产出

- `backend/app/adapters/llm.py`、`backend/app/adapters/platform.py`
- `backend/app/services/content.py`、`backend/app/services/media.py`、`backend/app/services/listing.py`
- `backend/app/api/content.py`、`backend/app/api/media.py`、`backend/app/api/listing.py`、`backend/app/api/dev_platform.py`

## 阻塞/风险

- 验证时工作区 `backend/app/models/*.py` 缺失（`models/__init__.py` 为空，foundation 模型文件未落盘）；已用 git HEAD 模型副本在临时目录完成全流程冒烟验证（详情页/素材/上架/审批/重试/下架 50 项断言全部通过），集成前需恢复 foundation 模型文件。
- `app/services/catalog.py` 在验证时由 T1 落盘，服务已按其导出 `spu_brief/asset_to_dict` 契约适配。
- 为兼容步骤 03 工具层，`publish_content/select_candidate/cancel_task/retry_listing/unpublish_listing/publish_listings` 额外接受可选 `idempotency_key`/`agent_run_id` 参数；`precheck_listing/publish_listings` 可接受 dict 或 Pydantic 请求模型。
- 偏差：内容/素材 PATCH 的版本冲突统一返回 `409 VERSION_CONFLICT`；多店铺发布按逐 item 创建审批（needs_approval 对全部项生效）；`precheck_listing` 不强制 `product:read`（由 API/Tool Gateway 权限依赖负责）。

## 变更记录

- 2026-12-28：创建步骤 02 子计划/子任务/状态文件；初始未开始。
- 2026-12-28：F-ContentMedia 完成 T2.1–T2.7；compileall 通过，临时副本冒烟测试通过。
