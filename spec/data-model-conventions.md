# Shopify 独立站 ERP · 数据模型与数据库通用约定

> 位置：`spec/data-model-conventions.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：API、事件与工作台约定见 `spec/api-conventions.md`；各域数据表见 `spec/domains/<domain>/data-model-design.md`；Agent 运行时表见 `spec/agent-data-model-design.md`。
> 说明：本文定义全系统通用的数据库/schema、命名、字段类型、金额与时间存储、站点隔离与 RLS、审计字段、只追加与 Outbox/Inbox 存储等约定。API 响应信封、错误码、幂等、站点隔离、事件信封与工作台 BFF 见 `spec/api-conventions.md`。

---

## 1. 范围与原则

- 7 个业务域各占一个 PostgreSQL schema：`product`、`marketing`、`trade`、`service`、`finance`、`intelligence`、`platform`；另设**全域共享底座** `shared` schema（非业务域，承载站点/字典/编号/文件/幂等/Outbox-Inbox/事件契约/审计等公共内核，详见 `spec/domains/shared/data-model-design.md`）；Agent 运行时独立使用 `agent` schema（不计入 7 域）。
- 域名即 API 前缀：`/api/v1/{domain}/...`；共享底座使用 `/api/v1/shared/...`；工作台聚合使用 `/api/v1/workbench/...`；Agent 使用 `/api/v1/agent/...`；登录认证使用 `/api/v1/auth/...`。
- 一域一 schema；跨 schema 禁止直接 JOIN/写入，跨域只通过领域 API、领域事件或只读模型。
- 所有写操作必须携带用户身份 + 站点范围校验；后端强制校验，不信任前端传参；越权返回 `403` 并写审计。
- 金额/费率禁止浮点误差：数据库用 `numeric`，API JSON 用十进制字符串。
- 所有时间存 UTC `timestamptz`；仅展示用本地时区由前端或 `timezone` 字段转换。
- 详细系统边界、风险分级（R0–R3）、审批与 Agent 约束以 `spec/agent-design.md`、`spec/technical-decision.md` 为准。

---

---

## 2. 数据库通用约定

| 项 | 约定 |
|---|---|
| Schema | `product` / `marketing` / `trade` / `service` / `finance` / `intelligence` / `platform`；全域共享底座 `shared`（非业务域）；Agent 运行时为独立 `agent` |
| 命名 | 表名小写下划线复数（如 `candidates`、`due_diligences`、`purchase_orders`）；字段小写下划线；枚举用 `varchar + CHECK` 或 PG enum，文档统一写枚举值 |
| 主键 | `id uuid primary key default gen_random_uuid()`（UUIDv7 优先）；业务编号单独 `code`/`*_no`，加唯一索引；大表/追加表（如消息、流水、审计）如需自增排序可保留 `bigserial` 主键但须另设 `seq`/声明对外 ID 契约，不混用跨域引用 |
| 外键 | 域内 FK 必须；跨域不建 DB FK，只存 `*_id` + 应用层校验/事件引用；跨域引用字段文档标注「逻辑引用」 |
| 多站点 | 站点化表带 `store_id uuid not null` + 索引 `(store_id, ...)` + RLS；公司级表 `store_id` 可空并注明共享语义 |
| 金额 | `numeric(18,2)`（汇总/大额 `numeric(20,2)`）；单价/成本 `numeric(18,4)`；汇率 `numeric(18,8)`；比率/置信度 `numeric(9,6)`；禁止 `float/double`；有符号金额（冲正/调整）须明确正负语义并加 CHECK |
| JSON | 仅存无固定 schema 的扩展/快照/原始响应；需检索的字段独立成列并建索引 |
| 状态与时间线 | 状态字段 `status varchar`；状态变更写 `*_status_history` / `*_timeline_events` / `platform.audit_log`（按域选择，文档列明） |
| 追加写 | 财务账务（成本/分摊/冲正）、审计日志、库存流水只追加；修改用反向/调整记录，不 UPDATE 历史金额 |
| Outbox | **目标态**统一写 `shared.outbox_event`（见 `spec/domains/shared/data-model-design.md`；事务内写业务表 + outbox，由共享 Relay 投递 RabbitMQ）；过渡期旧 `<domain>.outbox_events`/`platform.outbox_events` 按 shared 收敛方案迁移下线 |
| Inbox/幂等 | **目标态**统一写 `shared.inbox_event`（按 `(consumer, event_id)` 唯一去重，另记录 `consumer_domain/event_type/idempotency_key/status/attempts/received_at/processed_at`）；过渡期旧 `<domain>.event_inbox` 迁移下线；不重复处理 |
| 索引 | 列表默认 `(store_id, status, created_at desc)`；业务码唯一；外部 ID 唯一 `(store_id, external_id)`；大表按时间分区、按需 `created_at` BRIN 索引 |
| 大对象 | 原始 HTML/截图/生成图片/视频/报告/导出文件入 S3，表只存 `object_ref`（bucket/key）、`sha256`、大小、MIME；不把大内容塞进 JSONB |
| 删除 | 业务对象以状态归档/停用为主，不做物理删除；隐私删除/清理按留存策略记录审计 |
| 审计字段 | `created_at`、`created_by`、`updated_at`、`updated_by`、`version`；只追加表仅需 `created_at`/`created_by` |
| 迁移 | Alembic 按域管理；每域 migration 只操作本 schema；共享底座 `shared` schema 由其基线迁移独立管理（域迁移不得修改 shared）；上线前跑 schema 边界检查 |

### 2.1 通用枚举：任务状态

`queued` → `running` → `succeeded` | `partially_succeeded` | `failed` | `cancelled`；对外 `status_label` 由前端映射。

### 2.2 通用枚举：风险等级

`R0` 只读、`R1` 草稿/建议、`R2` 受控外部写（需审批）、`R3` 资金与不可逆（永不自动，仅人工审批后由域执行）。

### 2.3 通用枚举：Approve 状态

`pending`（待审批）、`partially_approved`（多步/双审批已通过部分步骤，待其余审批人）、`approved`（已通过）、`rejected`（已拒绝）、`transferred`（历史兼容/转交中，平台实现中转交写 `approval_step` 后可回到 `pending`）、`cancelled`（已取消）、`expired`（超时关闭）。

---

---

## 3. 待确认项（数据模型）

1. 各域表结构中的待确认项分别记录在对应 `data-model-design.md` 末尾。
2. 一域一 schema、`store_id` + RLS、Outbox/Inbox 与只追加账务约定需在 Alembic 迁移与 DB 权限中落地校验。
