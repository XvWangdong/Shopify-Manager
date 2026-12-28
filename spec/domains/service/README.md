# spec/domains/service

本目录存放 **客服域（Service）** 的需求与开发文档。

## 基本信息

- 后端模块 / schema：`service`
- UI 一级菜单：客服
- 功能模块：客服会话、工单、客户 360
- 对应 PRD：F12 统一客服工作台
- 默认 Agent：Service Agent
- 主要职责：多渠道统一接入、会话分派/实时消息、AI 回复草稿、工单/SLA、客户主数据与客户 360
- 关键边界：客户主数据唯一来源于本域；客服只能查看/创建工单；AI 草稿需人工确认后发送

## 文件

- `README.md`：本目录说明与文件/子目录用途
- `data-model-design.md`：客服域 `service` schema 数据表设计（会话/消息/工单/客户 360/AI 草稿/退款建议）
- `api-design.md`：客服域 `/api/v1/service` API 接口、WebSocket 协议、JSON 数据格式、错误码、事件

## 子目录

当前无子目录，后续可按需补充 `design/`、`dev/` 等。

## 相关文档

- `../../domain-module-design.md`：4.4 客服域
- `../../agent-design.md`：Service Agent 子图
- `../../prd.md`：F12
- `../../ui-draft/page-designs.md`：客服域页面
