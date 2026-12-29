# backend/app/api

FastAPI 路由层：提供产品域 `/api/v1/product` 业务接口、开发用平台审批模拟接口 `/api/v1/platform/approvals`，以及 Agent 运行时接口 `/api/v1/agent`（直接运行、查询、恢复/取消、SSE 事件流）。

设计依据见 `spec/domains/product/steps/` 对应步骤。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识包
- `crawl.py`：抓取模板、抓取任务创建/列表/详情、预览、确认入库、取消、去重、原始产物查询
- `candidates.py`：候选品列表/统计/详情、编辑、人工新增、转尽调/转产品库、批量操作、去重、原始产物
- `due_diligence.py`：尽调列表/创建/详情/编辑、指标计算、提交/审核/驳回、转产品库、证据、AI 建议生成
- `catalog.py`：公司产品库：SPU/SKU 列表与创建、手动上传、产品编辑、素材关联、站点 SEO 查询/保存
- `content.py`：详情页内容草稿：生成、编辑、合规检查、发布（站点化）、归档、列表/详情
- `media.py`：素材生成草稿、图片/视频生成任务、候选素材选择/废弃、素材库登记/编辑/关联
- `listing.py`：Listing 草稿、单个/批量发布、平台审批触发、重试、下架、查询
- `dev_platform.py`：开发测试用平台审批模拟接口：查看审批单、批准/拒绝（驱动 Listing 流程）
- `agent.py`：Agent 运行时接口：运行、查询、恢复、取消、SSE 事件流（递增事件 `id`，支持 `Last-Event-ID` Header 与 `last_event_id` 查询参数补发）
