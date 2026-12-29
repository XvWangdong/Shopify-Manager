# frontend/src/pages/product

商品域页面目录（步骤 05 前端接入真实 API）：按子模块拆分页面组件，所有数据操作调用 `frontend/src/api/product.ts`，保留加载/空态/错误态与关键门禁（先预览再入库、尽调运营结论门禁、检查后确认发布、素材人工选用、上架确认/审批）。

## 文件

- `README.md`：本目录说明
- `index.tsx`：统一导出商品域页面组件（供 `App.tsx` 路由映射）
- `common.tsx`：公共工具与组件：`useAsync`、`ErrorAlert`、`pageItems`、`ProductStatusTag`、状态/来源标签、金额/百分比/时间格式化、`StoreSelect`、`ProductSelect`、站点/商品选项缓存
- `crawl.tsx`：`SelectionCrawlPage` 商品抓取动作（来源差异化条件、保存模板、创建任务、轮询进度、预览勾选确认入库、放弃/取消、最近任务与模板）
- `candidates.tsx`：`SelectionCandidatesPage` 商品候选库（视图计数/筛选/分页、批量转尽调/标重、快览与操作）与 `CandidateDetailPage`（字段置信度、来源、去重、时间线、关联尽调、原页面快照）
- `dueDiligence.tsx`：`DdPage` 尽调（本地即时测算、服务端重算保存、AI 建议生成/采纳售价、运营结论必填、提交/退回、保存商品库门禁、依据与时间线）、`DdRecordsPage` 尽调历史（计数/筛选/导出/快览）、`DdDetailPage` 尽调详情（只读与门禁保存）
- `catalog.tsx`：`ProductLibraryPage` 商品库（搜索/筛选/分页/快览/跳转）、`ManualUploadPage` 手动上传（含共享底座文件上传、原因留痕）、`ProductDetailPage` 商品详情（SKU、关联素材、来源留痕、详情页版本、时间线）
- `content.tsx`：`ContentPage` 详情页（站点 SEO 配置、详情页列表、生成草稿、编辑标题/SEO/区块、运行检查、确认发布）
- `media.tsx`：`MediaGenPage` 素材生成（完整参数表单与参数说明/常用填写、参考图多选与首张主参考、背景类型联动、草稿保存、任务轮询、候选选用入库/重试/弃用、AI 建议）
- `listing.tsx`：`ListingPage` 上架（商品 × 店铺矩阵、批量发布/更新、发布记录、重试/下架、审批状态与开发审批通过/拒绝）

## 子目录

当前无子目录。
