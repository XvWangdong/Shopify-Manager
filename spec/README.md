# spec

需求与设计文档目录：存放 Spec-Kit 规范文档、产品 PRD、技术选型与各业务域设计文档。

## 子目录

- `ui-draft/`：静态 UI 原型与页面设计说明，用来预览页面布局和交互，不作为正式前端代码；详见 `ui-draft/README.md`
- `domains/`：7 个业务域的需求与开发文档目录（`product/`、`marketing/`、`trade/`、`service/`、`finance/`、`intelligence/`、`platform/`）及同级全域共享底座 `shared/`（非业务域，详见 `domains/shared/README.md`）；总览详见 `domains/README.md`

## 文件

- `README.md`：本目录说明
- `prd.md`：Shopify 独立站 ERP 产品需求文档（PRD）：做什么、为什么、验收标准
- `technical-decision.md`：技术架构选型与关键技术决策记录（ADR）
- `data-model-conventions.md`：全系统数据模型与数据库通用约定（schema、字段类型、金额/时间存储、多站点/RLS、审计字段、只追加表、Outbox/Inbox 存储等）
- `api-conventions.md`：全系统 API 通用约定（响应信封、错误码、分页、异步/流式、事件、鉴权 BFF、事件契约、公众页/后台 BFF 与页面/API 映射）
- `domain-module-design.md`：业务域与模块设计（7 大业务域 ↔ 7 个后端模块、页面/PRD 映射、工作台/Agent、登录认证页、数据归属与权限约束）
- `agent-design.md`：Agent 总体设计（总 Agent + 6 个域 Agent + Skill Management Agent、路由/子图、Tool Gateway、风险分级、人工确认、Skill/Prompt/模型管理、RAG、执行模型、可观测性、阶段落地）
- `agent-data-model-design.md`：Agent 运行时（`agent` schema）数据表设计
- `agent-api-design.md`：Agent 运行时 `/api/v1/agent` API 接口、SSE 流式事件、路径/运行/恢复/取消的 JSON 数据格式
- `mcp-services-research.md`：选品、广告、Shopify、独立站建站等 MCP 服务调研（PRD 能力映射、候选清单、PoC 清单、风险与许可）
- `mcp-tools-inventory.md`：各 MCP 服务的 Tools 详细功能说明（选品/广告/Shopify/抓取 SEO 等；动态数据以 `tools/list` 为准）
