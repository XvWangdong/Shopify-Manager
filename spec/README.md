# spec

本文件夹用于存放 Spec-Kit 相关文件，以及其他用于整理和查看的开发文档。

## 子文件夹

- `ui-draft/`：早期界面原型草图，用于预览页面布局与交互样式，不是正式前端代码；详见 `ui-draft/README.md`。
- `domains/`：7 个业务域的设计与开发文档目录（`product/`、`marketing/`、`trade/`、`service/`、`finance/`、`intelligence/`、`platform/`）；详见 `domains/README.md`。

## 文件

- `prd.md`：Shopify 独立站 ERP 产品需求文档（PRD），描述做什么、为什么、验收标准。
- `technical-decision.md`：最终技术方案（技术决策敲定结论）。
- `data-model-conventions.md`：全系统数据模型与数据库通用约定（schema、命名、字段类型、金额/时间存储、站点隔离/RLS、审计字段、只追加与 Outbox/Inbox 存储）。
- `api-conventions.md`：全系统 API 与跨域集成通用约定（响应信封、错误码、分页、幂等、异步/流式、登录认证 BFF、事件信封、工作台 BFF、事件与页面↔域↔API 映射）。
- `agent-data-model-design.md`：Agent 运行时（独立 `agent` schema）数据表设计。
- `agent-api-design.md`：Agent 运行时 `/api/v1/agent` API 接口、SSE 流式事件、路由/审批恢复与 JSON 数据格式。
- `mcp-services-research.md`：选品、广告、Shopify 及独立站相关 MCP 服务调研，含 PRD 能力映射、候选清单、PoC 清单与风险治理建议。
- `mcp-tools-inventory.md`：调研清单中各 MCP 服务的 Tools 明细与功能说明（按选品/广告/Shopify/抓取 SEO 分类；动态工具以 `tools/list` 为准）。
- `domain-module-design.md`：业务域与子模块设计（7 个业务域 → 7 个后端子模块、页面/PRD 映射、跨域工作台/Agent、登录认证页面补充、数据归属与权限约定）。
- `agent-design.md`：整体 Agent 设计（主 Agent + 6 域 Agent + 治理型 Skill Management Agent、路由/子图、Tool Gateway 风险分级、审批中断、Skill/Prompt/模型治理、RAG/语义层、执行模型、可观测与分阶段落地）。
- `README.md`：说明本文件夹的整体作用、其中每个文件和子文件夹的作用。
