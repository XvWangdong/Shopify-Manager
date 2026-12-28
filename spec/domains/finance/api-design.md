# 财务域（Finance）API 设计

> 位置：`spec/domains/finance/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F13、US-12）、`../../domain-module-design.md`（4.5）、`../../agent-design.md`（5.4 候选子图）、`../../ui-draft/page-designs.md`（3.6 财务域）、`../../api-conventions.md`、`./data-model-design.md`
> 前端页面：`frontend/src/pages/finance.tsx`
> 说明：本文定义 `/api/v1/finance` API 接口、JSON 数据格式、错误码、事件与页面动作映射；表结构见 `./data-model-design.md`；通用 API 约定见 `../../api-conventions.md`。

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

## 2. 关键数据结构

### 2.1 成本/利润计算口径（默认 v1.2 示例）

```json
{
  "scope": "profit",
  "caliber_version": "v1.2",
  "formula": "net_profit = sales_amount - ad_spend_amount - product_cost_amount - logistics_cost_amount - platform_fee_amount - other_cost_amount - refund_amount",
  "components": ["sales", "ad_spend", "product_cost", "logistics_cost", "platform_fee", "other_cost", "refund"],
  "period_rule": "natural_month",
  "refund_cross_period_rule": "attribute_to_refund_period_with_trace",
  "currency_base": "USD",
  "commission_rate": "0.080000"
}
```

- 前端利润页展示的摘要口径为「销售额 - 广告费 - 成本 - 物流 - 退款」；其中 `cost_amount`（前端「成本」列）固定定义为 `product_cost_amount + platform_fee_amount + other_cost_amount`（**不含物流**，物流单独减项），避免重复扣减；接口同时返回全部分项明细，口径变更须通过新 `caliber_version` 发布。
- 所有汇总使用后端 `numeric` 计算并保存，API 返回字符串小数。

### 2.2 提成计算示例

```json
{
  "period": "2026-11",
  "store_id": "uuid-s01",
  "operator_id": "uuid-zhangsan",
  "operator_name": "张三",
  "net_profit": "25800.00",
  "commission_rate": "0.080000",
  "commission_amount": "2064.00",
  "currency": "USD",
  "caliber_version": "v1.2",
  "status": "pending_confirm",
  "approval": { "required": true, "approver_role": "小组负责人" }
}
```

---

---

## 3. API 接口（`/api/v1/finance`）

### 3.1 站点归属与快照

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/assignments` | 站点归属列表 | `finance:read` | `period,operator_id,status,page` | 分页归属（站点/运营/期间/状态/快照是否生成/更新时间） |
| POST | `/assignments` | 分配/变更运营 | `finance:assignment` | `{store_id, operator_id, period, reason?}` | 归属记录 + 历史 + 审计；期间已有冻结快照则 `422 FINANCE_PERIOD_FROZEN` |
| GET | `/assignments/{store_id}/history` | 归属变更历史 | `finance:read` | `period?` | 变更历史时间线 |
| POST | `/ownership-snapshots` | 生成期间归属快照（冻结） | `finance:assignment` | `{period, store_ids?:[...]}` | `201 {period, snapshots:[{id, store_id, store_code, operator_id, period, status:"frozen"}]}`；幂等（已冻结返回现有同一 `id`，带 `Idempotent-Replayed: true`） |
| GET | `/ownership-snapshots` | 快照列表 | `finance:read` | `period,store_id,status,page,page_size` | 分页快照 |
| POST | `/ownership-snapshots/{id}/actions/void` | 作废归属快照（解冻归属，审计留痕） | `finance:assignment`（同时需 `finance:approve`） | `{reason, version}` | 快照 `void`、清空 `site_assignment.snapshot_id`，可重新生成；已生成利润快照引用该归属快照时返回 `422 FINANCE_PERIOD_FROZEN` |

**`POST /assignments` 请求/响应示例**

```json
// Request
{ "store_id": "uuid-s03", "operator_id": "uuid-wangwu", "period": "2026-11", "reason": "站点运营交接" }
// Response data
{
  "assignment": {
    "id": "uuid-assign-s03",
    "store_id": "uuid-s03",
    "store_code": "S03",
    "operator_id": "uuid-wangwu",
    "operator_name": "王五",
    "period": "2026-11",
    "status": "active",
    "snapshot_id": null
  },
  "history": { "old_operator_id": "uuid-lisi", "new_operator_id": "uuid-wangwu", "changed_by": "uuid-admin", "reason": "站点运营交接", "created_at": "2026-11-18T09:00:00Z" },
  "note": "归属变更仅追加历史，不追溯修改已冻结期间；请生成/确认期间快照"
}
```

