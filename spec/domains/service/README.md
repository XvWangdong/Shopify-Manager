# spec/domains/service

本文件夹用于保存 **客服域（Service）** 的设计与开发文档。

## 域信息

- 后端子模块 / schema：`service`
- UI 一级导航：客服
- 域内子模块：客服会话、工单、客户 360
- 对应 PRD：F12 统一客服工作台
- 默认 Agent：Service Agent
- 主要职责：50 站点站内聊天统一接入、会话分配/实时消息、AI 回复草稿、工单/SLA、客户主数据与客户 360、黑名单
- 关键边界：客户主数据唯一来源在本域；客服只读订单/物流，不可改单/退款；退款只提建议并走审批；AI 草稿人工确认后发送

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `data-model-design.md`：客服域 `service` schema 数据表设计（会话/消息/工单/客户 360/AI 草稿/退款建议）。
- `api-design.md`：客服域 `/api/v1/service` API 接口、WebSocket 协议、JSON 数据格式、错误码与事件。

## 子文件夹

当前暂无子文件夹。后续可按需创建 `design/`、`dev/` 等。

## 关联文档

- `../../domain-module-design.md`（4.4 客服域）
- `../../agent-design.md`（Service Agent 与子图）
- `../../prd.md`（F12）
- `../../ui-draft/page-designs.md`（客服域页面）
