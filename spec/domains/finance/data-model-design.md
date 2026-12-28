# 财务域（Finance）数据表设计

> 位置：`spec/domains/finance/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F13、US-12）、`../../domain-module-design.md`（4.5）、`../../agent-design.md`（5.4 候选子图）、`../../ui-draft/page-designs.md`（3.6 财务域）、`../../data-model-conventions.md`、`./api-design.md`
> 前端页面：`frontend/src/pages/finance.tsx`
> 说明：本文定义 finance 域 `finance` schema 的数据表、字段类型、索引约束与数据归属；API 接口、JSON 请求/响应格式、错误码与事件见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。

---

## 1. 域边界与页面映射

- schema：`finance`
- 子模块：站点归属（`assignment`）、充值管理（`recharge`）、成本（`cost`）、利润（`profit`）、提成（`commission`）、对账（`reconcile`）。
- 消费/只读引用：交易域订单/退款/库存事件与只读 API（销售、退款、物流成本线索）；营销域广告花费/充值分摊；商品域成本基线；平台域站点注册/审批/文件、用户/运营。汇率由财务域维护（`finance.exchange_rate`），其他域只读引用财务域汇率接口。
- 不负责：订单/退款执行（trade）、广告数据采集（marketing）、数据域看板展示（intelligence 只读消费本域指标/口径，不修改财务口径）。
- 权限点建议：`finance:read`、`finance:assignment`、`finance:recharge`、`finance:cost`、`finance:profit`、`finance:commission`、`finance:reconcile`、`finance:caliber`、`finance:approve`、`finance:export`。

| 页面路由 | 页面 | 对应 API 资源 |
|---|---|---|
| `/finance-assignment` | 站点归属 | `/assignments`、`/ownership-snapshots` |
| `/finance-recharge` | 充值管理 | `/recharges` |
| `/finance-cost` | 成本 | `/costs`、`/cost-imports` |
| `/finance-profit` | 利润 | `/profits` |
| `/finance-commission` | 提成 | `/commissions`、`/calibers` |
| `/finance-reconcile` | 对账 | `/reconcile-batches` |

---

---

## 2. 数据表（schema `finance`）

### 2.1 `finance.site_assignment`（站点归属，当前/期间）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NOT NULL | 逻辑引用平台站点；一个站点一个运营归属 |
| store_code | varchar(16) | 展示短码，如 `S01` |
| operator_id | uuid NOT NULL | 运营（逻辑引用 platform.user） |
| operator_name | varchar(128) | 展示名快照（或联表补充） |
| period | char(7) | 生效期间 `YYYY-MM`（如 `2026-11`） |
| status | varchar(16) | `active`（生效）/ `pending_confirm`（待确认）/ `superseded`（已被新期间替换） |
| snapshot_id | uuid NULL FK → ownership_snapshot.id | 已生成期间快照 |
| effective_from / effective_to | date NULL | 生效起止 |
| updated_by | uuid | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 唯一索引：`(store_id, period)`（当前表每个站点/期间一行）；索引：`(period, operator_id)`、`(store_id, status)`。
- 约束：本表保存当前归属（可变，带 `version` 乐观锁）；每次变更在同一事务内追加 `site_assignment_history` 并更新当前行；快照生成后该期间归属冻结（`snapshot_id` 非空），不得再变更，需先作废/重开快照（审计留痕）。历史追溯以 `site_assignment_history` 为准。

### 2.2 `finance.site_assignment_history`（归属变更历史）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid | 站点 |
| period | char(7) | 期间 |
| old_operator_id | uuid NULL | 原运营 |
| new_operator_id | uuid | 新运营 |
| changed_by | uuid | 操作人 |
| reason | varchar(256) NULL | 原因/备注 |
| created_at | timestamptz | |

- 前端「查看历史」时间线按 `(store_id, period)` 倒序展示；索引 `(store_id, created_at desc)`。

### 2.3 `finance.ownership_snapshot`（期间归属快照）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| period | char(7) | 期间 |
| store_id | uuid | 站点 |
| store_code | varchar(16) | 短码 |
| operator_id | uuid | 归属运营 |
| snapshot_payload | jsonb | 冻结内容 `{store_id, store_code, operator_id, operator_name, period, frozen_at, rule:"USD · 期间快照"}` |
| status | varchar(16) | `frozen`（已冻结）/ `void`（作废，保留审计） |
| frozen_by / frozen_at | uuid / timestamptz | 冻结留痕 |
| voided_by / voided_at / void_reason | uuid / timestamptz / text NULL | 作废留痕 |
| created_by / created_at | uuid / timestamptz | 审计 |
| version | integer | 乐观锁（冻结/作废时递增） |

- 唯一索引：`(period, store_id) WHERE status='frozen'`。快照冻结后期间归属不再变更；历史提成/利润引用 `snapshot_id`。作废需 `POST /ownership-snapshots/{id}/actions/void`（`finance:assignment` + `finance:approve`），同事务置 `status='void'`、清空对应 `site_assignment.snapshot_id` 并写审计/事件；作废后可重新生成快照。

### 2.4 `finance.recharge_request`（充值提报）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `RC-201` |
| store_id | uuid NOT NULL | 站点 |
| store_code | varchar(16) | 展示短码 |
| operator_id | uuid | 运营 |
| operator_name | varchar(128) | 快照/展示 |
| amount | numeric(18,2) | 金额（>0） |
| currency | char(3) | 币种，默认 USD（记账基准 USD） |
| note | varchar(512) NULL | 用途/备注（如 Meta 广告账户补充） |
| status | varchar(24) | `draft`（草稿）/ `pending_approval`（待审批）/ `approved`（已审批）/ `allocated`（已分摊）/ `rejected` / `cancelled` |
| approval_id | uuid NULL | 逻辑引用 platform.approval_request |
| requested_by / created_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| approved_at / approved_by | timestamptz / uuid NULL | |
| allocated_at | timestamptz NULL | |
| version | integer | 乐观锁 |

- 索引：`(store_id, status, created_at desc)`、`(period? 无，日期用 created_at/approved_at 过滤)`；审批通过后由财务统一充值并按 `recharge_allocation` 分摊（分摊合计 = 充值金额，不可超额）。
- 资金动作（充值/统一充值）必须人工审批；未审批不得标记已审批/分摊（`422 FINANCE_RECHARGE_APPROVAL_REQUIRED`）。

### 2.5 `finance.recharge_allocation`（充值分摊明细）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| recharge_request_id | uuid FK | 充值提报 |
| store_id | uuid | 分摊站点（可与提报站点不同，按站点期间分摊） |
| period | char(7) | 归属期间 |
| target_type | varchar(24) | `ad_account` / `site_period` / `platform_fee` / `other` |
| target_ref | varchar(128) NULL | 目标引用（如广告账户 ID） |
| platform | varchar(16) NULL | 若为广告账户，平台 |
| allocated_amount | numeric(18,2) | 有符号金额：`original` 为正，`reversal` 为负（冲减） |
| currency | char(3) | 默认 USD |
| entry_type | varchar(16) | `original`（原始分摊）/ `reversal`（冲正） |
| reverses_allocation_id | uuid NULL FK → recharge_allocation.id | 冲正反向引用（部分冲正允许多条） |
| note | varchar(256) NULL | |
| created_by / created_at | uuid / timestamptz | 审计（只追加） |

- 索引：`(recharge_request_id)`、`(store_id, period)`；约束：`original` 金额合计 = 充值金额；含冲正后的净额不得超过充值金额且不得为负（冲正累计不超过原分摊）；分摊与冲正只追加（禁止 UPDATE/DELETE），冲正通过 `POST /recharges/{id}/allocations/{allocation_id}/actions/reverse` 生成负向 `reversal` 记录。apply/allocation 必须在事务内对 `recharge_request` 行 `SELECT ... FOR UPDATE` 并校验 `version`，防止并发重复分摊。
- 冲正约束：冲正时在事务内锁定 `recharge_request` 与原分摊行（`SELECT ... FOR UPDATE`），校验目标 `entry_type='original'`、汇总既有冲正后净额不为负；DB 约束 `CHECK ((entry_type='original' AND allocated_amount > 0) OR (entry_type='reversal' AND allocated_amount < 0 AND reverses_allocation_id IS NOT NULL))`，禁止冲正一条 `reversal`。

### 2.6 `finance.cost_import_batch`（成本导入批次）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| source | varchar(24) | `cost_import` / `logistics_import` / `platform_bill` / `manual_adjust` |
| store_id | uuid NULL | 站点（批次可不限定） |
| period | char(7) | 期间 |
| file_id | uuid NULL | 平台文件（明细来源） |
| mapping | jsonb | 字段映射/导入配置 |
| rows_total / rows_success / rows_failed | integer | 导入统计 |
| status | varchar(16) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` |
| error_summary | jsonb NULL | 失败行摘要 |
| imported_by / created_by | uuid | 审计 |
| created_at | timestamptz | 审计 |

