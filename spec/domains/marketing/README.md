# spec/domains/marketing

本文件夹用于保存 **营销域（Marketing）** 的设计与开发文档。

## 域信息

- 后端子模块 / schema：`marketing`
- UI 一级导航：营销
- 域内子模块：营销增长（广告、复盘参考库、邮件营销）
- 对应 PRD：F6 广告生成与暂停态发布、F7 广告数据采集与复盘参考库、F8 自营邮件营销
- 默认 Agent：Marketing Agent
- 主要职责：广告草稿/合规检查/审批/暂停态发布、广告指标采集与复盘参考、邮件活动/退订抑制/发送记录
- 关键边界：广告只允许暂停态发布，永不自动开启；AI 只给建议，不自动改预算/素材；邮件经平台域发信通道；邮件发送需审批

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `data-model-design.md`：营销域 `marketing` schema 数据表设计（广告草稿/暂停态发布/复盘参考库/邮件营销）。
- `api-design.md`：营销域 `/api/v1/marketing` API 接口、JSON 数据格式、错误码与事件。

## 子文件夹

当前暂无子文件夹。后续可按需创建 `design/`、`dev/` 等。

## 关联文档

- `../../domain-module-design.md`（4.2 营销域）
- `../../agent-design.md`（Marketing Agent 与子图、MCP 工具风险）
- `../../prd.md`（F6–F8）
- `../../mcp-services-research.md` / `../../mcp-tools-inventory.md`（广告/邮件相关 MCP）
- `../../ui-draft/page-designs.md`（营销域页面）