### 3.2 充值管理

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/recharges` | 充值提报列表 | `finance:read` | `status,store_id,date_from,date_to,operator_id,page` | 分页提报（单号/站点/运营/金额/状态/日期/用途） |
| POST | `/recharges` | 新建充值提报草稿 | `finance:recharge` | `{store_id, operator_id, amount, currency?, note?, submit_approval?:false}` | `201` 提报（`draft`，或 `pending_approval` + `approval_id`） |
| GET | `/recharges/{id}` | 充值详情/时间线/分摊 | `finance:read` | — | 提报 + approval + allocations + timeline |
| PATCH | `/recharges/{id}` | 编辑草稿 | `finance:recharge` | 可改字段 + `version` | 提报 |
| POST | `/recharges/{id}/actions/submit-approval` | 提交审批（R3 资金动作） | `finance:recharge` | `{note?, version}` | `{status:"pending_approval", approval_id, approval_url}` |
| POST | `/recharges/{id}/actions/allocate` | 审批通过后分摊（事务内锁充值行与分摊汇总） | `finance:recharge` | `{allocations:[{store_id, period, target_type, target_ref?, platform?, amount}], version}` | 分摊明细 + 提报 `allocated`（`original` 分摊合计必须等于充值金额；已分摊后不可再次分摊，只能冲正；并发请求 `409 VERSION_CONFLICT`/`422 FINANCE_RECHARGE_INVALID_STATE`） |
| POST | `/recharges/{id}/allocations/{allocation_id}/actions/reverse` | 冲正已分摊金额（部分/全额） | `finance:recharge` | `{amount, reason, version}`（生成负向 `reversal` 记录，累计冲正不超过原分摊） | 冲正记录 + 提报净额；审计留痕 |
| POST | `/recharges/{id}/actions/cancel` | 取消（取消前调用平台取消关联审批单） | `finance:recharge` | `{reason, version}` | 提报 `cancelled`（仅 `draft/pending_approval`）；若处于 `pending_approval` 则同步取消平台审批，后续陈旧 `platform.approval.decided` 忽略并告警 |
| GET | `/recharges/{id}/allocations` | 分摊明细 | `finance:read` | — | 分摊/冲正记录 |

**`POST /recharges/{id}/actions/allocate` 请求/响应示例**

```json
// Request
{
  "allocations": [
    { "store_id": "uuid-s01", "period": "2026-11", "target_type": "ad_account", "platform": "meta", "target_ref": "meta-acct-s01", "amount": "1500.00" },
    { "store_id": "uuid-s02", "period": "2026-11", "target_type": "ad_account", "platform": "tiktok", "target_ref": "tiktok-acct-s02", "amount": "500.00" }
  ]
}
// Response data
{
  "recharge": { "id": "uuid-rc-201", "code": "RC-201", "status": "allocated", "allocated_at": "2026-11-18T10:30:00Z" },
  "allocations": [
    { "id": "uuid-alloc-1", "store_id": "uuid-s01", "period": "2026-11", "allocated_amount": "1500.00", "currency": "USD", "entry_type": "original" },
    { "id": "uuid-alloc-2", "store_id": "uuid-s02", "period": "2026-11", "allocated_amount": "500.00", "currency": "USD", "entry_type": "original" }
  ]
}
```

- 错误：未审批 `422 FINANCE_RECHARGE_APPROVAL_REQUIRED`；分摊合计不等于提报金额 `422 FINANCE_ALLOCATION_AMOUNT_MISMATCH`；已分摊再次分摊需先冲正（`422 FINANCE_RECHARGE_INVALID_STATE`）。

### 3.3 成本

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/costs` | 成本列表/汇总 | `finance:read` | `type,store_id,sku_id,period,source,date_from,date_to,page` | 分页成本条目 + `summary{total,by_type[],total_for_filter}` |
| POST | `/costs/imports` | 导入成本（文件/行，异步） | `finance:cost` | `{file_id?, rows?:[{type,store_id,sku_id?,amount,period,source,occurred_at}], mapping?}` | `202 {task_id, batch_id, status:"queued", poll_url}`；可轮询 `/cost-imports/{batch_id}` |
| GET | `/cost-imports/{id}` | 导入批次状态 | `finance:read` | — | 批次统计/失败行摘要 |
| GET | `/tasks/{task_id}` | 财务异步任务进度（计算/导入/导出；仅创建人或管理员且站点范围为任务范围子集） | `finance:read` | — | `{task_id,status,progress,error_code?,error_message?,retryable,result?}`；越权 `403`/`404` 并审计 |
| POST | `/costs/adjustments` | 调整成本（追加调整/冲正条目） | `finance:cost` | `{entry_id? 或 {type,store_id,sku_id?,amount,period,source}, adjustment_amount, reason, period?, entry_type:"adjustment"|"reversal"}` | `201` 新条目（`entry_type=adjustment`/`reversal`）；不改原条目；审计 |
| GET | `/costs/summary` | 按类型/站点汇总 | `finance:read` | `period,store_id` | 分组汇总（供 KPI/成本构成图） |
| POST | `/costs/export` | 导出成本（兼容便捷入口） | `export:data` + `finance:export` | 筛选条件 + format | `202 {task_id,status:"queued",poll_url}`（内部走 platform exports） |

