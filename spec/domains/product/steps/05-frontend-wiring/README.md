# steps/05-frontend-wiring

本文件夹为产品域开发步骤 05（前端接入真实 API）的子计划、任务清单与状态记录。当前状态：**已完成（100%）**；商品域页面已从静态 mock 切换为真实 `/api/v1/product` API。

## 文件

- `README.md`：本步骤说明
- `plan.md`：步骤 05 子计划
- `tasks.md`：步骤 05 任务清单（可分配给子代理 F-Frontend）
- `status.md`：当前步骤状态

## 范围

新增前端 API 客户端，将产品域页面（抓取/候选/尽调/产品库/内容/素材/上架）从静态 mock 切换为真实后端接口，并通过 typecheck/test/build 验证。

## 参考

- 上级说明：`../README.md`、`../status.md`
- 前置：步骤 04 完成、后端接口稳定
- 依据：`../../../ui-draft/page-designs.md` 3.2（产品域、6 Agent 嵌入规范）、`../../api-design.md`、`../../implementation-design.md` 第 6.2 节前端约定
