# spec/domains/platform

本文件夹用于保存 **平台域（Platform）** 的设计与开发文档。

## 域信息

- 后端子模块 / schema：`platform`
- UI 一级导航：平台
- 域内子模块：登录认证、连接、用户与权限、审批中心、调度、迁移、Skill 管理
- 对应 PRD：F15 平台基础能力（P0）+ Agent 架构扩展（Skill 管理）
- 默认 Agent：主 Agent
- 主要职责：IAM/Keycloak 登录认证、连接与凭证 SecretRef、用户/角色/站点权限、Approval Service、调度、迁移、Skill/Prompt/Tool Registry 治理、审计、对象存储、通知、MCP 工具治理
- 关键边界：只提供平台能力，不拥有业务状态；所有外部系统连接/密钥集中在平台域；R3 审批门禁；登录页归属 `platform.auth`；Agent 运行时不直接访问业务库

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `data-model-design.md`：平台域 `platform` schema 数据表设计（登录认证/连接/用户权限/审批/调度/迁移/Skill/Tool/Prompt/文件/审计）。
- `api-design.md`：平台域 `/api/v1/auth`、`/api/v1/platform` API 接口、JSON 数据格式、错误码与事件。

## 子文件夹

当前暂无子文件夹。后续可按需创建 `design/`、`dev/` 等。

## 关联文档

- `../../domain-module-design.md`（4.7 平台域、4.7.1 登录与认证页面）
- `../../agent-design.md`（Tool Gateway、审批、Skill/Prompt/模型治理、观测）
- `../../prd.md`（F15）
- `../../technical-decision.md`（技术方案）
- `../../ui-draft/page-designs.md`（平台域页面、3.0 登录与认证页面）
