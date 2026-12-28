# spec/domains/trade

本文件夹用于保存 **交易域（Trade）** 的设计与开发文档。

## 域信息

- 后端子模块 / schema：`trade`
- UI 一级导航：交易
- 域内子模块：订单、采购、库存、履约、售后
- 对应 PRD：F9 订单与履约、F10 采购与单仓库存、F11 售后退款
- 默认 Agent：Trade Agent
- 主要职责：订单聚合/幂等、库存预留与流水、采购审批与入库、拣货发货/物流轨迹、售后退款审批
- 关键边界：单仓备货，不做多仓/海外仓/WMS；采购下单、退款/赔偿必须人工审批；不允许负库存；订单/退款幂等

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `data-model-design.md`：交易域 `trade` schema 数据表设计（订单/履约/采购/库存/售后/退款）。
- `api-design.md`：交易域 `/api/v1/trade` API 接口、JSON 数据格式、错误码与事件。

## 子文件夹

当前暂无子文件夹。后续可按需创建 `design/`、`dev/` 等。

## 关联文档

- `../../domain-module-design.md`（4.3 交易域）
- `../../agent-design.md`（Trade Agent 与候选子图）
- `../../prd.md`（F9–F11）
- `../../ui-draft/page-designs.md`（交易域页面）
