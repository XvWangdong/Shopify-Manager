# spec/domains/shared

本目录为 **全域共享底座（Shared Foundation）** 的设计文档目录，与 `product/`、`marketing/`、`trade/`、`service/`、`finance/`、`intelligence/`、`platform/` 七个业务域目录同级。

> 定位：共享底座**不是第 8 个业务域**，不对应 UI 一级导航或业务页面，不拥有业务状态；它为 7 个业务域与 `agent` 运行时提供跨域复用的最小公共内核：站点上下文、字典参考数据、业务编号、文件对象、幂等记录、Outbox/Inbox、事件契约与操作审计。业务数据仍归各业务域，平台能力（连接/凭证/审批/调度/迁移/Skill/Tool/Prompt）仍归 `platform`。

## 基本信息

- 文档目录：`spec/domains/shared/`
- 后端模块建议：`backend/app/shared/`（共用内核，不承载业务状态；各域模块通过共享库/内部契约调用）
- PostgreSQL schema：`shared`（独立于 7 个业务 schema 与 `agent` schema）
- API 前缀：`/api/v1/shared`（用户/管理可见接口）；内部服务接口见 `api-design.md` §8
- 权限点：复用平台域 IAM 的权限点 `platform:admin`、`platform:file`、`platform:audit_read`；站点与字典读取只需已登录并按站点范围裁剪
- 对应 PRD：不新增业务功能编号，支撑 F1–F16 的跨域公共约束（含 AC-NFR 的站点隔离、幂等、审计、事件一致性）
- 默认 Agent：无（共享底座不直接暴露给 Agent；Agent 经 Tool Gateway 调用域工具，运行时内部使用共享库）

## 文件

- `README.md`：本目录说明、定位、边界与与现有文档的收敛关系
- `data-model-design.md`：`shared` schema 数据表、字段类型、索引约束、RLS、保留策略与迁移收敛方案
- `api-design.md`：`/api/v1/shared` API 接口、JSON 数据格式、错误码、事件底座、内部共享契约

## 子目录

- `steps/`：分阶段实施计划、任务清单与进度（`steps/README.md` 阶段总览，`steps/status.md` 当前状态）；后续可按需补充 `design/`、`dev/` 等，新建目录需按仓库 `AGENTS.md` 补充 `README.md`。

> 实现状态（2026-12-29）：已按 `steps/` 完成 `shared` 后端模块（阶段 00–05，42/42 任务）；能力补齐已完成保留清理定时任务、S3 兼容存储适配器、RabbitMQ/Kombu 事件发布适配器与 PostgreSQL 集成测试（默认跳过）；全量测试 87 passed, 2 skipped，详见 `steps/status.md`；后端实现见 `backend/app/shared/README.md`。

## 职责范围

| 能力 | 说明 | 对应表 / API |
|---|---|---|
| 站点上下文 | 站点/店铺注册表唯一来源，供 7 域与平台 IAM 站点范围引用；提供站点列表与启动数据 | `shared.store`、`/stores`、`/bootstrap` |
| 字典与参考数据 | 币种/国家/时区/单位/平台/承运商等全局字典，带缓存与版本 | `shared.dictionary_type`、`shared.dictionary_item`、`/dictionaries` |
| 业务编号 | 跨域统一的编号序列定义与并发安全分配（`C-1001`、`DD-2001`、`SPU-1001`、`SO-8821`、`AP-01` 等） | `shared.code_sequence`、`shared.code_sequence_counter`、`/internal/codes/reserve` |
| 文件对象 | 对象存储预签名上传、扫描状态机、文件元数据与业务实体关联 | `shared.file_object`、`shared.file_link`、`/files/*` |
| 幂等记录 | 写接口统一 `Idempotency-Key` 去重与首次响应重放 | `shared.idempotency_record`（中间件/共享库） |
| 事件底座 | Transactional Outbox、消费幂等 Inbox、事件契约注册与运维重试 | `shared.outbox_event`、`shared.inbox_event`、`shared.event_contract`、`/events/*` |
| 操作审计 | 全系统操作审计只追加存储与查询（按月分区、不可改删） | `shared.audit_log`、`/audit-logs` |

## 不负责（边界）

- **不拥有业务状态**：商品/候选/尽调/广告/订单/库存/客户/工单/财务/指标等业务数据仍在各自 schema；共享底座不保存业务对象主体。
- **不提供平台管理能力**：外部连接与凭证（`platform.connection`/`secret_ref`）、IAM 用户/角色/站点范围（`platform.app_user` 等）、审批中心、调度、迁移、Skill/Tool/Prompt 治理、导出任务、站内通知、登录审计、外部 Webhook 去重仍归 `platform`。
- **不直连业务表**：共享底座 API/Worker 不读写业务域 schema；跨域只经领域 API、领域事件或只读模型。
- **不存外部密钥明文**：不使用/不存储第三方凭证；文件对象不接收密钥类内容。
- **不做 Agent 业务决策**：共享底座不注册业务 Tool；Agent 运行时经 Tool Gateway/审批/域工具访问业务能力。

## 设计原则

