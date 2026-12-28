# spec/domains/intelligence

本目录存放 **数据域（Intelligence）** 的需求与开发文档。

## 基本信息

- 后端模块 / schema：`intelligence`
- UI 一级菜单：数据
- 功能模块：经营分析、经营看板、站点漏斗/网络、智能问答（自然语言查数/指标口径/归因）
- 对应 PRD：F14 站内分析与经营看板、F16 智能问答与 AI 经营助手
- 默认 Agent：Intelligence Agent
- 主要职责：指标定义与版本管理、指标模型/数据权限、归因模型、自然语言查数、口径问答
- 关键边界：只读分析层，不写业务数据；AI 只能基于授权数据回答；站点/角色及各指标口径版本均有数据权限

## 文件

- `README.md`：本目录说明与文件/子目录用途
- `data-model-design.md`：数据域 `intelligence` schema 数据表与只读模型设计（指标口径版本/智能问答/归因/语义模型等）
- `api-design.md`：数据域 `/api/v1/intelligence` API 接口、JSON 数据格式、错误码、事件

## 子目录

当前无子目录，后续可按需补充 `design/`、`dev/` 等。

## 相关文档

- `../../domain-module-design.md`：4.6 数据域
- `../../agent-design.md`：Intelligence Agent 与 RAG
- `../../prd.md`：F14、F16
- `../../ui-draft/page-designs.md`：数据域页面
