# 步骤 05 开发状态与进度

- **步骤**：05-frontend-wiring（商品域前端接入真实 API）
- **当前状态**：已完成
- **进度**：100%
- **负责人/子代理**：主协调者
- **最近更新**：2026-12-29

## 任务进度

| 任务 | 状态 | 备注 |
|---|---|---|
| T5.1 API 客户端 | 已完成 | `frontend/src/api/product.ts`（统一信封解析、`ApiError`/`errorMessage`、`newIdempotencyKey`、商品域/站点/文件直传/开发审批 API 函数）+ `api/README.md` |
| T5.2 抓取与候选页 | 已完成 | `pages/product/crawl.tsx`（来源差异化条件、模板、任务轮询、预览确认/放弃/取消）、`candidates.tsx`（候选库/详情，转尽调/复核/标重/批量） |
| T5.3 尽调/商品库页 | 已完成 | `dueDiligence.tsx`（本地测算 + 服务端保存/重算、AI 建议/采纳售价、提交/退回、保存商品库门禁）、`catalog.tsx`（商品库/手动上传含共享文件上传/详情 SKU/来源/素材/内容版本/时间线） |
| T5.4 详情页/素材页 | 已完成 | `content.tsx`（站点 SEO、生成/编辑/检查/确认发布）、`media.tsx`（完整参数说明+常用填写、参考图多选主参考、背景联动、AI 建议、任务轮询/取消、候选选用入库/重试/弃用） |
| T5.5 上架页 | 已完成 | `listing.tsx`（商品×店铺矩阵、批量发布/更新、发布记录、重试/下架、审批状态与 dev approval 通过/拒绝） |
| T5.6 校验 | 已完成 | `npm run typecheck` 通过；`npm test` 2 文件 11 用例通过；`npm run build` 通过（仅 chunk 体积提示） |

## 已完成产出

- `frontend/src/api/product.ts`、`frontend/src/api/README.md`
- `frontend/src/pages/product/{README.md,index.tsx,common.tsx,crawl.tsx,candidates.tsx,dueDiligence.tsx,catalog.tsx,content.tsx,media.tsx,listing.tsx}`（替换原静态 mock `pages/product.tsx`）
- `frontend/src/App.tsx`：商品域页面路由映射新增详情页（`ContentPage`）与上架（`ListingPage`）；删除静态 `product.tsx`
- `frontend/src/test/product.test.tsx`：API 客户端与抓取页真实接口测试
- 文档：`frontend/src/README.md`、`frontend/src/pages/README.md`、`frontend/src/test/README.md` 同步

## 阻塞/风险

- 前端鉴权仍为开发 Header/默认管理员；正式 Keycloak 登录接入不在本步骤范围。
- `frontend/src/api/product.ts` 默认 `VITE_API_BASE=/api/v1`；`frontend/vite.config.ts` 已配置 `/api` 代理到 `http://localhost:8000`（本地先启动后端即可联调；也可用 `VITE_API_BASE` 指向其他地址）。
- 其余业务域页面仍为 mock；仅商品域完成真实 API 接入。
- 手动上传文件经共享底座 `/api/v1/shared/files` 直传（当前以 `is_shared=true` 上传），真实平台权限/对象存储联调依赖后续环境。

## 变更记录

- 2026-12-28：创建步骤 05 子计划/子任务/状态文件；初始未开始。
- 2026-12-29：完成 T5.1–T5.6：新增商品域 API 客户端与拆分页面组件，全部接入真实 `/api/v1/product` 接口；`npm run typecheck`、`npm test`（11 passed）、`npm run build` 通过。
