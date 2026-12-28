# 交易域（Trade）API 设计

> 位置：`spec/domains/trade/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F9–F11）、`../../domain-module-design.md`（4.3）、`../../agent-design.md`（5.4 候选子图、6 风险分级）、`../../ui-draft/page-designs.md`（3.4 交易域）、`../../api-conventions.md`、`./data-model-design.md`
> 前端页面：`frontend/src/pages/trade.tsx`
> 说明：本文定义 `/api/v1/trade` API 接口、JSON 数据格式、错误码、事件与页面动作映射；表结构见 `./data-model-design.md`；通用 API 约定见 `../../api-conventions.md`。

---

## 1. 域边界与页面映射

- schema：`trade`
- 子模块：订单（`orders`）、采购（`purchase`）、库存（`inventory`）、履约（`fulfillment`）、售后（`aftersales`）。
- 只读引用：平台域店铺连接（`store_id`）、商品域 SKU 快照（`sku_id`、`sku_code`）、客服域客户 ID（`customer_id`）。
- 跨域写：不直接写财务/客服/商品表；通过事件通知（订单已支付/已发货/退款等）；退款执行经平台审批后由本域执行并回写。
- 权限点建议：`trade:read`、`trade:orders`、`trade:fulfillment`、`trade:purchase`、`trade:inventory`、`trade:refund`、`trade:approve`、`trade:aftersale_suggest`、`trade:aftersale_review`。

| 页面路由 | 页面 | 对应 API 资源 |
|---|---|---|
| `/trade-orders` | 订单 | `/orders` |
| `/trade-purchase` | 采购 | `/purchase-orders`、`/purchase-suggestions`、`/suppliers` |
| `/trade-inventory` | 库存 | `/inventory`、`/inventory/adjustments` |
| `/trade-fulfillment` | 履约 | `/fulfillments` |
| `/trade-aftersales` | 售后 | `/aftersales`、`/refunds` |

---

---

## 2. 关键数据结构

### 2.1 订单状态与异常

- 订单主状态机：`pending_payment` → `pending_fulfillment` → `shipped` → `delivered` → `completed`；任一阶段可被标记 `abnormal`（异常挂起，原状态写入 `abnormal_prev_status` 并记录历史）；异常处理选择恢复时回到 `abnormal_prev_status`，选择取消则置 `cancelled`。
- 页面「状态」展示映射：`pending_payment`=待支付、`pending_fulfillment`=待发货、`shipped`=已发货、`delivered`=已签收、`completed`=已完成、`abnormal`=异常、`cancelled`=已取消。
- 库存扣减顺序：订单支付 → 预留（`reserve`，可用→预留）→ 发货 → 消耗预留（`ship_consume`，在库-1、预留-1）。不允许可用 <0；不足则异常并挂起，不产生负库存。

### 2.2 库存变化示例（`inventory_ledger`）

| 场景 | change_type | delta_available | delta_reserved | delta_on_hand |
|---|---|---|---|---|
| 订单预留（qty=3） | `reserve` | -3 | +3 | 0 |
| 取消释放 | `release` | +3 | -3 | 0 |
| 发货出库 | `ship_consume` | 0 | -3 | -3 |
| 采购入库（qty=200） | `purchase_receive` | +200 | 0 | +200 |
| 调整增加 / 减少 | `adjust_increase` / `adjust_decrease` | ±n | 0 | ±n |

---

---

## 3. API 接口（`/api/v1/trade`）

### 3.1 订单

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/orders` | 订单列表 | `trade:read` | `store_id,status,risk_level,fulfillment_status,date_from,date_to,q,sort,page,page_size` | 分页订单 + 行摘要（商品名/数量）+ 物流/履约摘要 |
| GET | `/orders/summary` | 列表顶部统计 | `trade:read` | 同筛选条件 | `{total:6, pending_fulfillment:2, abnormal:1, shipped:2}` |
| GET | `/orders/{id}` | 订单详情 | `trade:read` | — | 订单 + items[] + fulfillment + reservations + refunds + timeline[] |
| POST | `/orders/actions/sync` | 手动同步订单（异步，幂等） | `trade:orders` | `{store_id?, since?}` | `202 {task_id,status,poll_url}`；重复订单幂等 |
| GET | `/orders/sync-tasks/{task_id}` | 订单同步任务进度 | `trade:read` | — | `{task_id,status,progress,stats,error_code?,error_message?}`（对应 `trade.order_sync_task.id`） |
| POST | `/orders/{id}/actions/mark-abnormal` | 标记异常（人工确认） | `trade:orders` | `{reason, risk_level?:"high"|"medium", note?}` | 订单 `status=abnormal` + timeline |
| POST | `/orders/{id}/actions/resolve-abnormal` | 处理异常并恢复 | `trade:orders` | `{resolution:"resume_fulfillment"|"cancel"|"other", note}` | 订单恢复/取消 + timeline |
| POST | `/orders/{id}/actions/create-fulfillment` | 为已支付订单生成履约单 | `trade:orders` | — | 履约单（幂等，已存在则返回现有） |
| GET | `/orders/{id}/timeline` | 操作审计/时间线 | `trade:read` | `page` | 状态历史/操作记录列表 |
| GET | `/orders/{id}/refunds` | 订单退款记录 | `trade:read` | — | 退款单列表 + 累计已退/可退余额 |

