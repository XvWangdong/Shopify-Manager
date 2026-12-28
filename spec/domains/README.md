# spec/domains

本文件夹用于保存 7 个业务域的设计与开发文档。每个子文件夹对应一个业务域（等于后端一个子模块、一个 PostgreSQL schema），划分依据见 `../domain-module-design.md`。

> Agent（跨域能力）与工作台（跨域聚合视图）不属于业务域，其设计文档保留在 `spec/` 根目录（如 `../agent-design.md`）。登录/认证属于平台域，归入 `platform/`。

## 子文件夹

| 文件夹 | 业务域 | 后端子模块 / schema | 对应 UI | PRD |
|---|---|---|---|---|
| `product/` | 商品域 | `product` | 商品 | F1–F5 |
| `marketing/` | 营销域 | `marketing` | 营销 | F6–F8 |
| `trade/` | 交易域 | `trade` | 交易 | F9–F11 |
| `service/` | 客服域 | `service` | 客服 | F12 |
| `finance/` | 财务域 | `finance` | 财务 | F13 |
| `intelligence/` | 数据域 | `intelligence` | 数据 | F14、F16 |
| `platform/` | 平台域 | `platform` | 平台（含登录认证） | F15 |

## 每个域文件夹的用途

- 保存该域的详细设计、开发文档、接口/事件说明、状态机、数据模型、测试与评审记录等；
- 每个域当前均包含 `data-model-design.md`（该域 PostgreSQL 数据表设计）与 `api-design.md`（`/api/v1/<domain>` API 接口、JSON 数据格式、错误码、事件与前端页面动作对照）；
- 通用约定：数据模型见 `../data-model-conventions.md`，API/事件/工作台见 `../api-conventions.md`；
- 建议每个子文件夹内后续再按需创建文档分类（如 `design/`、`dev/`），新建子文件夹时按根目录 `AGENTS.md` 要求补充 `README.md`。

## 文件

- `README.md`：说明本文件夹的整体作用、各域子文件夹及关联文档。