### 2.7 `finance.cost_entry`（成本条目，只追加账务）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| type | varchar(24) | `product_cost`（商品成本）/ `logistics_cost`（物流成本）/ `platform_fee`（平台费）/ `plugin_fee`（插件费）/ `refund`（退款）/ `other_cost`（其他成本） |
| store_id | uuid NOT NULL | 站点（费用归属站点，RLS；公司级待分摊费用须先经分摊/拆分明细归属到具体站点，不得写 NULL 站点直接入账） |
| store_code | varchar(16) | 展示短码 |
| sku_id | uuid NULL | 逻辑引用 `product.sku.id`（商品/物流成本按 SKU） |
| sku_code | varchar(64) NULL | 快照 |
| amount | numeric(18,2) | 有符号金额：`original`/`adjustment` 正负按业务方向（成本类正数、冲减/退款为负数）；`reversal` 必须为负（`CHECK (entry_type <> 'reversal' OR amount < 0)`），聚合时直接求和 |
| currency | char(3) | 默认 USD |
| period | char(7) | 归属期间 `YYYY-MM` |
| occurred_at | timestamptz | 业务发生时间 |
| source | varchar(24) | `product_library`（商品库）/ `logistics_import`（物流导入）/ `platform_bill`（平台账单）/ `order_event`（订单事件）/ `cost_import`（成本导入）/ `manual_adjust`（手工调整）/ `reversal`（冲正） |
| source_ref_type | varchar(32) NULL | 来源对象类型（如 `order`、`refund`、`purchase_receipt`、`cost_import_batch`、`ad_spend`） |
| source_ref_id | uuid NULL | 来源对象 ID（逻辑引用） |
| entry_type | varchar(16) | `original`（原始）/ `adjustment`（调整）/ `reversal`（冲正） |
| reverses_entry_id | uuid NULL FK → cost_entry.id | 冲正/调整指向的原条目 |
| import_batch_id | uuid NULL FK → cost_import_batch.id | 导入批次 |
| note | varchar(512) NULL | 调整原因/备注 |
| created_by / created_at | timestamptz | 操作人/时间（只追加，无 updated_at） |
| idempotency_key | varchar(128) UNIQUE | 幂等键（如 `cost:{source}:{source_ref_id}`） |

