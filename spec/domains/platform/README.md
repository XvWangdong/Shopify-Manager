# spec/domains/platform

本目录存放 **平台域（Platform）** 的需求与开发文档。

## 基本信息

- 后端模块 / schema：`platform`
- UI 一级菜单：平台
- 功能模块：登录认证、连接、用户与权限、审批中心、配置/额度、迁移、Skill 管理
- 对应 PRD：F15 平台与基础能力（P0）+ Agent 扩展（Skill 管理等）
- 默认 Agent：总 Agent
- 主要职责：IAM/Keycloak 登录认证、第三方凭证 SecretRef、用户/角色/站点权限、Approval Service 审批中心、迁移、Skill/Prompt/Tool Registry、对象存储、通知、MCP 服务管理
- 关键边界：只提供平台能力，不拥有业务状态；外部系统密钥仅平台管理；R3 操作需审批；登录页归 `platform.auth`；Agent 运行时不能直接访问业务表

## 文件

- `README.md`：本目录说明与文件/子目录用途
- `data-model-design.md`：平台域 `platform` schema 数据表设计（登录认证/连接/用户权限/审批/配置/迁移/Skill/Tool/Prompt/文件/密钥等）
- `api-design.md`：平台域 `/api/v1/auth`、`/api/v1/platform` API 接口、JSON 数据格式、错误码、事件

## 子目录

当前无子目录，后续可按需补充 `design/`、`dev/` 等。

## 相关文档

- `../shared/README.md`：全域共享底座（非业务域）；`../shared/data-model-design.md`、`../shared/api-design.md` 定义站点/文件/审计/幂等/事件底座的收敛目标态（本文中 `platform.store`/`platform.file`/`platform.audit_log`/`platform.idempotency_key`/Outbox-Inbox 对应章节为过渡参考）
- `../../domain-module-design.md`：4.7 平台域、4.7.1 登录与认证页面
- `../../agent-design.md`：Tool Gateway、Skill/Prompt/模型管理与可观测
- `../../prd.md`：F15
- `../../technical-decision.md`：技术决策
- `../../ui-draft/page-designs.md`：平台域页面、3.0 登录与认证页面
