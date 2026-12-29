# spec/domains/product/steps

本目录存放产品域（Product）的**分步开发计划、任务与当前开发状态**：每步骤一个独立文件夹，内含：

- `README.md`：该步骤说明与文件用途
- `plan.md`：该步骤的子计划（范围、内容、交付物、风险）
- `tasks.md`：该步骤的任务清单（可分配给子代理、标明涉及文件与验收）
- `status.md`：该步骤当前状态（进度、协调者/子代理、完成内容，完成后更新）

## 当前进度

| 步骤 | 文件夹 | 范围 | 状态 |
|---|---|---|---|
| 00 | `00-foundation/` | 工程基础、模型、schemas、鉴权/响应信封/站点隔离 | 已完成 |
| 01 | `01-selection-dd-catalog/` | F1/F2/F3 选品/候选/尽调/公司产品库/站点 SEO | 已完成 |
| 02 | `02-content-media-listing/` | F4/F5 详情页/素材生成/上架与发布 | 已完成 |
| 03 | `03-agent-tools/` | Product Agent 工具/路由/状态图/运行时接入 | 已完成 |
| 04 | `04-integration-tests/` | FastAPI 接口、集成测试、README 与整体验证 | 已完成 |
| 05 | `05-frontend-wiring/` | 产品域前端接入真实 API | 已完成（typecheck/test/build 通过） |
| 06 | `06-capability-completion/` | 基础设施补齐：Agent API/SSE、Outbox/Celery、Alembic/RLS、Postgres Checkpointer | 核心已完成（T6.9 已补齐；T6.7/T6.8 外部环境保留） |

全局进度汇总见 `status.md`。步骤 06 的详细说明见 `06-capability-completion/README.md`；后端实现以代码与 `backend/README.md` 为准。

## 相关文档

- PRD：`../../../prd.md`（F1–F5、US-01/02/03/04/05/13）
- 前端设计：`../../../ui-draft/page-designs.md`（3.2 产品域、6 Agent 嵌入规范）
- API 设计：`../api-design.md`
- 数据模型：`../data-model-design.md`
- 实现方案：`../implementation-design.md`
- 总开发计划：`../development-plan.md`
