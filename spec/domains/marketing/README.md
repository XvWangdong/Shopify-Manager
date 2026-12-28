# spec/domains/marketing

本目录存放 **营销域（Marketing）** 的需求与开发文档。

## 基本信息

- 后端模块 / schema：`marketing`
- UI 一级菜单：营销
- 功能模块：营销广告、竞品参考库、邮件营销
- 对应 PRD：F6 广告数据与投放管理、F7 竞品数据采集与复盘参考库、F8 营销邮件营销
- 默认 Agent：Marketing Agent
- 主要职责：广告草稿/合规检查/投放/暂停或恢复、竞品指标采集与复盘参考、邮件活动/受众规则/发送记录
- 关键边界：预算与投放操作需人工确认；AI 只出建议；邮件外发经平台审批

## 文件

- `README.md`：本目录说明与文件/子目录用途
- `data-model-design.md`：营销域 `marketing` schema 数据表设计（广告草稿/暂停记录/竞品参考库/邮件营销任务等）
- `api-design.md`：营销域 `/api/v1/marketing` API 接口、JSON 数据格式、错误码、事件

## 子目录

当前无子目录，后续可按需补充 `design/`、`dev/` 等。

## 相关文档

- `../../domain-module-design.md`：4.2 营销域
- `../../agent-design.md`：Marketing Agent 与 MCP 工具风险
- `../../prd.md`：F6–F8
- `../../mcp-services-research.md` / `../../mcp-tools-inventory.md`：广告/邮件相关 MCP
- `../../ui-draft/page-designs.md`：营销域页面
