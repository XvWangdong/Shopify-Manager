# spec/domains/finance

本目录存放 **财务域（Finance）** 的需求与开发文档。

## 基本信息

- 后端模块 / schema：`finance`
- UI 一级菜单：财务
- 功能模块：站点、充值、成本、结算、对账
- 对应 PRD：F13 财务与结算管理
- 默认 Agent：Finance Agent
- 主要职责：站点账期计算与对账、充值提报与审核/分摊、成本归集、站点利润核算、指标口径版本与 8% 利润分成、人工对账
- 关键边界：USD 为记账本位币；账本只追加；规则引擎不直接写业务单；所有口径由 Finance 定义并版本化

## 文件

- `README.md`：本目录说明与文件/子目录用途
- `data-model-design.md`：财务域 `finance` schema 数据表设计（站点利润/账本/充值/分摊/成本/结算/对账/指标版本等）
- `api-design.md`：财务域 `/api/v1/finance` API 接口、JSON 数据格式、错误码、事件

## 子目录

当前无子目录，后续可按需补充 `design/`、`dev/` 等。

## 相关文档

- `../../domain-module-design.md`：4.5 财务域
- `../../agent-design.md`：Finance Agent 子图
- `../../prd.md`：F13
- `../../ui-draft/page-designs.md`：财务域页面