- 索引：`(period, store_code)`、`(store_id, period, type)`、`(sku_id, period)`、`(source_ref_type, source_ref_id)`。
- 只追加：不 UPDATE/DELETE 金额；前端「调整成本」= 插入 `entry_type=adjustment`（可正可负）或 `reversal`（负金额）新条目并保留原来源；期间已冻结/利润已确认后调整需冲正并生成新利润版本（冻结期间返回 `422 FINANCE_PERIOD_FROZEN`，提示先重算/生成新版本；导入锁定期返回 `422 FINANCE_COST_PERIOD_LOCKED`）。
- 退款成本/冲减：由 `trade.refund.executed` 事件写入 `type=refund` 的条目（或由利润计算按事件抵扣，本文设计为可入成本条目，保证可追溯）。

### 2.8 `finance.caliber_version`（财务口径版本）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| scope | varchar(16) | `profit`（利润口径）/ `commission`（提成口径）/ `general` |
| caliber_version | varchar(16) | 口径版本号，如 `v1.2`；与 `scope` 唯一（对外 JSON 字段名统一为 `caliber_version`） |
| name | varchar(128) | 名称 |
| definition | jsonb | 口径定义：`{formula, components[], commission_rate?, period_rule, refund_cross_period_rule, notes}` |
| owner | varchar(64) | 口径 owner（如「财务」） |
| status | varchar(16) | `draft` / `active`（生效）/ `archived` |
| effective_from / effective_to | date NULL | 生效区间 |
| change_note | text NULL | 变更说明 |
| approved_by / approved_at | uuid / timestamptz NULL | 审批留痕 |
| created_by / created_at / updated_at | | |
| version | integer | 乐观锁（每次更新 +1） |

