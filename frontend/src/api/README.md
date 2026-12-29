# frontend/src/api

前端 API 客户端目录：封装对后端统一信封接口的请求、错误处理、幂等键生成与商品域数据类型。

## 文件

- `README.md`：本目录说明
- `product.ts`：通用 `apiRequest`（base `/api/v1`，支持 `VITE_API_BASE` 覆盖）、统一信封解析与 `ApiError`/`errorMessage`、`newIdempotencyKey`、分页/查询序列化；商品域 API 函数：抓取模板/任务/预览/确认/放弃、候选库列表/详情/转尽调/复核/标重/批量动作、尽调列表/详情/测算/保存草稿/提交/退回/采纳建议价/AI 生成/依据/保存商品库、商品库/手动上传/来源/SKU/站点 SEO、详情页生成/编辑/检查/发布、素材库/参数草稿/生成任务/候选选用/重试/弃用/AI 建议、上架矩阵/发布/重试/下架/发布记录、开发审批查询与通过/拒绝、共享底座站点列表与文件直传（`listStores`、`uploadSharedFile`）。

## 子目录

当前无子目录。