**`POST /orders/actions/sync` 响应示例**

```json
{
  "code": "OK",
  "message": "accepted",
  "data": {
    "task_id": "uuid-task-sync",
    "status": "queued",
    "poll_url": "/api/v1/trade/orders/sync-tasks/uuid-task-sync",
    "note": "重复订单按 store_id + platform_order_id 幂等跳过"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`GET /orders/{id}` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-order-8821",
    "order_no": "SO-8821",
    "store_id": "uuid-s01",
    "store_code": "S01",
    "platform": "shopify",
    "customer_id": "uuid-customer-102",
    "customer_code": "C-102",
    "currency": "USD",
    "subtotal_amount": "59.98",
    "shipping_amount": "0.00",
    "discount_amount": "0.00",
    "tax_amount": "0.00",
    "total_amount": "59.98",
    "refunded_amount": "0.00",
    "payment_status": "paid",
    "status": "pending_fulfillment",
    "fulfillment_status": "unfulfilled",
    "risk_level": "low",
    "is_abnormal": false,
    "items": [
      {
        "id": "uuid-item-1",
        "line_no": 1,
        "sku_id": "uuid-sku-001",
        "sku_code": "SKU-001",
        "product_name": "Example A",
        "qty": 3,
        "unit_price": "19.99",
        "total_amount": "59.98",
        "reserved_qty": 3,
        "fulfilled_qty": 0
      }
    ],
    "fulfillment": {
      "id": "uuid-ful-1",
      "status": "pending",
      "pick_status": "pending",
      "pack_status": "pending",
      "ship_status": "pending",
      "carrier_name": null,
      "tracking_no": null
    },
    "timeline": [
      { "event_type": "order.synced", "summary": "订单同步 · 幂等写入", "created_at": "2026-11-18T10:20:00Z" },
      { "event_type": "payment.confirmed", "summary": "支付确认", "created_at": "2026-11-18T10:21:00Z" }
    ],
    "created_at": "2026-11-18T10:20:00Z",
    "updated_at": "2026-11-18T10:21:00Z",
    "version": 1
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.2 履约

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/fulfillments` | 履约列表 | `trade:read` | `status,carrier,date_from,date_to,store_id,page` | 分页履约单（订单号/拣货/打包/发货/运单/状态） |
| GET | `/fulfillments/{id}` | 履约详情 | `trade:read` | — | 履约单 + packages + 轨迹 + 状态步骤 + 关联订单 |
| POST | `/fulfillments/{id}/actions/pick` | 拣货 | `trade:fulfillment` | `{note?}` | 履约单 `pick_status=picked`、`status=processing` |
| POST | `/fulfillments/{id}/actions/pack` | 打包 | `trade:fulfillment` | `{package?:{weight_grams?, package_no?}}` | `pack_status=packed` |
| POST | `/fulfillments/{id}/actions/generate-waybill` | 生成运单号/面单 | `trade:fulfillment` | `{carrier_code, weight_grams?, package_no?}` | `package {id, tracking_no, tracking_url, label_file_id}` |
| POST | `/fulfillments/{id}/actions/ship` | 标记发货（扣预留、回写店铺、通知订单） | `trade:fulfillment` | `{carrier_code, tracking_no, package_no?}` | 履约单 `shipped` + 订单 `shipped` + 流水/事件；幂等不重复扣减 |
| POST | `/fulfillments/{id}/actions/writeback` | 回写物流/店铺状态 | `trade:fulfillment` | `{force?:false}` | `{writeback_status, error?}` |
| GET | `/fulfillments/{id}/label` | 获取面单 PDF | `trade:read` | — | `{file_id, url, expires_at}` 或 `404 TRADE_LABEL_NOT_FOUND` |
| GET | `/fulfillments/{id}/tracking` | 运单轨迹 | `trade:read` | — | packages + tracking events（最新在前） |