- 唯一索引：`UNIQUE (scope, caliber_version)`（全状态，归档版本号不可复用）、部分唯一索引 `(scope) WHERE status='active'`（每个 scope 仅一个 active 版本）；只有 `active` 版本参与计算；发布新版本时同事务将同 scope 旧 `active` 置 `archived` 再激活新版本；新旧版本并存，历史报表引用其计算时的 `caliber_version_id`。对外 JSON 字段统一使用 `caliber_version` 表示口径版本号（不复用乐观锁 `version`，也不使用裸 `version`）。
- 默认值示例：利润口径 v1.2：`净利润 = 销售额 - 广告费 - 成本 - 物流 - 退款`；提成口径 v1.2：`提成 = 净利润 × 8%`，`period_rule=natural_month`，`owner=财务`。

### 2.9 `finance.exchange_rate`（汇率）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| base_currency | char(3) | 基准，默认 USD |
| quote_currency | char(3) | 原币种 |
| rate | numeric(18,8) | 1 quote_currency = rate base_currency |
| rate_date | date | 汇率日期（或期间首日） |
| period | char(7) NULL | 可选期间绑定 |
| source | varchar(64) | 来源（如 `ECB` / 手工） |
| created_by / created_at | uuid / timestamptz | 审计（只追加） |

- 唯一索引：`(base_currency, quote_currency, rate_date)`；汇率缺失时利润/结算批算返回 `422 FINANCE_EXCHANGE_RATE_MISSING` 并阻止结算（PRD F13 边界）。