**`POST /costs/adjustments` 请求/响应示例**

```json
// Request
{ "entry_id": "uuid-cost-entry-1", "adjustment_amount": "-20.00", "reason": "平台账单重复计入，冲正 20", "period": "2026-11" }
// Response data
{
  "entry": {
    "id": "uuid-cost-entry-2",
    "type": "platform_fee",
    "store_code": "S01",
    "amount": "-20.00",
    "currency": "USD",
    "period": "2026-11",
    "source": "reversal",
    "entry_type": "reversal",
    "reverses_entry_id": "uuid-cost-entry-1",
    "note": "平台账单重复计入，冲正 20",
    "created_at": "2026-11-18T10:40:00Z"
  },
  "original_entry": { "id": "uuid-cost-entry-1", "amount": "40.00", "note": "不变更，仅通过负向冲正条目冲减" },
  "note": "账务只追加、冲正用负向记录（聚合直接求和）；如期间利润已冻结将返回 422 FINANCE_PERIOD_FROZEN"
}
```

### 3.4 利润

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/profits` | 站点利润报表 | `finance:read` | `period,store_id,page` | 利润行（站点/销售额/广告费/成本/物流/退款/净利润）+ 合计 + `caliber_version` + `reconcile_diff_count` |
| GET | `/profits/{store_id}` | 站点利润下钻 | `finance:read` | `period` | 利润快照 + `items[]` 成本/构成明细 + 来源引用 |
| POST | `/profits/actions/calculate` | 计算/重算利润（批处理异步） | `finance:profit` | `{period, store_ids?:[...], caliber_version_id?, force_recalculate?:false}` | `202 {task_id,status:"queued",poll_url}`；已冻结期间/切换口径重算时同事务旧行置 `is_current=false`（原状态不可变，写 `superseded_by_id`），新版本 `draft` 且 `supersedes_id` 指向旧版 |
| POST | `/profits/{store_id}/actions/confirm` | 确认利润快照 | `finance:profit` | `{period, version}` | 快照 `draft → confirmed`（`is_current=true`） |
| POST | `/profits/{store_id}/actions/freeze` | 冻结利润快照（结算基线） | `finance:approve` | `{period, version}` | 快照 `confirmed → frozen`；冻结后调整成本需新版本重算 |
| POST | `/profits/{store_id}/actions/export` | 导出利润报表 | `export:data` + `finance:export` | `period` | `202 {task_id,status:"queued",poll_url}` |
| GET | `/calibers` | 口径版本列表 | `finance:read` | `scope,status` | 口径版本（含 definition/owner/status/effective） |
| GET | `/calibers/{id}` | 口径详情 | `finance:read` | — | 口径定义/owner/状态/生效区间 |
| POST | `/calibers` | 新建口径草稿 | `finance:caliber` | `{scope, caliber_version, name, definition, effective_from?}` | `201` 草稿 |
| POST | `/calibers/{id}/actions/publish` | 发布口径版本（审批/负责人确认；同 scope 唯一 active） | `finance:caliber` | `{note, version}` | 同事务将同 `scope` 旧 `active` 置 `archived`，新版本 `active`；历史版本保留 |
| POST | `/calibers/{id}/actions/archive` | 归档口径（不可归档当前唯一 `active` 版本；需先发布/激活替代版本） | `finance:caliber` | `{note, version}` | 非 active 版本 `archived`；active 版本返回 `422 FINANCE_CALIBER_INVALID_STATE` |

**`GET /profits` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "period": "2026-11",
    "currency": "USD",
    "caliber_version": {
      "id": "uuid-caliber-profit-v12",
      "caliber_version": "v1.2",
      "owner": "财务",
      "formula": "销售额 - 广告费 - 成本 - 物流 - 退款",
      "status": "active"
    },
    "items": [
      {
        "profit_snapshot_id": "uuid-profit-s01",
        "ownership_snapshot_id": "uuid-own-s01",
        "store_id": "uuid-s01",
        "store_code": "S01",
        "status": "confirmed",
        "is_current": true,
        "sales_amount": "120000.00",
        "ad_spend_amount": "41000.00",
        "product_cost_amount": "42000.00",
        "logistics_cost_amount": "7000.00",
        "platform_fee_amount": "3000.00",
        "other_cost_amount": "0.00",
        "refund_amount": "1200.00",
        "cost_amount": "45000.00",
        "net_profit": "25800.00",
        "net_margin": "0.215000"
      }
    ],
    "totals": { "sales_amount": "300000.00", "ad_spend_amount": "102000.00", "cost_amount": "125000.00", "refund_amount": "2500.00", "net_profit": "63500.00" },
    "reconcile_diff_count": 2
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`POST /profits/actions/calculate` 响应示例（202）**

```json
{
  "code": "OK",
  "message": "accepted",
  "data": {
    "task_id": "uuid-task-profit",
    "status": "queued",
    "poll_url": "/api/v1/finance/tasks/uuid-task-profit",
    "caliber_version_id": "uuid-caliber-profit-v12",
    "note": "按期间归属快照、成本条目与业务事件归集；事件消费需达到 watermark 后完成"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.5 提成

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/commissions` | 提成结算列表/汇总 | `finance:read` | `period,operator_id,store_id,status,page` | 分页结算单 + `summary{operator_count,net_profit_total,commission_total,reconcile_diff_count}` |
| POST | `/commissions/actions/calculate` | 计算/重算提成（按期间） | `finance:commission` | `{period, store_ids?:[...], caliber_version_id?, recalc?:false}` | `202 {task_id,status:"queued",poll_url}`；完成后生成/更新结算单，重算写 `commission_recalc_record` |
| GET | `/commissions/{id}` | 结算单详情/口径 | `finance:read` | — | 结算单 + 口径说明 + 重算记录 + 审批 |
| POST | `/commissions/{id}/actions/submit-approval` | 提交提成审批 | `finance:commission` | `{note?}` | `{status:"pending_approval", approval_id, approval_url}` |
| POST | `/commissions/actions/submit-approval` | 按期间批量提交审批 | `finance:commission` | `{period, statement_ids?:[...], items?:[{id, version}], note?}` | `{submitted:[...], approval_id?}` 或每单审批；批量需汇总审批，逐项校验 `version` |
| POST | `/commissions/{id}/actions/settle` | 审批通过后标记已结算（`approved → settled`；仅当前有效且未被替代版本可结算） | `finance:commission`（如涉及资金支付需 `finance:approve`） | `{version, note?}` | 事务内锁定并校验 `status='approved' AND is_current=true AND superseded_by_id IS NULL`，置 `settled` + 审计 + 发 `finance.commission.settled`；否则 `422 FINANCE_COMMISSION_INVALID_STATE` |
| GET | `/commissions/{id}/recalc-records` | 重算记录 | `finance:read` | — | 重算历史 |
| GET | `/calibers?scope=commission` | 查看提成口径 | `finance:read` | — | 提成口径版本与说明 |
| POST | `/commissions/{id}/actions/recalculate` | 单条重算（便捷；仅 `pending_confirm/pending_approval/rejected`） | `finance:commission` | `{reason, profit_snapshot_id?, version}`（`pending_approval` 时同步取消平台旧审批） | 更新结算单 + recalc_record；`approved/settled` 返回 `422 FINANCE_COMMISSION_INVALID_STATE` |
| POST | `/commissions/{id}/actions/supersede` | 新建替代版本（仅 `approved` 重算路径；`settled` 终态不可替代） | `finance:commission` | `{reason, profit_snapshot_id, version}` | 新建 `is_current=true` 版本（`supersedes_id` 指向旧版），旧版置 `status='superseded'`、`is_current=false`、`superseded_by_id` 指向新版（不可结算）；新版本 `pending_confirm`，清空审批并重新走审批/审计；`settled` 返回 `422 FINANCE_COMMISSION_INVALID_STATE` |

**`GET /commissions` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "period": "2026-11",
    "items": [
      {
        "id": "uuid-comm-1",
        "code": "CM-202611-001",
        "operator_id": "uuid-zhangsan",
        "operator_name": "张三",
        "store_id": "uuid-s01",
        "store_code": "S01",
        "net_profit": "25800.00",
        "commission_rate": "0.080000",
        "commission_amount": "2064.00",
        "currency": "USD",
        "caliber_version": "v1.2",
        "profit_snapshot_id": "uuid-profit-s01",
        "ownership_snapshot_id": "uuid-own-s01",
        "status": "pending_confirm",
        "approval": null
      }
    ],
    "summary": {
      "operator_count": 3,
      "net_profit_total": "63500.00",
      "commission_total": "5080.00",
      "currency": "USD",
      "reconcile_diff_count": 2
    },
    "caliber": { "caliber_version": "v1.2", "owner": "财务", "formula": "提成 = 净利润 × 8%", "settlement_cycle": "monthly" }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

- 说明：前端看到的「提交审批」若需一次审批整个期间合计，可用 `POST /commissions/actions/submit-approval` 创建 `finance.commission_batch` 行并生成汇总审批单（固定 `object_type='finance.commission_batch'`、`object_id=batch.id`），通过后遍历 `statement_ids` 逐单置 `approved`/`rejected`；单条审批则 `approval_id` 挂在单条结算单上。审批消费必须校验 `approval_id` 为当前有效审批单且状态为 `pending_approval`，否则忽略并告警。

### 3.6 对账

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/reconcile-batches` | 对账批次列表 | `finance:read` | `period,report_type,status,store_id,page,page_size` | 分页批次（编号/报表/差异数/状态/更新时间） |
| POST | `/reconcile-batches` | 开始对账（生成批次与差异） | `finance:reconcile` | `{store_id, period, report_type:"profit"|"commission"|"cost"|"all"}`（校验 `site_scope`） | `201` 批次 + `items[]`（差异进入人工处理） |
| GET | `/reconcile-batches/{id}` | 批次详情/差异明细 | `finance:read` | — | 批次 + items[]（detail/impact/status/resolution） |
| POST | `/reconcile-items/{id}/actions/resolve` | 标记差异已处理 | `finance:reconcile` | `{resolution_note, resolution_action, version}` | 差异 `resolved` + 记录 `resolution_action`/`resolved_by`/`resolved_at`；批次状态更新 |
| POST | `/reconcile-items/{id}/actions/ignore` | 忽略差异 | `finance:reconcile` | `{reason, version}` | 差异 `ignored` + 记录 `resolution_action='ignore'` |
| POST | `/reconcile-batches/{id}/actions/export` | 导出差异 | `export:data` + `finance:reconcile` | `{format}` | `202 {task_id,status:"queued",poll_url}` |
| GET | `/exchange-rates` | 汇率列表 | `finance:read` | `base,quote,date_from,date_to` | 汇率列表 |
| POST | `/exchange-rates` | 维护汇率 | `finance:caliber` | `{base_currency, quote_currency, rate, rate_date, period?, source?}` | `201` 汇率 |

**`POST /reconcile-batches` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "batch": {
      "id": "uuid-rec-01",
      "code": "REC-01",
      "period": "2026-11",
      "report_type": "profit",
      "status": "pending",
      "diff_count": 2,
      "summary": { "detail": "退款跨期 2 条", "impact": "净利润 -$120" },
      "created_at": "2026-11-18T11:10:00Z"
    },
    "items": [
      {
        "id": "uuid-rec-item-1",
        "diff_type": "refund_cross_period",
        "detail": "退款跨期 2 条",
        "diff_amount": "-120.00",
        "impact": "净利润 -$120",
        "status": "open"
      }
    ]
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

---

---

## 4. 错误码（域内）

| 错误码 | HTTP | 含义 |
|---|---|---|
| `FINANCE_ASSIGNMENT_NOT_FOUND` | 404 | 站点归属不存在 |
| `FINANCE_PERIOD_FROZEN` | 422 | 期间归属/利润已冻结，禁止修改或需走冲正/重算流程 |
| `FINANCE_SNAPSHOT_NOT_FOUND` | 404 | 归属快照不存在 |
| `FINANCE_RECHARGE_NOT_FOUND` | 404 | 充值提报不存在 |
| `FINANCE_RECHARGE_INVALID_STATE` | 422 | 充值状态不允许操作 |
| `FINANCE_RECHARGE_APPROVAL_REQUIRED` | 422 | 充值未审批不得分摊/标记已审批 |
| `FINANCE_ALLOCATION_AMOUNT_MISMATCH` | 422 | 分摊合计与提报金额不一致 |
| `FINANCE_COST_NOT_FOUND` | 404 | 成本条目不存在 |
| `FINANCE_COST_IMPORT_FAILED` | 422 | 成本导入全部/部分失败 |
| `FINANCE_COST_PERIOD_LOCKED` | 422 | 成本期间已锁定，需冲正重算 |
| `FINANCE_CALIBER_NOT_FOUND` | 404 | 口径版本不存在 |
| `FINANCE_CALIBER_DUPLICATE` | 409 | 口径版本重复 |
| `FINANCE_CALIBER_INVALID_STATE` | 422 | 口径状态不允许发布/归档 |
| `FINANCE_EXCHANGE_RATE_MISSING` | 422 | 汇率缺失，阻止结算 |
| `FINANCE_PROFIT_NOT_FOUND` | 404 | 利润快照不存在 |
| `FINANCE_PROFIT_CALC_FAILED` | 422 | 利润计算失败（数据/口径校验） |
| `FINANCE_PROFIT_INVALID_STATE` | 422 | 利润快照状态不允许确认/冻结/重算 |
| `FINANCE_COMMISSION_NOT_FOUND` | 404 | 提成结算单不存在 |
| `FINANCE_COMMISSION_INVALID_STATE` | 422 | 提成结算状态不允许操作 |
| `FINANCE_RECONCILE_NOT_FOUND` | 404 | 对账批次/差异不存在 |
| `FINANCE_RECONCILE_DIFF_UNRESOLVED` | 422 | 存在未处理对账差异，阻断提成提交审批（强制门禁） |
| `FINANCE_RECONCILE_ITEM_INVALID_STATE` | 422 | 差异状态不允许处理 |

---

---

## 5. 事件（Outbox，生产/消费）

| 事件 | 方向 | payload 关键字段 |
|---|---|---|
| `finance.ownership.frozen` | 生产 | `period, snapshots:[{store_id, store_code, operator_id, snapshot_id}]` |
| `finance.recharge.approved` | 生产/消费审批结果 | `recharge_id, approval_id, amount, store_id` |
| `finance.recharge.allocated` | 生产 | `recharge_id, allocations:[{store_id, period, amount}]` |
| `finance.cost.imported` | 生产 | `batch_id, period, rows_success, rows_failed` |
| `finance.cost.adjusted` | 生产 | `entry_id, reverses_entry_id?, period, store_id, amount` |
| `finance.profit.calculated` | 生产 | `period, store_ids[], caliber_version, snapshot_ids[]` |
| `finance.commission.calculated` | 生产 | `period, statement_ids[], caliber_version, total_commission` |
| `finance.commission.submitted_approval` | 生产 | `period, approval_id, statement_ids[], total_commission` |
| `finance.commission.approved` | 生产/消费审批结果 | `period, statement_ids[], approval_id` |
| `finance.commission.settled` | 生产 | `statement_id, period, store_id, operator_id, settled_at, settled_by` |
| `finance.reconciliation.diff_found` | 生产 | `batch_id, period, report_type, diff_count, impact_summary` |
| `finance.reconciliation.item_resolved` | 生产 | `batch_id, item_id, resolution` |
| `trade.order.received` / `trade.order.shipped` | 消费 | 归集销售额（按订单支付/发货口径取事件）与物流线索 |
| `trade.refund.executed` | 消费 | 归集退款（按口径归属期间并留痕） |
| `marketing.ad.metrics_synced` | 消费 | 归集广告花费 |
| `platform.approval.decided` | 消费 | 按 `object_type/approval_id` 驱动充值/提成（含 `finance.commission_batch`）审批状态（幂等；校验 `approval_id` 等于对象当前 `approval_id` 且状态 `pending_approval`，否则忽略并告警；利润快照无审批字段，不由此事件驱动） |
| `platform.approval.cancelled` / `platform.approval.expired` | 消费 | 事务内锁定对象并校验 `approval_id` 等于事件值且当前状态为 `pending_approval`，否则忽略并告警（不得把已 `cancelled/allocated/approved/settled` 对象回退）；校验通过后清空审批绑定，充值回 `draft`、提成回 `pending_confirm`、批次置 `cancelled`，写审计/时间线 |

- 幂等键示例：`profit.calculated:{profit_snapshot_id}`（多站点事件用 `task_id` 或各 `snapshot_id` 哈希，不复用业务维度键）、`commission.calculated:{statement_id}`（新版本新 ID）、`trade.refund.executed:{refund_id}`。
- 事件只携带金额/ID/期间摘要，不含用户敏感信息。

---

---

## 6. 页面动作 ↔ API 映射

| 前端动作 | 页面 | API |
|---|---|---|
| 分配运营 / 生成快照 / 查看历史 | 站点归属 | `POST /assignments`、`POST /ownership-snapshots`、`GET /assignments/{store_id}/history` |
| 新建提报 / 提交审批 / 分摊 / 查看审批单 | 充值管理 | `POST /recharges`、`/actions/submit-approval`、`/actions/allocate`、`GET /api/v1/platform/approvals/{id}` |
| 导入成本 / 调整 / 导出 | 成本 | `POST /costs/imports`、`POST /costs/adjustments`、`POST /costs/export` |
| 导出 / 下钻 / 处理对账差异 | 利润 | `POST /profits/{store_id}/actions/export`、`GET /profits/{store_id}`、跳转 `/finance-reconcile` |
| 计算提成 / 提交审批 / 查看口径 / 重算 | 提成 | `POST /commissions/actions/calculate`、`POST /commissions/actions/submit-approval`、`GET /calibers?scope=commission`、`POST /commissions/{id}/actions/recalculate`、`POST /commissions/{id}/actions/supersede` |
| 开始对账 / 标记已处理 / 导出差异 | 对账 | `POST /reconcile-batches`、`POST /reconcile-items/{id}/actions/resolve`、`POST /reconcile-batches/{id}/actions/export` |
| 作废归属快照 | 站点归属 | `POST /ownership-snapshots/{id}/actions/void` |

---

---

## 7. 待确认项

1. ~~利润口径 v1.2 中前端「成本」列展示聚合方式~~（已定稿：`cost_amount = product_cost_amount + platform_fee_amount + other_cost_amount`，物流单独列示）。
2. 提成审批粒度：按期间汇总审批还是按运营/站点逐单审批；本文两种接口均预留，推荐期间汇总审批 + 明细留痕。
3. ~~对账差异是否阻断提成提交审批~~（已定稿：强制阻断，未处理差异 > 0 时返回 `422 FINANCE_RECONCILE_DIFF_UNRESOLVED`）。
4. 订单销售额归集时点：下单（`order.received`）还是支付确认/发货；建议按支付确认 + 口径配置，事件口径待财务确认。
5. 退款跨期归属规则（退款发生期 vs 原订单期）需按口径版本配置；本文 `caliber_version.definition.refund_cross_period_rule` 预留。
6. 成本期间锁定/反结流程（`confirmed/frozen` 后调整需冲正并重算，是否允许反结）待实现细化。
7. 充值「统一充值」是否对接外部充值通道/仅财务人工确认留痕：当前设计为审批通过后人工确认分摊，外部充值执行留痕在 `note/evidence` 扩展。