**`POST /fulfillments/{id}/actions/ship` 请求/响应示例**

```json
// Request
{ "carrier_code": "SF", "carrier_name": "顺丰", "tracking_no": "SF123456789", "package_no": 1 }
// Response data
{
  "fulfillment": {
    "id": "uuid-ful-1",
    "order_id": "uuid-order-8821",
    "status": "shipped",
    "pick_status": "picked",
    "pack_status": "packed",
    "ship_status": "shipped",
    "carrier_code": "SF",
    "carrier_name": "顺丰",
    "tracking_no": "SF123456789",
    "shipped_at": "2026-11-18T11:05:00Z",
    "writeback_status": "pending"
  },
  "order": { "id": "uuid-order-8821", "order_no": "SO-8821", "status": "shipped", "fulfillment_status": "shipped" },
  "inventory": { "sku_code": "SKU-001", "reserved_released": 3, "on_hand_delta": -3 }
}
```

### 3.3 采购与补货

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/suppliers` | 供应商列表 | `trade:read` | `status,page` | 分页供应商 |
| POST | `/suppliers` | 新增供应商 | `trade:purchase` | `name,contact...,lead_time_days` | `201` 供应商 |
| GET | `/purchase-suggestions` | 补货建议列表 | `trade:read` | `status,sku_id,page` | 建议 + 当前库存/安全库存 |
| POST | `/purchase-suggestions/{id}/actions/convert` | 建议转采购单草稿 | `trade:purchase` | `{supplier_id, qty?, unit_price?, expected_at?}` | `201 {purchase_order, suggestion}` |
| GET | `/purchase-orders` | 采购单列表 | `trade:read` | `status,supplier_id,date_from,date_to,q,page` | 分页采购单（含主 SKU/数量/金额/状态） |
| POST | `/purchase-orders` | 新建采购单草稿 | `trade:purchase` | `{supplier_id, items:[{sku_id,sku_code,qty,unit_price}], basis?, expected_at?, submit_approval?:false}` | `201` 采购单（`draft`，或 `pending_approval` + `approval_id`） |
| GET | `/purchase-orders/{id}` | 采购单详情 | `trade:read` | — | 采购单 + items + approval + receipts |
| PATCH | `/purchase-orders/{id}` | 编辑草稿 | `trade:purchase` | 可改字段 + `version` | 采购单 |
| POST | `/purchase-orders/{id}/actions/submit-approval` | 提交审批（R3） | `trade:purchase` | `{note?}` | `{status:"pending_approval", approval_id, approval_url}` |
| POST | `/purchase-orders/{id}/actions/cancel` | 取消（存在未终结审批时先调用平台取消审批） | `trade:purchase` | `{reason, version}` | 采购单 `cancelled`；同步调用 `POST /api/v1/platform/approvals/{id}/actions/cancel` 作废旧审批，后续陈旧 `decided` 忽略 |
| POST | `/purchase-orders/actions/batch-approve` | 批量审批（前端便捷入口，内部逐项调用平台审批中心单笔 approve） | `approval:decide` | `{items:[{approval_id, version, confirm_high_risk?:true}], note?}`（R3 每项必须 `confirm_high_risk:true`） | `results: [{id, ok, code, message, data?}]`（逐项留痕，不直接改 `purchase_order.status`） |
| POST | `/purchase-orders/{id}/actions/mark-ordered` | 人工确认已向供应商下单 | `trade:purchase` | `{ordered_at?, note}` | 采购单 `approved → ordered` |
| POST | `/purchase-orders/{id}/actions/receive` | 到货入库 | `trade:inventory` | `{items:[{purchase_order_item_id, received_qty, rejected_qty?, diff_reason?}], note?}` | 入库单 + 流水 + 采购单 `received`/`partially_received` |
| GET | `/purchase-orders/{id}/receipts` | 入库记录 | `trade:read` | — | 入库单列表 |

- 说明：`batch-approve` 必须以平台审批单 `approval_ids` 为目标、经平台 `ApprovalService` 决策（调用方需 `approval:decide`），不可绕过审批追溯；审批人无权限返回 `403`。只有 `approved` 状态才允许 `mark-ordered`；未审批下单返回 `422 TRADE_PURCHASE_APPROVAL_REQUIRED`。

**`POST /purchase-orders` 请求示例**

```json
{
  "supplier_id": "uuid-supplier-a",
  "items": [{ "sku_id": "uuid-sku-001", "sku_code": "SKU-001", "qty": 200, "unit_price": "16.0000" }],
  "basis": "低于安全库存",
  "expected_at": "2026-11-25",
  "submit_approval": true
}
```

**`POST /purchase-orders/{id}/actions/receive` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "receipt": {
      "id": "uuid-receipt-1",
      "code": "PR-1001",
      "purchase_order_id": "uuid-po-102",
      "status": "received",
      "received_at": "2026-11-24T09:00:00Z",
      "items": [{ "sku_id": "uuid-sku-001", "expected_qty": 200, "received_qty": 200, "rejected_qty": 0, "ledger_id": 9001 }]
    },
    "purchase_order": { "id": "uuid-po-102", "code": "PO-102", "status": "received", "received_at": "2026-11-24T09:00:00Z" },
    "inventory": { "sku_id": "uuid-sku-001", "available_qty": 520, "on_hand_qty": 560, "reserved_qty": 40 }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.4 库存

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/inventory` | 库存列表/汇总 | `trade:read` | `q,category,warning,sku_id,page,page_size` | 分页库存（可用/预留/安全库存/状态）+ `summary{sku_count,available_total,reserved_total,alert_count}` |
| GET | `/inventory/{sku_id}` | 库存详情 | `trade:read` | — | 余额 + 最近流水 + 解析状态/预警 |
| GET | `/inventory/{sku_id}/ledger` | 出入库流水 | `trade:read` | `change_type,date_from,date_to,page` | 分页流水（时间/类型/变化/前后值/来源） |
| GET | `/inventory/alerts` | 预警 SKU | `trade:read` | `level=shortage|attention` | 预警列表 + 建议补货量 |
| POST | `/inventory/adjustments` | 提交库存调整申请（R3） | `trade:inventory` | `{sku_id, warehouse_code:"domestic_single", requested_delta, reason}` | `201 {adjustment_id, status:"pending_approval", approval_id, approval_url}` |
| GET | `/inventory/adjustments` | 调整记录 | `trade:read` | `status,sku_id,page` | 调整申请列表 |
| GET | `/inventory/adjustments/{id}` | 调整详情 | `trade:read` | — | 调整 + 审批/流水 |