### 2.10 `finance.profit_snapshot`（站点利润快照）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 利润快照 ID（对外返回 `profit_snapshot_id`） |
| period | char(7) | 期间 |
| store_id | uuid | 站点 |
| store_code | varchar(16) | 短码 |
| ownership_snapshot_id | uuid NULL FK → ownership_snapshot.id | 期间归属快照（来自 ownership_snapshot，避免与利润快照 `id` 混淆） |
| caliber_version_id | uuid FK → caliber_version.id | 计算口径版本 |
| currency | char(3) | 记账基准 USD |
| sales_amount | numeric(20,2) | 销售额 |
| ad_spend_amount | numeric(20,2) | 广告费 |
| product_cost_amount | numeric(20,2) | 商品成本 |
| logistics_cost_amount | numeric(20,2) | 物流成本 |
| platform_fee_amount | numeric(20,2) | 平台/支付费 |
| other_cost_amount | numeric(20,2) | 其他成本/插件费 |
| refund_amount | numeric(20,2) | 退款 |
| cost_amount | numeric(20,2) | 成本合计（展示用）= `product_cost_amount + platform_fee_amount + other_cost_amount`，**不含物流**（物流单独列示，避免前端公式重复扣减） |
| net_profit | numeric(20,2) | 净利润 |
| net_margin | numeric(9,6) | 净利率（net/sales） |
| status | varchar(16) | `draft`（草稿/待确认）/ `confirmed`（已确认）/ `frozen`（已冻结/已结算） |
| is_current | boolean | 是否为该 `(period, store_id)` 当前有效快照（历史被替代行保留原状态且不可变） |
| supersedes_id | uuid NULL FK → profit_snapshot.id | 重算时指向被替代的上一版快照（保留历史可追溯） |
| superseded_by_id | uuid NULL FK → profit_snapshot.id | 被哪一新版本替代（便于下钻追溯） |
| computed_at | timestamptz | 计算时间 |
| computed_by | uuid NULL | 系统/用户 |
| source_event_watermark | timestamptz NULL | 消费事件位点/统计截止（可追溯） |
| note | text NULL | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 唯一索引：`(period, store_id) WHERE is_current`（每个站点/期间仅一条当前快照，切换口径亦在事务内先置旧行 `is_current=false`）；`(supersedes_id) WHERE supersedes_id IS NOT NULL`（防重算分叉）；`(period, store_id, caliber_version_id, status)` 普通索引。结算基线读取 `frozen AND is_current`。
- 状态迁移：计算生成 `draft, is_current=true`；`confirm` → `confirmed`；`freeze` → `frozen`（需 `finance:approve`）；重算/切换口径时同事务将旧行置 `is_current=false`（旧行状态保持原值不可变，并写 `superseded_by_id=新ID`），新增 `draft` 且 `supersedes_id=旧ID, is_current=true`。同一 `(period, store_id)` 任一时刻最多一条 `is_current`。
- 约束：`net_profit = sales_amount - ad_spend_amount - product_cost_amount - logistics_cost_amount - platform_fee_amount - other_cost_amount - refund_amount`（快照分项列均为非负绝对值，`refund_amount = ABS(SUM(refund 明细))`）；`profit_snapshot_item.amount` 按符号约定求和应等于 `net_profit`；`cost_amount = product_cost_amount + platform_fee_amount + other_cost_amount`（口径变更时由口径定义驱动，快照记录明细与版本）。

### 2.11 `finance.profit_snapshot_item`（利润明细/下钻项）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| profit_snapshot_id | uuid FK → profit_snapshot.id | |
| category | varchar(24) | `sales` / `ad_spend` / `product_cost` / `logistics_cost` / `platform_fee` / `other_cost` / `refund` |
| source_domain | varchar(24) | `trade` / `marketing` / `product` / `finance` |
| source_type | varchar(32) | 如 `sales_order` / `refund` / `ad_metric_fact` / `cost_entry` / `recharge_allocation` |
| source_ref_id | varchar(128) NULL | 来源对象 ID（字符串以兼容 UUID 与 `ad_metric_fact` 的 bigint id/unique_key） |
| amount | numeric(20,2) | 有符号金额：`sales` 为正，`ad_spend`/`product_cost`/`logistics_cost`/`platform_fee`/`other_cost`/`refund` 为负；`net_profit = SUM(amount)`，快照列 `refund_amount` 存非负绝对值 `ABS(SUM(refund 明细))` |
| currency | char(3) | |
| meta | jsonb | 维度信息（SKU/账户/订单号等，脱敏） |
| created_at | timestamptz | |

- 索引：`(profit_snapshot_id, category)`；用于利润下钻「成本结构」与来源追溯。

### 2.12 `finance.commission_statement`（提成结算单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `CM-202611-001` |
| period | char(7) | 期间 |
| store_id | uuid | 站点 |
| store_code | varchar(16) | 短码 |
| operator_id | uuid | 运营（逻辑引用 platform.user） |
| operator_name | varchar(128) | 展示 |
| net_profit | numeric(20,2) | 净利润（来自利润快照/口径） |
| commission_rate | numeric(9,6) | 提成比例，默认 `0.080000` |
| commission_amount | numeric(20,2) | 提成金额 = net_profit × rate |
| currency | char(3) | 默认 USD |
| caliber_version_id | uuid FK → caliber_version.id | 提成/利润口径版本 |
| profit_snapshot_id | uuid NULL FK → profit_snapshot.id | 净利润来源快照 |
| ownership_snapshot_id | uuid NULL FK → ownership_snapshot.id | 归属快照（以期间快照为准） |
| status | varchar(24) | `pending_confirm`（待确认）/ `pending_approval`（待审批）/ `approved`（已通过）/ `rejected` / `superseded`（被新版本替代，不可结算）/ `settled`（已结算，终态） |
| approval_id | uuid NULL | 逻辑引用平台审批 |
| calculated_at / calculated_by | timestamptz / uuid | |
| submitted_at / decided_at | timestamptz NULL | |
| note | text NULL | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |
| superseded_by_id | uuid NULL FK → commission_statement.id | 被新版本替代的引用 |

