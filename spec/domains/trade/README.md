# spec/domains/trade

本目录存放 **交易域（Trade）** 的需求与开发文档。

## 基本信息

- 后端模块 / schema：`trade`
- UI 一级菜单：交易
- 功能模块：订单、采购、库存、合约、售后
- 对应 PRD：F9 订单与履约、F10 采购与库存、F11 售后与退款
- 默认 Agent：Trade Agent
- 主要职责：订单处理/履约、采购建议、流水与采购单、库存调拨/预警、物流轨迹、售后与退款
- 关键边界：取消/退款/补偿等高风险操作需人工确认；不直接写 WMS；退款建议需审核

## 文件

- `README.md`：本目录说明与文件/子目录用途
- `data-model-design.md`：交易域 `trade` schema 数据表设计（订单/合约/采购/库存/售后/退款）
- `api-design.md`：交易域 `/api/v1/trade` API 接口、JSON 数据格式、错误码、事件

## 子目录

当前无子目录，后续可按需补充 `design/`、`dev/` 等。

## 相关文档

- `../../domain-module-design.md`：4.3 交易域
- `../../agent-design.md`：Trade Agent 子图
- `../../prd.md`：F9–F11
- `../../ui-draft/page-designs.md`：交易域页面
