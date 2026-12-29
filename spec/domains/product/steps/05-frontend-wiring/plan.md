# 步骤 05 子计划：商品域前端接入

## 1. 目标

将现有 `frontend/src/pages/product.tsx` 静态原型页面接入真实 `/api/v1/product` API，保持 `spec/ui-draft/page-designs.md` 3.2 的页面结构、文案、字段与交互约束（尤其是商品抓取动作、候选库、尽调、详情页、素材生成完整参数表单、上架矩阵）。

## 2. 依据

- **前端设计 3.2**：页面清单、关键列/字段、筛选、主操作、详情/抽屉、线框与交互边界；素材生成每个参数需同时展示「参数说明」与「常用填写方式」；背景类型联动、参考图多选/首张主参考/已选计数、候选人工选用入库、AI 建议卡。
- **PRD F1–F5**：业务边界与文案（先预览再入库、候选只存商品信息、尽调未选可上架禁用保存、AI 不自动发布/上线、重复上架提示更新、失败可重试）。
- **API 设计**：`../../api-design.md` 端点/字段/错误码；通用约定 `../../../api-conventions.md`（信封、幂等 Header、分页）。
- **实现方案**：`../../implementation-design.md` §6.2 前端路由/API 前缀/模块结构；§4.11 AI 建议/任务卡/审批卡交互约定。

## 3. 交付物与文件

- 新增 `frontend/src/api/product.ts`：fetch 封装（baseURL `/api/v1/product`、统一信封解析、错误转 message、`Idempotency-Key` 生成；类型定义）。
- 修改 `frontend/src/pages/product.tsx`（或拆分 `frontend/src/pages/product/*`）：各页面组件调用真实 API；保留加载/空态/错误态；开发模式无后端时可降级提示。
- 更新/新增前端测试（可选）：`frontend/src/test/*`。
- 新增目录 README（如拆分新目录，按 AGENTS.md）。

## 4. 页面 ↔ API 映射

| 页面 | 主要 API |
|---|---|
| 商品抓取动作 | `GET/POST/DELETE /crawl-templates`；`POST /crawl-tasks`（202）→ 轮询 `GET /crawl-tasks/{id}`/`preview`；`POST /crawl-tasks/{id}/actions/confirm|cancel|discard` |
| 商品候选库 / 详情 | `GET /candidates`、`GET /candidates/summary`、`GET /candidates/{id}`、`POST /candidates/{id}/actions/transfer-to-dd|request-manual-review|mark-duplicate`、批量 actions；`GET /candidates/{id}/raw-artifacts` |
| 尽调 / 历史 / 详情 | `GET/POST /due-diligences`、`GET /due-diligences/summary`、`GET/PATCH /due-diligences/{id}`、`actions/generate-ai|save-draft|submit|return-to-candidate|save-to-library|adopt-suggested-price`、`GET /due-diligences/{id}/evidence` |
| 商品库 / 手动上传 / 详情 | `GET /products`、`POST /products/manual-uploads`、`GET/PATCH /products/{id}`、`GET /products/{id}/provenance|assets|skus`、`POST /products/{id}/assets|skus` |
| 详情页 | `GET/PUT /sites/{store_id}/seo`、`GET/POST /products/{id}/contents`、`GET/PATCH /contents/{id}`、`POST /contents/{id}/actions/check|publish` |
| 素材生成 / 素材库 | `GET/POST /assets`、`PATCH /assets/{id}`、`GET/POST /media-gen/drafts`、`POST /media-gen/tasks` → 轮询 `GET /media-gen/tasks/{id}`、候选 actions `retry|select|reject`、`POST /media-gen/ai-suggest` |
| 上架 | `GET /listings`、`POST /listings/publish`（Idempotency-Key）、`GET /listings/{id}`、`actions/retry|unpublish`、`GET /listings/{id}/records`；审批使用平台审批 API（dev `/api/v1/platform/approvals/*`） |

## 5. 验收

- 页面操作调用真实 API 成功/失败有明确反馈；不破坏现有布局/路由；TypeScript/Vite 构建与现有前端测试通过（`npm run typecheck`、`npm run test`）。
- 前端设计 3.2 的关键交互与文案要求保持：先预览再入库、候选仅商品信息、尽调 AI/运营建议并存与可上架门禁、详情页确认发布、素材参数说明与常用填写、候选人工选用、上架矩阵状态与重试。
