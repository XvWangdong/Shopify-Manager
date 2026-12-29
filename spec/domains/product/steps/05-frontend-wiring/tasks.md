# 步骤 05 子任务：T5-FRONTEND-WIRING

> 子代理：**F-Frontend**；子计划：`./plan.md`；状态文件：`./status.md`；依赖：步骤 04 完成、后端接口稳定
> 文件所有权：`frontend/src/api/product.ts`、`frontend/src/pages/product.tsx`（或拆分 `pages/product/*`）、相关前端测试与 README。

## 子任务清单

- [x] **T5.1 API 客户端**：`frontend/src/api/product.ts`：base `/api/v1/product`、统一信封解析、错误提示、`Idempotency-Key` 工具、类型定义（CrawlTask/Candidate/DueDiligence/Product/ContentDraft/MediaGenTask/Asset/Listing 等）。
- [x] **T5.2 抓取与候选页**：抓取页来源切换/差异化条件/开始抓取（202 轮询）/预览/确认入库/放弃/保存模板；候选库列表/统计/筛选/搜索/批量转尽调/标重/详情；候选详情来源/置信度/时间线/转尽调。
- [x] **T5.3 尽调/商品库页**：尽调表单测算（本地即时计算，保存/PATCH 走服务端重算）、AI 建议/采纳建议售价/保存草稿/提交/退回/保存商品库门禁；尽调历史/详情；商品库/手动上传/详情/provenance/SKU/素材关联。
- [x] **T5.4 详情页/素材页**：站点 SEO 配置；详情页生成/编辑/检查/确认发布；素材生成完整参数表单（逐项参数说明+常用填写、参考图多选与首张主参考/已选计数、背景类型联动、工作流模板、数量 1–8、AI 建议）；任务进度轮询/取消/重试；候选预览与人工选用入库。
- [x] **T5.5 上架页**：商品×店铺矩阵、状态/失败原因、发布（Idempotency-Key）/重试/下架、发布记录、审批状态（dev approval 可通过平台 API）。
- [x] **T5.6 校验**：`cd frontend && npm run typecheck && npm run test`（若环境允许 `npm run build`）；保留/更新 README（如新增目录）。

## 完成定义

- 商品域页面从静态 mock 切换到真实 API；页面错误/加载/空态明确；不破坏其他域页面；前端检查命令通过或记录受限原因。
