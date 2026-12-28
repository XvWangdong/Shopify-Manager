# spec/domains/finance

本文件夹用于保存 **财务域（Finance）** 的设计与开发文档。

## 域信息

- 后端子模块 / schema：`finance`
- UI 一级导航：财务
- 域内子模块：站点归属、充值管理、成本、利润、提成、对账
- 对应 PRD：F13 财务核算与提成
- 默认 Agent：Finance Agent
- 主要职责：站点归属期间快照、充值提报审批/分摊、成本归集、站点利润与口径版本、8% 提成月结、对账差异
- 关键边界：USD 为记账基准；账务只追加、冲正用反向；提成 = 净利润 × 8%；财务口径由 Finance 定义并版本化；不反向写业务域

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `data-model-design.md`：财务域 `finance` schema 数据表设计（站点归属/快照/充值分摊/成本/利润/提成/对账/口径版本）。
- `api-design.md`：财务域 `/api/v1/finance` API 接口、JSON 数据格式、错误码与事件。

## 子文件夹

当前暂无子文件夹。后续可按需创建 `design/`、`dev/` 等。

## 关联文档

- `../../domain-module-design.md`（4.5 财务域）
- `../../agent-design.md`（Finance Agent 与候选子图）
- `../../prd.md`（F13）
- `../../ui-draft/page-designs.md`（财务域页面）