| is_current | boolean | 是否为当前有效结算单版本 |
| supersedes_id | uuid NULL FK → commission_statement.id | 新版本替代的上一版结算单 |

- 唯一索引：`(period, store_id, operator_id) WHERE is_current`（每站点/期间/运营仅一条当前有效结算单，切换口径亦在同一事务先停用旧行）、`(period, store_id, operator_id) WHERE status='settled'`（每运营/期间仅一张已结算单，防重复结算）；`(supersedes_id) WHERE supersedes_id IS NOT NULL` 防分叉；索引 `(period, status)`、`(operator_id)`。
- 重算门禁：仅 `pending_confirm` / `pending_approval` / `rejected` 允许原地重算并写 `commission_recalc_record`（重算后重置为 `pending_confirm`、清空 `approval_id`/`submitted_at`，并取消平台旧审批单）；`approved` 禁止原地修改，须调用 `POST /commissions/{id}/actions/supersede` 新建 `is_current=true` 的新版本（旧版置 `status='superseded'`、`is_current=false`、`superseded_by_id` 指向新版）并重新审批；`settled` 为终态，禁止原地重算、supersede 或再次 settle（`422 FINANCE_COMMISSION_INVALID_STATE`），如需冲正须走独立负向调整/冲销单（后续扩展）。`approved` 经 `POST /commissions/{id}/actions/settle` 转 `settled` 并发 `finance.commission.settled`；`settle` 事务内锁定并强制校验 `status='approved' AND is_current=true AND superseded_by_id IS NULL AND approval_id 有效`。
- 审批消费：`platform.approval.decided` 必须校验 `approval_id` 等于当前记录 `approval_id` 且状态为 `pending_approval`，否则忽略并告警；取消/重算/新建替代版本时先调用平台取消旧审批单。
- 门禁：结算前需对账差异处理（`reconcile_diff_count > 0` 时提交审批返回 `422 FINANCE_RECONCILE_DIFF_UNRESOLVED`）；提成比例固定 8% 由口径定义，快照记录 `commission_rate` 可追溯。

### 2.13 `finance.commission_recalc_record`（提成重算记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| statement_id | uuid FK → commission_statement.id | 结算单 |
| old_net_profit / old_commission_amount | numeric(20,2) | 原值 |
| new_net_profit / new_commission_amount | numeric(20,2) | 新值 |
| reason | varchar(256) | 重算原因 |
| actor_id / created_at | uuid / timestamptz | 审计 |
| profit_snapshot_id | uuid NULL FK → profit_snapshot.id | 使用的利润快照 |

### 2.14 `finance.reconcile_batch`（对账批次）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `REC-01` |
| store_id | uuid NOT NULL | 站点（RLS；跨站对账需按站点拆批或授予公司级权限） |
| period | char(7) | 期间 |
| report_type | varchar(16) | `profit`（利润）/ `commission`（提成）/ `cost`（成本）/ `all` |
| status | varchar(16) | `pending`（待处理）/ `completed`（已完成）/ `failed` |
| diff_count | integer | 差异条目数 |
| summary | jsonb | `{detail:"退款跨期 2 条", impact:"净利润 -$120"}` |
| started_by / started_at | uuid / timestamptz | |
| completed_at | timestamptz NULL | |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 索引：`(store_id, period, report_type, status)`。