1. **最小公共内核**：只有"所有域都需要且不归属任一业务域"的可复用能力才进入 `shared`；有业务语义/所有者的能力留在对应域。
2. **无业务状态所有权**：共享底座只保存基础设施元数据（站点、字典、编号、文件元数据、幂等、事件、审计），不成为业务数据的第二来源。
3. **契约稳定、实现可替换**：各域通过共享库/内部契约访问 `shared`，不跨 schema 直接写表；`shared` 内部实现（对象存储、扫描、Relay）可替换。
4. **站点隔离与 RLS 兜底**：带 `store_id` 的表按站点范围过滤并启用 RLS；公司级/平台级共享数据显式标注 `store_id IS NULL` 语义。
5. **只追加与幂等**：审计日志、事件 Outbox/Inbox 不可变或只按状态推进；写接口统一幂等；事件至少一次投递、消费幂等去重。
6. **事务边界清晰**：业务域在同一数据库事务内写业务表 + `shared.outbox_event`；共享 Relay 独立投递；消费者的 `shared.inbox_event` 去重与业务写入同事务。
7. **审计可追溯**：所有写动作、越权拒绝、审批/外部调用记录 `shared.audit_log`（脱敏、不记录密码/token/密钥）。
8. **无 UI 优先**：共享底座不新增业务页面；仅提供启动数据、全局上传与平台管理页所需接口。

## 与 7 个业务域的关系

| 业务域 | 使用共享底座的方式 | 业务数据归属（不在 shared） |
|---|---|---|
| `product` 商品 | 站点上下文、编号（候选/尽调/SPU/Listing）、文件上传与素材对象、事件 Outbox/审计 | 候选、尽调、SPU/SKU、内容、素材、Listing |
| `marketing` 营销 | 站点上下文、编号、素材文件引用、事件 Outbox/审计 | 广告草稿、复盘参考、邮件活动/发送 |
| `trade` 交易 | 站点上下文、编号（订单/采购/退款）、物流面单文件、事件 Outbox/Inbox/审计 | 订单、采购、库存、履约、售后 |
| `service` 客服 | 站点上下文、编号（工单）、文件附件、事件 Outbox/Inbox/审计 | 客户、会话、消息、工单、黑名单 |
| `finance` 财务 | 站点上下文、编号（充值/提成/对账）、发票/对账文件、事件 Outbox/Inbox/审计 | 站点归属快照、成本、利润、提成、对账 |
| `intelligence` 数据 | 站点上下文、只读字典/文件元数据（经只读账号/副本）；不写共享业务数据 | 指标口径、语义层、看板、分析快照 |
| `platform` 平台 | 站点主数据、文件对象、审计、幂等、事件底座；对共享底座做管理入口与能力编排 | 用户/角色/站点授权、连接/凭证、审批、调度、迁移、Skill/Tool/Prompt、导出、通知 |
| `agent` 运行时 | 运行记录仍在 `agent` schema；仅在服务侧使用共享库写事件/审计/文件；不直连业务库 | checkpointer、run/trace、工具调用 |

## 与现有文档的收敛关系（重要）

当前 `platform` 文档中部分通用底座能力（站点注册表、文件、审计、幂等、Outbox/Inbox）在本次设计中收敛到 `shared`。**设计目标态以本目录为准；过渡期兼容路径见下。**

| 既有归属（现行文档） | 目标归属（`shared`） | 说明 |
|---|---|---|
| `platform.store` | `shared.store` | 站点唯一来源；`platform.user_site_scope.store_id`、`connection.store_id` 改为逻辑引用（跨 schema 不建 DB FK），ID 保持不变 |
| `platform.file` | `shared.file_object` + `shared.file_link` | 新增通用业务关联表 `file_link`；导出/业务附件统一引用 `file_id`；已迁移 ID 保持不变 |
| `platform.audit_log` | `shared.audit_log` | 全系统操作审计；`platform.login_audit` 仍留在 platform（认证安全日志） |
| `platform.idempotency_key` | `shared.idempotency_record` | 统一 `Idempotency-Key` 中间件/共享库 |
| `platform.outbox_events`、各域 `<domain>.outbox_events` | `shared.outbox_event` | 单表集中 Relay，按 `producer`/RLS 隔离各域读写 |
| `platform.event_inbox`、各域 `<domain>.event_inbox` | `shared.inbox_event` | 按 `(consumer, event_id)` 去重，支持同域多消费者 |
| 事件契约（当前散落在文档/代码） | `shared.event_contract` | 事件类型 + schema 版本注册表，供契约测试与 Relay 校验 |

保留在 `platform`（不迁移）：`app_user`、`role`、`user_role`、`user_site_scope`、`user_invitation`、`password_reset_token`、`secret_ref`、`connection`、`oauth_state`、`connection_sync_run`、`connection_log`、`webhook_event`、`approval_request`、`approval_step`、`scheduled_job`、`job_run`、`job_log`、`migration_*`、`skill`/`skill_version`/`skill_eval_run`、`prompt_*`、`tool_registry`、`export_job`、`email_send_task`/`email_send_recipient`、`notification`、`login_audit`。

API 路径收敛（过渡期旧路径保留别名/代理一个版本周期，随后下线）：

| 旧路径 | 新路径 |
|---|---|
| `GET /api/v1/platform/stores` | `GET /api/v1/shared/stores` |
| `/api/v1/platform/files/*` | `/api/v1/shared/files/*` |
| `GET /api/v1/platform/audit-logs` | `GET /api/v1/shared/audit-logs` |

> 收敛顺序、数据迁移与判定标准见 `data-model-design.md` §7；平台域文档顶部的收敛说明会同步标注"以 shared 为准"。

## 相关文档

- `../../data-model-conventions.md`：全局数据模型约定
- `../../api-conventions.md`：全局 API、错误码、事件信封与幂等约定
- `../../domain-module-design.md`：7 大业务域、平台域、Agent 与跨域对象划分
- `../../agent-design.md`、`../../agent-data-model-design.md`、`../../agent-api-design.md`：Agent 运行时与工具网关（使用共享底座但不直连业务库）
- `../platform/data-model-design.md`、`../platform/api-design.md`：平台域（过渡期将通用底座收敛至 shared）
- `./data-model-design.md`、`./api-design.md`：本目录详细设计