- 说明：原型页面「确认调整」直接生效，正式接口按 PRD「库存调整需审批与留痕」走审批；审批通过后由 worker 写 `inventory_ledger` 并更新余额；异步应用若结果为负，worker 持久化 `failure_code=TRADE_ADJUSTMENT_REJECTED`/`failure_message` 并将申请置 `rejected`，通过 `GET /inventory/adjustments/{id}` 查看失败原因并告警，不在异步路径承诺 HTTP 422；`trade.inventory.adjusted` 仅在申请置 `applied` 且写入 `applied_ledger_id` 后生产。

**`POST /inventory/adjustments` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "adjustment_id": "uuid-adj-1",
    "sku_id": "uuid-sku-001",
    "requested_delta": -20,
    "status": "pending_approval",
    "approval_id": "uuid-ap-inv-1",
    "approval_url": "/platform-approvals?focus=uuid-ap-inv-1",
    "note": "库存调整属 R3，需人工审批；通过后写流水并留痕"
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.5 售后与退款

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/aftersales` | 售后列表 | `trade:read` | `status,type,date_from,date_to,q,page` | 分页售后单（编号/订单/客户/类型/金额/原因/证据/状态） |
| POST | `/aftersales` | 创建售后单/退款建议（客服可调用） | `trade:aftersale_suggest`（人工创建可放宽为 `trade:orders`） | `{order_id, type, amount, currency, reason, evidence[], source:"customer"|"service_agent"|"manual"}` | `201` 售后单（`pending_review`） |
| GET | `/aftersales/{id}` | 售后详情 | `trade:read` | — | 售后 + 审计时间线 + 关联退款/审批 |
| POST | `/aftersales/{id}/actions/review` | 客服审核通过（仅客服审核，不创建平台审批） | `trade:aftersale_review` | `{decision:"approve"|"reject", note}` | `approve` → 售后 `pending_approval`（待提交退款；不产生 `approval_id`）；`reject` → `rejected` |
| POST | `/aftersales/{id}/actions/submit-refund` | 创建退款单并提交平台审批（唯一审批入口；事务内锁售后/订单行并校验 `SUM(活跃退款) <= aftersale.amount_requested`） | `trade:refund` | `{amount?, reason?, note?, version}` + `Idempotency-Key`（重复请求重放首次结果） | `{aftersale, refund, approval_id}`；同一售后仅允许一个活跃退款单/审批并回填 `aftersale.approval_id/latest_refund_id`；`platform.approval.decided` 的 `object_type='trade.refund'`、`object_id=refund.id` |
| POST | `/aftersales/{id}/actions/reject` | 拒绝售后 | `trade:aftersale_review` | `{reason}` | 售后 `rejected` |
| GET | `/refunds` | 退款单列表 | `trade:read` | `status,order_id,date_from,date_to,page` | 分页退款单 |
| GET | `/refunds/{id}` | 退款详情/尝试记录 | `trade:read` | — | 退款 + approval + attempts + timeline |
| POST | `/refunds/{id}/actions/execute` | 审批通过后执行退款（幂等） | `trade:refund` | `{version}` | `202 {refund_id,status:"processing",poll_url:"/api/v1/trade/refunds/{id}"}`；未审批返回 `422 TRADE_REFUND_APPROVAL_REQUIRED` |
| POST | `/refunds/{id}/actions/retry` | 平台退款失败重试 | `trade:refund` | `{version}` | `202` 新 attempt |
| POST | `/refunds/{id}/actions/cancel` | 取消未执行退款（存在未终结审批时先调用平台取消审批） | `trade:refund` | `{reason, version}` | 退款 `cancelled`；同步调用 `POST /api/v1/platform/approvals/{id}/actions/cancel` 作废旧审批，后续陈旧 `decided` 忽略 |

**`POST /aftersales` 请求示例（客服退款建议）**

```json
{
  "order_id": "uuid-order-8821",
  "type": "not_received",
  "amount": "59.98",
  "currency": "USD",
  "reason": "物流超过 10 天未更新",
  "evidence": [
    { "type": "image", "ref": "file_id:uuid-file-1", "note": "物流截图 1 张 · 客户确认" }
  ],
  "source": "service_agent"
}
```

**`POST /aftersales/{id}/actions/submit-refund` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "aftersale": { "id": "uuid-as-301", "code": "AS-301", "status": "pending_approval" },
    "refund": {
      "id": "uuid-refund-1",
      "code": "RF-1001",
      "order_id": "uuid-order-8821",
      "amount": "59.98",
      "currency": "USD",
      "status": "pending_approval",
      "approval_id": "uuid-ap-05"
    },
    "approval": { "id": "uuid-ap-05", "risk_level": "R3", "status": "pending" }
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
| `TRADE_ORDER_NOT_FOUND` | 404 | 订单不存在 |
| `TRADE_ORDER_DUPLICATE` | 409 | 重复订单（幂等已存在） |
| `TRADE_ORDER_INVALID_STATE` | 422 | 订单状态不允许该操作 |
| `TRADE_ORDER_ALREADY_ABNORMAL` | 422 | 订单已标记异常 |
| `TRADE_FULFILLMENT_NOT_FOUND` | 404 | 履约单不存在 |
| `TRADE_FULFILLMENT_INVALID_STATE` | 422 | 履约状态不允许该操作（未拣货即发货等） |
| `TRADE_LABEL_NOT_FOUND` | 404 | 面单未生成 |
| `TRADE_SHIPMENT_DUPLICATE` | 409 | 运单号重复 |
| `TRADE_INSUFFICIENT_STOCK` | 422 | 可用库存不足（不产生负库存） |
| `TRADE_INVENTORY_NEGATIVE` | 422 | 调整将导致负库存 |
| `TRADE_SKU_NOT_FOUND` | 404 | SKU/库存记录不存在 |
| `TRADE_ADJUSTMENT_NOT_FOUND` | 404 | 调整申请不存在 |
| `TRADE_ADJUSTMENT_REJECTED` | 422 | 库存调整申请被拒绝或应用失败 |
| `TRADE_PURCHASE_NOT_FOUND` | 404 | 采购单不存在 |
| `TRADE_PURCHASE_APPROVAL_REQUIRED` | 422 | 采购下单前必须审批通过 |
| `TRADE_PURCHASE_INVALID_STATE` | 422 | 采购单状态不允许操作 |
| `TRADE_APPROVAL_REQUIRED` | 422 | 未完成人工审批 |
| `TRADE_AFTERSALE_NOT_FOUND` | 404 | 售后单不存在 |
| `TRADE_AFTERSALE_INVALID_STATE` | 422 | 售后状态不允许操作 |
| `TRADE_REFUND_NOT_FOUND` | 404 | 退款单不存在 |
| `TRADE_REFUND_AMOUNT_EXCEEDED` | 422 | 退款金额超过可退余额 |
| `TRADE_REFUND_DUPLICATE` | 409 | 重复退款拦截 |
| `TRADE_REFUND_APPROVAL_REQUIRED` | 422 | 退款未审批不得执行 |
| `TRADE_REFUND_INVALID_STATE` | 422 | 退款状态不允许操作 |
| `TRADE_REFUND_PLATFORM_FAILED` | 503 | 平台退款依赖失败（可重试，`retryable=true`） |

---

---

## 5. 事件（Outbox，生产/消费）

| 事件 | 方向 | payload 关键字段 |
|---|---|---|
| `trade.order.received` | 生产 | `order_id, order_no, store_id, platform_order_id, total_amount, currency, customer_id?` |
| `trade.order.status_changed` | 生产 | `order_id, order_no, from, to, reason?` |
| `trade.order.marked_abnormal` | 生产 | `order_id, order_no, reason, risk_flags` |
| `trade.inventory.reserved` | 生产 | `order_id, sku_id, qty, status(ok/shortage)` |
| `trade.inventory.low` | 生产 | `sku_id, sku_code, available_qty, safety_stock_qty, level(shortage/attention), suggested_qty` |
| `trade.inventory.adjusted` | 生产 | `adjustment_id, sku_id, requested_delta, applied, ledger_id` |
| `trade.order.shipped` | 生产 | `order_id, order_no, fulfillment_id, store_id, tracking_no, carrier, shipped_at, items[]` |
| `trade.order.delivered` | 生产 | `order_id, delivered_at` |
| `trade.purchase.suggested` | 生产 | `suggestion_id, sku_id, suggested_qty, basis` |
| `trade.purchase.submitted_approval` | 生产 | `purchase_order_id, approval_id, total_amount` |
| `trade.purchase.approved` | 生产/消费审批结果 | `purchase_order_id, approval_id, approved_at, approved_by` |
| `trade.purchase.received` | 生产 | `purchase_order_id, receipt_id, items[{sku_id,qty}], received_at` |
| `trade.aftersale.created` | 生产 | `aftersale_id, order_id, type, amount, source` |
| `trade.aftersale.status_changed` | 生产 | `aftersale_id, store_id, from, to, reason?`（含 `rejected` 等人数/人工状态变更，供客服域回写退款建议） |
| `trade.refund.requested` | 生产 | `refund_id, aftersale_id, order_id, amount, currency, approval_id` |
| `trade.refund.approved` | 生产/消费审批结果 | `refund_id, aftersale_id, store_id, approval_id, approved_at` |
| `trade.refund.executed` | 生产 | `refund_id, order_id, amount, currency, platform_refund_id, executed_at` |
| `trade.refund.failed` | 生产 | `refund_id, error_code, retryable` |
| `platform.approval.decided` | 消费 | 按固定 `object_type`：`trade.purchase_order` / `trade.refund` / `trade.inventory_adjustment`、`object_id` 驱动对应对象审批状态（`approve`→可执行态、`reject`→`rejected`）；按 `approval_id` 幂等并校验当前审批匹配 |
| `platform.approval.cancelled` / `platform.approval.expired` | 消费 | 按 `approval_id` 幂等匹配当前审批：采购单回 `draft`（或 `cancelled`）、退款单置 `cancelled` 释放可退额度、库存调整申请置 `cancelled` 并写时间线 |

- 消费者：财务（订单/退款/采购/库存事件入账）、客服（订单/物流只读投影）、工作台、数据域、Agent。
- 幂等键：`order.received:shopify:{store_id}:{platform_order_id}`、`order.shipped:{fulfillment_id}`、`refund.executed:{refund_id}`、`purchase.received:{receipt_id}`。

---

---

## 6. 页面动作 ↔ API 映射

| 前端动作 | 页面 | API |
|---|---|---|
| 同步订单 / 导出 | 订单 | `POST /orders/actions/sync`、`POST /api/v1/platform/exports`（report_type=`orders`） |
| 标记异常 / 处理异常 | 订单 | `POST /orders/{id}/actions/mark-abnormal`、`POST /orders/{id}/actions/resolve-abnormal` |
| 履约 / 查看 | 订单、履约 | `POST /orders/{id}/actions/create-fulfillment`、`GET /fulfillments/{id}` |
| 拣货 / 打包 / 生成运单 / 标记发货 / 打印 / 回写 | 履约 | `POST /fulfillments/{id}/actions/{pick|pack|generate-waybill|ship|writeback}`、`GET /fulfillments/{id}/label` |
| 新建采购 / 提交审批 / 批量审批 / 取消 | 采购 | `POST /purchase-orders`、`/actions/submit-approval`、`POST /purchase-orders/actions/batch-approve`、`/actions/cancel` |
| 库存调整 / 查看流水 / 补货 / 导出 | 库存 | `POST /inventory/adjustments`、`GET /inventory/{sku_id}/ledger`、跳转 `/trade-purchase`、导出任务 |
| 审核 / 提交审批 / 退款 / 拒绝 | 售后 | `POST /aftersales/{id}/actions/review`、`/actions/submit-refund`、`/refunds/{id}/actions/execute`、`/actions/reject` |

---

---

## 7. 待确认项

1. 站点隔离：采购/库存是公司级还是按站点？本文库存单仓为公司级共享（`store_id` 不强制），采购公司级；订单/履约/售后按 `store_id` 隔离。若要求采购按站点权限过滤需补充权限映射。
2. 库存调整是否必须走审批：PRD F10 写明「库存调整 → 需审批与留痕」，Agent 设计将「改库存」列为 R3；本文按审批设计，前端原型的直接生效需改为提交审批。
3. 订单地址异常/缺货等异常标记后是否允许自动恢复：当前仅人工处理恢复；可配置策略后续扩展。
4. 采购「已审批 → 已下单」是否需外部供应商系统对接：当前为人工确认 `mark-ordered` 留痕，后续若接入供应商 API 再补集成。
5. 售后退货物流（退货退款）与仓库退货入库流程：当前只设计退款/回写，退货签收入库可复用 `return_restock` 流水后续补充。
6. 平台退款回调（Shopify/支付渠道）的签名与幂等入口由平台连接适配器承接，本域提供内部消费接口与事件处理。
