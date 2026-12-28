# 交易域（Trade）数据表设计

> 位置：`spec/domains/trade/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F9–F11）、`../../domain-module-design.md`（4.3）、`../../agent-design.md`（5.4 候选子图、6 风险分级）、`../../ui-draft/page-designs.md`（3.4 交易域）、`../../data-model-conventions.md`、`./api-design.md`
> 前端页面：`frontend/src/pages/trade.tsx`
> 说明：本文定义 trade 域 `trade` schema 的数据表、字段类型、索引约束与数据归属；API 接口、JSON 请求/响应格式、错误码与事件见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。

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

## 2. 数据表（schema `trade`）

### 2.1 `trade.sales_order`（销售订单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| order_no | varchar(64) UNIQUE | 订单号，如 `SO-8821`（保留来源平台单号 + 来源标记） |
| store_id | uuid NOT NULL | 店铺/站点 |
| platform | varchar(24) | `shopify` |
| platform_order_id | varchar(128) | Shopify 订单 ID；与 `store_id` 唯一 |
| customer_id | uuid NULL | 逻辑引用 `service.customer.id`（不复制客户主数据） |
| customer_email | varchar(256) NULL | 订单快照（脱敏展示/联系用） |
| contact_snapshot | jsonb | 收货人/邮箱/电话快照（加密/脱敏策略按平台规范） |
| shipping_address | jsonb | 收货地址快照 |
| billing_address | jsonb NULL | 账单地址快照 |
| currency | char(3) | 订单币种（展示/记账折算 USD 由财务） |
| subtotal_amount | numeric(18,2) | 商品小计 |
| shipping_amount | numeric(18,2) | 运费 |
| discount_amount | numeric(18,2) | 优惠 |
| tax_amount | numeric(18,2) | 税费 |
| total_amount | numeric(18,2) | 订单总额 |
| refunded_amount | numeric(18,2) | 已退款累计（由退款成功事件累加，只增/冲正） |
| payment_status | varchar(24) | `pending` / `paid` / `partially_refunded` / `refunded` / `failed` |
| status | varchar(24) | `pending_payment`（待支付）/ `pending_fulfillment`（待发货）/ `shipped`（已发货）/ `delivered`（已签收）/ `completed` / `cancelled` / `abnormal`（异常挂起） |
| fulfillment_status | varchar(24) | `unfulfilled` / `picking` / `packed` / `shipped` / `delivered` / `exception`（由履约同步，冗余便于列表） |
| risk_level | varchar(8) | `low` / `medium` / `high` |
| risk_flags | jsonb | 异常/风险标记 `[{code:"address_abnormal"|"duplicate"|"stock_shortage"|"payment_risk"|"other", note, created_at}]` |
| is_abnormal | boolean | 是否异常挂起（列表 `status` 展示为异常） |
| abnormal_prev_status | varchar(24) NULL | 进入异常前的原状态（异常处理后据此恢复） |
| abnormal_reason | text NULL | 异常原因/人工处理说明 |
| source | varchar(24) | `shopify_sync` / `manual` |
| place_order_at | timestamptz | 下单时间（平台） |
| paid_at | timestamptz NULL | 支付确认时间 |
| shipped_at | timestamptz NULL | 发货时间 |
| synced_at | timestamptz | 最近同步时间 |
| raw_payload_ref | text NULL | 原始订单 JSON 对象存储引用 |
| idempotency_key | varchar(128) UNIQUE | 订单接收幂等键（如 `shopify:{store_id}:{platform_order_id}`） |
| created_at / updated_at | timestamptz | |
| version | integer | 乐观锁 |

- 唯一索引：`(store_id, platform_order_id)`；索引：`(store_id, status, created_at desc)`、`(customer_id)`、`(fulfillment_status)`、`(risk_level)`。
- 幂等：重复消息/重复同步按 `(store_id, platform_order_id)` + `idempotency_key` 拦截，只生成一条订单与一次履约/预留（AC-F9-01）。
- 客户主数据：`customer_id` 由平台/客服域提供；若暂未匹配则 `NULL`，匹配后回填，不复制客户表。

### 2.2 `trade.order_item`（订单行）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| order_id | uuid FK → sales_order.id | 订单 |
| line_no | integer | 行号 |
| platform_line_item_id | varchar(128) NULL | 来源平台行 ID |
| sku_id | uuid NULL | 逻辑引用 `product.sku.id` |
| sku_code | varchar(64) | SKU 编码快照 |
| product_name | varchar(512) | 商品名称快照 |
| variant_title | varchar(256) NULL | 规格快照 |
| qty | integer | 数量（>0） |
| unit_price | numeric(18,4) | 单价快照 |
| total_amount | numeric(18,2) | 行小计 |
| discount_amount | numeric(18,2) | 行优惠 |
| reserved_qty | integer | 已预留数量 |
| fulfilled_qty | integer | 已发货数量 |
| cost_snapshot | numeric(18,4) NULL | 下单时成本快照（供财务只读） |
| unique | `(order_id, line_no)` | |

### 2.3 `trade.order_status_history`（订单状态/操作时间线）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| order_id | uuid FK → sales_order.id | 订单 |
| from_status | varchar(24) NULL | 原状态 |
| to_status | varchar(24) NULL | 新状态（操作类可空） |
| event_type | varchar(48) | 如 `order.synced`、`payment.confirmed`、`order.marked_abnormal`、`order.resolved_abnormal`、`fulfillment.created`、`shipment.shipped`、`shipment.writeback`、`refund.requested`、`refund.executed` |
| summary | varchar(512) | 展示摘要（前端时间线） |
| payload | jsonb | 附加上下文（脱敏） |
| actor_type | varchar(16) | `system` / `user` / `agent` |
| actor_id | uuid NULL | 操作人/运行 ID |
| created_at | timestamptz | |

- 索引：`(order_id, created_at)`。

### 2.4 `trade.inventory_reservation`（库存预留）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| order_id | uuid FK | 订单 |
| order_item_id | uuid FK | 订单行 |
| sku_id | uuid | 逻辑引用 |
| sku_code | varchar(64) | 快照 |
| warehouse_code | varchar(32) | 固定 `domestic_single`（国内单仓） |
| qty | integer | 预留数量 |
| status | varchar(16) | `reserved` / `released`（取消/缺货释放）/ `consumed`（发货出库） |
| released_reason | varchar(64) NULL | 释放原因（如 `stock_shortage` / `order_cancelled`） |
| ledger_reserve_id | bigint NULL | 对应库存流水（`inventory_ledger.id`） |
| ledger_consume_id | bigint NULL | 发货出库流水（`inventory_ledger.id`） |
| created_at / updated_at | timestamptz | |

- 唯一索引：`(order_item_id) WHERE status IN ('reserved','consumed')` 防重复预留；索引 `(sku_id, status)`。
- 预留失败（可用不足）：订单标记 `is_abnormal=true`、`risk_flags` 增加 `stock_shortage`，不产生负库存；不自动下采购单（AC-F9-02）。

### 2.5 `trade.inventory_balance`（库存余额）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| sku_id | uuid | 逻辑引用 `product.sku.id` |
| sku_code | varchar(64) | 快照 |
| product_name | varchar(512) | 展示快照（可定时刷新） |
| category | varchar(128) NULL | 类目快照（库存筛选） |
| warehouse_code | varchar(32) | 固定 `domestic_single` |
| on_hand_qty | integer | 在库（实存）数量 |
| available_qty | integer | 可用数量（可承诺） |
| reserved_qty | integer | 已预留数量 |
| safety_stock_qty | integer | 安全库存（预警阈值） |
| reorder_point_qty | integer | 补货点（可选） |
| status | varchar(16) | 派生/更新：`normal`（正常）/ `attention`（关注）/ `shortage`（缺货） |
| updated_at | timestamptz | |
| version | integer | 乐观锁（并发扣减用） |

- 唯一索引：`(sku_id, warehouse_code)`；约束：`available_qty >= 0`、`reserved_qty >= 0`、`on_hand_qty >= 0`、`available_qty + reserved_qty = on_hand_qty`（由流水/服务保证，可加 CHECK）。
- 状态派生（与前端一致）：`available_qty < safety_stock_qty` → `shortage`（缺货/预警）；`< safety_stock_qty * 1.2` → `attention`（关注）；否则 `normal`。
- 库存唯一写入口是库存流水服务（先写 `inventory_ledger`，再原子更新余额）。

### 2.6 `trade.inventory_ledger`（库存流水，只追加）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| sku_id | uuid | |
| warehouse_code | varchar(32) | |
| change_type | varchar(32) | `reserve` / `release` / `ship_consume` / `purchase_receive` / `adjust_increase` / `adjust_decrease` / `return_restock` / `reversal` |
| delta_available | integer | 可用变化 |
| delta_reserved | integer | 预留变化 |
| delta_on_hand | integer | 在库变化 |
| before_available / after_available | integer | 变更前后可用（审计） |
| before_reserved / after_reserved | integer | 变更前后预留 |
| ref_type | varchar(32) | `order` / `order_item` / `purchase_receipt` / `inventory_adjustment` / `refund` / `manual` |
| ref_id | uuid NULL | 来源对象 ID |
| idempotency_key | varchar(128) UNIQUE | 幂等键（如 `reserve:{order_item_id}`、`receive:{receipt_id}:{item_id}`） |
| note | text NULL | 原因/备注 |
| operator_id | uuid NULL | 操作人/系统 |
| created_at | timestamptz | |

- 索引：`(sku_id, created_at desc)`、`(ref_type, ref_id)`。只追加，不更新/删除；修正用反向流水。

### 2.7 `trade.inventory_adjustment`（库存调整申请/留痕）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| sku_id | uuid | |
| warehouse_code | varchar(32) | |
| requested_delta | integer | 调整数量（正/负，不允许 0） |
| reason | varchar(256) | 调整原因 |
| status | varchar(24) | `pending_approval` / `approved` / `rejected` / `applied` / `cancelled` |
| approval_id | uuid NULL | 逻辑引用平台审批（改库存属 R3，需人工审批；原型页面可简化） |
| requested_by / requested_at | uuid / timestamptz | |
| decided_by / decided_at | uuid / timestamptz NULL | |
| failure_code / failure_message | varchar(64) / text NULL | 应用失败原因（异步 worker 持久化；审批拒绝也可记录原因） |
| applied_ledger_id | bigint NULL | 应用后的流水 ID |
| created_at / updated_at | timestamptz | |
| version | integer | |

- 约束：批准后应用时若导致 `available_qty < 0`，置 `status='rejected'` 并记录失败原因（不保留 `approved`，避免重复消费）；`applied` 仅在流水成功且写入 `applied_ledger_id` 后置位；`applied_ledger_id` 唯一防重复应用；`trade.inventory.adjusted` 仅在 `applied` 时生产。

### 2.8 `trade.supplier`（供应商）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| name | varchar(128) | 供应商名称 |
| contact_name / contact_email / contact_phone | varchar(128) NULL | 联系方式（脱敏存储/展示） |
| lead_time_days | integer NULL | 交期（天） |
| status | varchar(16) | `active` / `inactive` |
| created_by / created_at / updated_at | | |
| version | integer | |

### 2.9 `trade.replenishment_suggestion`（补货建议）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| sku_id | uuid | |
| sku_code | varchar(64) | |
| available_qty_snapshot | integer | 生成时可用 |
| safety_stock_qty_snapshot | integer | 生成时安全库存 |
| suggested_qty | integer | 建议采购数量 |
| basis | varchar(32) | `below_safety_stock` / `reorder_point` / `sales_forecast` / `manual` / `regular_stock` |
| source | varchar(16) | `rule` / `agent` |
| agent_run_id | uuid NULL | Agent 建议来源 |
| status | varchar(16) | `open` / `converted`（已转采购单）/ `dismissed` |
| converted_purchase_order_id | uuid NULL | |
| created_at / updated_at | timestamptz | |

### 2.10 `trade.purchase_order`（采购单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `PO-102` |
| supplier_id | uuid FK → supplier.id | 供应商 |
| supplier_name_snapshot | varchar(128) | 供应商名快照 |
| status | varchar(24) | `draft`（草稿）/ `pending_approval`（待审批）/ `approved`（已审批待下单）/ `ordered`（已下单）/ `partially_received`（部分入库）/ `received`（已入库）/ `rejected` / `cancelled` |
| currency | char(3) | 默认 USD |
| total_amount | numeric(18,2) | 采购总额（由行汇总） |
| basis | varchar(512) | 补货依据/备注（如「低于安全库存」） |
| source_suggestion_id | uuid NULL | 来自补货建议 |
| expected_at | date NULL | 预计到货 |
| approval_id | uuid NULL | 逻辑引用平台审批（R3 资金动作，必须人工审批） |
| ordered_at | timestamptz NULL | 向供应商下单时间（人工/外部操作留痕） |
| received_at | timestamptz NULL | 最近入库时间 |
| idempotency_key | varchar(128) UNIQUE | 创建幂等键 |
| created_by / approved_by / updated_by | uuid | |
| created_at / updated_at | timestamptz | |
| version | integer | |

- 约束/状态门禁：`draft`/`pending_approval`/`approved` 不可入库；**未审批（`approved` 之前）不得向供应商下单**（AC-F10-01）；审批通过由审批事件驱动状态 `approved`；`ordered` 由人工确认下单；入库成功 → `received`。
- 索引：`(status, created_at desc)`、`(supplier_id)`、`(approval_id)`。

### 2.11 `trade.purchase_order_item`（采购单行）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| purchase_order_id | uuid FK → purchase_order.id | |
| line_no | integer | 行号（同一采购单内唯一） |
| sku_id | uuid | |
| sku_code | varchar(64) | 快照 |
| qty | integer | 采购数量（>0） |
| unit_price | numeric(18,4) | 单价 |
| amount | numeric(18,2) | 行金额 = qty × unit_price（由服务计算） |
| received_qty | integer | 累计已入库数量（默认 0） |
| unique | `(purchase_order_id, line_no)` | 行号唯一 |

### 2.12 `trade.purchase_receipt`（到货入库单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `PR-1001` |
| purchase_order_id | uuid FK | 采购单 |
| warehouse_code | varchar(32) | `domestic_single` |
| status | varchar(16) | `received` / `discrepancy`（有差异） |
| received_at | timestamptz | 到货时间 |
| received_by | uuid | 操作人 |
| note | text NULL | 备注 |
| created_at | timestamptz | |

### 2.13 `trade.purchase_receipt_item`（入库明细）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| receipt_id | uuid FK | 入库单 |
| purchase_order_item_id | uuid FK | 采购单行 |
| sku_id | uuid | |
| expected_qty | integer | 应收 |
| received_qty | integer | 实收（>0 才入库） |
| rejected_qty | integer NULL | 拒收/不良 |
| diff_reason | varchar(256) NULL | 差异原因（数量/质量） |
| ledger_id | bigint NULL | 对应库存流水 |

### 2.14 `trade.fulfillment_order`（履约单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| order_id | uuid UNIQUE FK → sales_order.id | 一个订单一个履约单（防重复履约） |
| order_no | varchar(64) | 订单号快照 |
| store_id | uuid NOT NULL | 店铺 |
| warehouse_code | varchar(32) | 固定 `domestic_single` |
| status | varchar(16) | `pending`（待处理）/ `processing`（处理中）/ `shipped`（已发货）/ `exception` |
| pick_status | varchar(16) | `pending`（待拣货）/ `picked`（已拣货） |
| pack_status | varchar(16) | `pending`（待打包）/ `packed`（已完成） |
| ship_status | varchar(16) | `pending`（未发货）/ `shipped`（已发货） |
| carrier_code / carrier_name | varchar(32) / varchar(64) NULL | 承运商 |
| tracking_no | varchar(128) NULL | 运单号 |
| tracking_url | text NULL | 物流查询 |
| shipped_at | timestamptz NULL | 发货时间 |
| shipped_by | uuid NULL | 操作人 |
| writeback_status | varchar(16) | `pending` / `succeeded` / `failed` |
| writeback_error | text NULL | 回写失败原因 |
| remark | text NULL | 备注/异常说明 |
| created_at / updated_at | timestamptz | |
| version | integer | |

- 索引：`(store_id, status, created_at desc)`、`(tracking_no)`。
- 拣货→打包→发货状态机；发货失败/回写失败可重试（幂等，不重复扣库存）；发货成功后订单 `status=shipped`、扣减预留（`inventory_reservation.status=consumed`）、写流水。

### 2.15 `trade.shipment_package`（包裹/运单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| fulfillment_id | uuid FK → fulfillment_order.id | 履约单 |
| package_no | varchar(32) | 包裹序号（1..n） |
| carrier_code / carrier_name | varchar(32) / varchar(64) | 承运商 |
| tracking_no | varchar(128) | 运单号（唯一） |
| tracking_url | text NULL | |
| weight_grams | integer NULL | 重量 |
| label_file_id | uuid NULL | 面单文件（平台 file） |
| status | varchar(16) | `created` / `shipped` / `in_transit` / `delivered` / `exception` |
| shipped_at / delivered_at | timestamptz NULL | |
| created_at / updated_at | timestamptz | |

- 唯一索引：`(fulfillment_id, package_no)`、`(tracking_no)`。

### 2.16 `trade.shipment_tracking_event`（物流轨迹）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | |
| package_id | uuid FK | 包裹 |
| event_time | timestamptz | 发生时间 |
| event_code | varchar(32) | 承运商事件码 |
| description | varchar(512) | 描述 |
| location | varchar(256) NULL | 地点 |
| raw | jsonb | 原始轨迹摘要 |
| created_at | timestamptz | |

- 索引：`(package_id, event_time desc)`。

### 2.17 `trade.aftersale`（售后单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `AS-301` |
| order_id | uuid FK → sales_order.id | 订单 |
| order_no | varchar(64) | 快照 |
| store_id | uuid NOT NULL | 店铺 |
| customer_id | uuid NULL | 逻辑引用客服域客户 |
| type | varchar(24) | `not_received`（未收到货）/ `quality_issue`（质量问题）/ `refund_only`（仅退款）/ `return_refund`（退货退款） |
| amount_requested | numeric(18,2) | 申请金额 |
| currency | char(3) NOT NULL | 币种（默认取订单币种） |
| reason | text | 原因 |
| evidence | jsonb | 证据 `[{type:"image"|"text"|"file", ref, note}]` |
| status | varchar(24) | `pending_review`（待审核）/ `pending_approval`（待审批）/ `processing`（处理中）/ `completed`（已完成）/ `rejected`（已拒绝）/ `cancelled` |
| review_by / review_at | uuid / timestamptz NULL | 客服审核 |
| review_note | text NULL | |
| approval_id | uuid NULL | 逻辑引用平台审批 |
| latest_refund_id | uuid NULL | 退款单 |
| source | varchar(24) | `customer` / `service_agent` / `manual` |
| created_by / created_at / updated_at | | |
| version | integer | |

- 校验：`amount_requested > 0`；在订单行锁（`SELECT ... FOR UPDATE`）下计算可退余额 `available = order.total_amount - SUM(refund.amount WHERE status NOT IN ('rejected','cancelled'))`（在途退款同样占用额度，`succeeded` 后才累加 `refunded_amount`）；创建售后单与 `submit-refund` 统一按此校验，超原单金额 `422 TRADE_REFUND_AMOUNT_EXCEEDED`；同一订单/金额重复退款 `409 TRADE_REFUND_DUPLICATE`（AC-F11-02）。
- 客服域只能创建售后建议/售后单并查看，不可直接改订单或执行退款（AC-F12-01）；审批在平台审批中心。`review` 仅完成客服审核（不创建平台审批），`submit-refund` 是唯一创建退款单与平台审批的入口，`aftersale.approval_id` 与 `refund.approval_id` 指向同一审批单。

### 2.18 `trade.refund`（退款单）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(32) UNIQUE | 如 `RF-1001` |
| provider_idempotency_key | varchar(128) UNIQUE | 平台退款幂等键（每个退款单稳定唯一；execute/retry 全程复用，重试前先按该键查询平台结果） |
| aftersale_id | uuid NULL FK → aftersale.id | 售后来源 |
| order_id | uuid FK → sales_order.id | 订单 |
| store_id | uuid NOT NULL | |
| amount | numeric(18,2) | 退款金额 |
| currency | char(3) | |
| reason | text | 退款原因 |
| status | varchar(24) | `pending_approval`（待审批）/ `approved`（审批通过待执行）/ `processing`（执行中）/ `succeeded`（已完成）/ `failed`（执行失败）/ `rejected` / `cancelled` |
| approval_id | uuid NULL | 逻辑引用平台审批（R3 资金动作） |
| idempotency_key | varchar(128) UNIQUE | 防重复退款（如 `refund:{order_id}:{amount}:{reason_hash}` + 调用方幂等键） |
| platform_refund_id | varchar(128) NULL | Shopify/支付渠道退款 ID |
| executed_at | timestamptz NULL | |
| failure_code / failure_message | varchar(64) / text NULL | |
| created_by / approved_by / created_at / updated_at | | |
| version | integer | |

- 约束：同一订单多个部分退款允许，但事务内对订单加行锁并以 `SUM(amount WHERE status NOT IN ('rejected','cancelled')) <= order.total_amount` 校验（`failed` 保留额度直至取消/重试完成）；状态流转到 `succeeded` 时更新订单 `refunded_amount/payment_status` 并发 `trade.refund.executed` 供财务记账。
- 外部幂等：部分唯一索引 `(store_id, platform_refund_id) WHERE platform_refund_id IS NOT NULL` 防重复退款；退款单 `provider_idempotency_key` 唯一并作为 provider 请求键（execute/retry 全程复用，重试前先按该键查询平台结果）；同一售后活跃退款单部分唯一 `(aftersale_id) WHERE aftersale_id IS NOT NULL AND status NOT IN ('rejected','cancelled')`。
- **未审批不得执行**（AC-F11-01）；AI 无自动退款入口。

### 2.19 `trade.refund_attempt`（退款执行尝试）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| refund_id | uuid FK → refund.id | |
| attempt_no | integer | |
| provider_idempotency_key | varchar(128) | 复用所属 `refund.provider_idempotency_key`（同一退款单重试共用外部幂等键） |
| status | varchar(16) | `running` / `succeeded` / `failed` |
| request_summary | jsonb | 脱敏请求摘要 |
| response_summary | jsonb | 平台返回摘要（退款 ID/状态） |
| error_code / error_message | varchar(64) / text NULL | |
| duration_ms | integer | |
| created_at | timestamptz | |

### 2.20 `trade.outbox_events`

Outbox 表结构按 `../../data-model-conventions.md` 通用约定建表；生产事件清单见 `./api-design.md`。

### 2.21 `trade.order_sync_task`（订单同步任务，按站点）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 任务 ID（对外 `task_id`） |
| store_id | uuid NOT NULL | 站点（一次同步涉及多个站点时按站点拆分任务，分站点统计/RLS） |
| scope | varchar(16) | 同步范围（如 `all`、`incremental`） |
| since | timestamptz NULL | 增量起点 |
| status | varchar(16) | `queued` / `running` / `succeeded` / `partially_succeeded` / `failed` / `cancelled` |
| progress | integer | 0–100 |
| stats | jsonb | `{fetched, created, updated, skipped, failed}` |
| error_code / error_message | varchar(64) / text NULL | 失败原因 |
| idempotency_key | varchar(128) UNIQUE | 提交幂等键 |
| created_by / created_at | uuid / timestamptz | 审计 |
| started_at / finished_at | timestamptz NULL | 时间 |

- 索引：`(store_id, created_at desc)`；`GET /orders/sync-tasks/{task_id}` 读取本表并按调用者 `site_scope` 校验；多站点同步拆为多条任务，响应返回 `task_ids[]`。

### 2.22 `trade.event_inbox`（消费幂等）

消费事件（`platform.approval.decided`、`platform.approval.cancelled`、`platform.approval.expired` 等）按 `event_id` 写入本表唯一去重；审批事件固定 `object_type`：`trade.purchase_order` / `trade.refund` / `trade.inventory_adjustment`，按 `approval_id` 校验当前审批匹配后推进状态。

| 字段 | 类型 | 说明 |
|---|---|---|
| event_id | varchar(64) PK | 事件 ID（`platform.approval.decided` 等） |
| event_type | varchar(128) | 事件类型 |
| idempotency_key | varchar(256) NULL | 业务幂等键 |
| payload | jsonb | 消费时事件载荷快照 |
| status | varchar(16) | `received` / `processed` / `failed` / `skipped` |
| error_message | text NULL | 处理失败原因 |
| received_at | timestamptz | 接收时间 |
| processed_at | timestamptz NULL | 处理完成时间 |

- 唯一索引：`event_id`；消费前先插 Inbox（冲突则跳过），同一 `event_id` 只处理一次。

---

---

## 3. 待确认项

1. 站点隔离：采购/库存是公司级还是按站点？本文库存单仓为公司级共享（`store_id` 不强制），采购公司级；订单/履约/售后按 `store_id` 隔离。若要求采购按站点权限过滤需补充权限映射。
2. 库存调整是否必须走审批：PRD F10 写明「库存调整 → 需审批与留痕」，Agent 设计将「改库存」列为 R3；本文按审批设计，前端原型的直接生效需改为提交审批。
3. 订单地址异常/缺货等异常标记后是否允许自动恢复：当前仅人工处理恢复；可配置策略后续扩展。
4. 采购「已审批 → 已下单」是否需外部供应商系统对接：当前为人工确认 `mark-ordered` 留痕，后续若接入供应商 API 再补集成。
5. 售后退货物流（退货退款）与仓库退货入库流程：当前只设计退款/回写，退货签收入库可复用 `return_restock` 流水后续补充。
6. 平台退款回调（Shopify/支付渠道）的签名与幂等入口由平台连接适配器承接，本域提供内部消费接口与事件处理。