### 2.15 `finance.reconcile_item`（对账差异明细）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| batch_id | uuid FK → reconcile_batch.id | 批次 |
| store_id | uuid NOT NULL | 站点（RLS，与批次一致） |
| diff_type | varchar(32) | 如 `refund_cross_period`、`cost_duplicate`、`ad_spend_mismatch` |
| source_ref_type | varchar(32) NULL | 来源对象类型（如 `ad_metric_fact`、`cost_entry`、`refund`） |
| source_ref_id | varchar(128) NULL | 来源 ID（字符串以兼容 UUID 与 bigint/unique_key 来源） |
| detail | varchar(512) | 差异描述 |
| expected_amount / actual_amount | numeric(20,2) NULL | 期望/实际金额（可空） |
| diff_amount | numeric(20,2) NULL | 差异金额 |
| impact | varchar(256) NULL | 影响说明（如 `净利润 -$120`） |
| status | varchar(16) | `open`（待处理）/ `resolved`（已处理）/ `ignored`（忽略） |
| resolution_action | varchar(32) NULL | 处理动作枚举：`adjust_cost` / `recalculate` / `accept_as_is` / `ignore` / `other` |
| resolution_note | varchar(512) NULL | 处理说明 |
| resolved_by / resolved_at | uuid / timestamptz NULL | 处理人/时间 |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 索引：`(batch_id, status)`；resolve/ignore 必须带 `version` 并在事务内校验，`finance.reconciliation.item_resolved` payload 含 `resolution_action`。

### 2.16 `finance.commission_batch`（期间提成批量审批）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 批量审批对象 ID（`platform.approval_request.object_id`，`object_type='finance.commission_batch'`） |
| period | char(7) | 期间 |
| store_id | uuid NULL | 站点（跨站批次可空，仅公司级权限） |
| statement_ids | uuid[] | 包含的提成结算单 ID 列表 |
| approval_id | uuid NULL | 逻辑引用平台审批单 |
| status | varchar(16) | `pending_approval` / `approved` / `rejected` / `completed` |
| total_commission | numeric(20,2) | 本批提成合计 |
| created_by / created_at / updated_at | uuid / timestamptz | 审计 |
| version | integer | 乐观锁 |

- 索引：`(period, status)`、部分唯一 `(period) WHERE status='pending_approval'`（同期间最多一个待审批批次）；提交事务内锁定结算单、要求状态为 `pending_confirm`、写入批次 `approval_id` 到各结算单并建批次；平台 `platform.approval.decided` 按 `object_type='finance.commission_batch'`、`object_id=batch.id` 幂等回写，遍历 `statement_ids` 逐单校验当前 `approval_id` 匹配并更新批次/结算单。

### 2.17 `finance.outbox_events` / `finance.event_inbox`

Outbox / Inbox 表结构按 `../../data-model-conventions.md` 通用约定建表；生产事件清单见 `./api-design.md`；消费 `trade.*`、`marketing.*`、`platform.approval.decided` 按 `event_id` 幂等。

---

---

## 3. 待确认项

1. ~~利润口径 v1.2 中前端「成本」列展示聚合方式~~（已定稿：`cost_amount = product_cost_amount + platform_fee_amount + other_cost_amount`，物流单独列示；仍可随口径版本调整）。
2. 提成审批粒度：按期间汇总审批还是按运营/站点逐单审批；本文两种接口均预留，推荐期间汇总审批 + 明细留痕。
3. ~~对账差异是否阻断提成提交审批~~（已定稿：强制阻断，未处理差异 > 0 时提交审批返回 `422 FINANCE_RECONCILE_DIFF_UNRESOLVED`）。
4. 订单销售额归集时点：下单（`order.received`）还是支付确认/发货；建议按支付确认 + 口径配置，事件口径待财务确认。
5. 退款跨期归属规则（退款发生期 vs 原订单期）需按口径版本配置；本文 `caliber_version.definition.refund_cross_period_rule` 预留。
6. 成本期间锁定/反结流程（`confirmed/frozen` 后调整需冲正并重算，是否允许反结）待实现细化。
7. 充值「统一充值」是否对接外部充值通道/仅财务人工确认留痕：当前设计为审批通过后人工确认分摊，外部充值执行留痕在 `note/evidence` 扩展。
