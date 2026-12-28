# spec/domains

7 个业务域的需求与设计文档目录：每个子目录对应一个业务域（内含一个后端模块、一个 PostgreSQL schema，详见 `../domain-module-design.md`）。

> Agent 体系、工作台与登录认证页归入平台域，相关通用设计在上级 `spec/` 目录（如 `../agent-design.md`）；登录/认证在 `platform/` 下有说明。

本目录下另有与业务域同级的 **`shared/`（全域共享底座）**：它不是第 8 个业务域，不拥有业务状态、无 UI 页面，为 7 域与 `agent` 运行时提供站点上下文、字典、编号、文件对象、幂等、Outbox/Inbox、事件契约与操作审计等公共内核；详见 `shared/README.md`。

## 子目录

| 目录 | 业务域 | 后端模块 / schema | 对应 UI | PRD |
|---|---|---|---|---|
| `product/` | 产品域 | `product` | 产品 | F1–F5 |
| `marketing/` | 营销域 | `marketing` | 营销 | F6–F8 |
| `trade/` | 交易域 | `trade` | 交易 | F9–F11 |
| `service/` | 客服域 | `service` | 客服 | F12 |
| `finance/` | 财务域 | `finance` | 财务 | F13 |
| `intelligence/` | 数据域 | `intelligence` | 数据 | F14、F16 |
| `platform/` | 平台域 | `platform` | 平台、登录认证 | F15 |
| `shared/` | **全域共享底座（非业务域）** | `shared`（共享内核） | 无独立页面（全局启动/上传/管理接口） | 跨域公共约束 |

> `shared/` 不是第 8 个业务域；其定位、边界及与 `platform` 通用表的收敛关系见 `shared/README.md`，目标态数据模型/API 见 `shared/data-model-design.md`、`shared/api-design.md`。

## 各目录包含什么

- `README.md`：该业务域概述（模块、Agent、PRD 范围、边界、相关文档）
- `data-model-design.md`：该域 PostgreSQL 数据表设计
- `api-design.md`：`/api/v1/<domain>` API 接口、JSON 数据格式、错误码、事件、前端页面联动
- 产品域额外包含 `implementation-design.md`（Agent/API 实现方案）与 `development-plan.md`（开发计划），以及 `steps/`（分步开发计划、任务与状态）
- `shared/` 包含上述三个文件（`README.md`、`data-model-design.md`、`api-design.md`），定义共享底座目标态（schema `shared`、API 前缀 `/api/v1/shared`）；当前尚无代码实现

## 文件

- `README.md`：本目录说明与业务域总览

## 通用约定

- 数据模型见 `../data-model-conventions.md`；共享底座目标态的 schema/表/收敛关系见 `shared/data-model-design.md`
- API/事件/工作台见 `../api-conventions.md`；共享底座 API 与内部契约见 `shared/api-design.md`
- 每个业务域后续可按需补充 `design/`、`dev/` 等子目录；新建目录需按仓库 `AGENTS.md` 要求补充 `README.md`
