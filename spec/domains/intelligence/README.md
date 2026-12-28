# spec/domains/intelligence

本文件夹用于保存 **数据域（Intelligence）** 的设计与开发文档。

## 域信息

- 后端子模块 / schema：`intelligence`
- UI 一级导航：数据
- 域内子模块：经营分析（经营看板、站内漏斗）、语义层（语义问答、指标口径/语义层）
- 对应 PRD：F14 站内分析与经营看板、F16 数据语义层与 AI 经营建议
- 默认 Agent：Intelligence Agent
- 主要职责：指标定义与版本、语义模型/数据权限、看板读模型、自然语言问数与归因建议、查询审计
- 关键边界：只读，不回写业务数据；AI 只能经语义层读取业务数据，不直连业务库；按站点/角色裁剪；指标口径版本化；不拥有源业务数据

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `data-model-design.md`：数据域 `intelligence` schema 数据表与只读模型设计（指标口径版本/语义问答/报告/洞察/看板读模型）。
- `api-design.md`：数据域 `/api/v1/intelligence` API 接口、JSON 数据格式、错误码与事件。

## 子文件夹

当前暂无子文件夹。后续可按需创建 `design/`、`dev/` 等。

## 关联文档

- `../../domain-module-design.md`（4.6 数据域）
- `../../agent-design.md`（Intelligence Agent 与语义层/RAG）
- `../../prd.md`（F14、F16）
- `../../ui-draft/page-designs.md`（数据域页面）
