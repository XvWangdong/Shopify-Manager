# spec/domains/product

本文件夹用于保存 **商品域（Product）** 的设计与开发文档。

## 域信息

- 后端子模块 / schema：`product`
- UI 一级导航：商品
- 域内子模块：选品、尽调、公司商品库、内容与素材、上架
- 对应 PRD：F1 选品采集、F2 商品尽调、F3 公司商品库与自主研发直传、F4 详情页与素材生成、F5 多店铺上架
- 默认 Agent：Product Agent
- 主要职责：多渠道抓取与 AI 解析、候选去重、尽调测算/风险检查、商品主数据、站点化详情页与素材、Listing 上架
- 关键边界：素材人工挑选入库；AI 不自动上线；上架经平台域连接出口；原始页面/解析结果留存可重放

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `data-model-design.md`：商品域 `product` schema 数据表设计（抓取/候选/尽调/商品库/详情页/素材生成/上架）。
- `api-design.md`：商品域 `/api/v1/product` API 接口、JSON 数据格式、错误码与事件。
- `implementation-design.md`：商品域 Agent 与 API 技术实现方案（后端分层/事务/异步/适配器、Product Agent 路由/子图/工具/人工门禁、测试评估与实施里程碑）。
- `development-plan.md`：商品域开发任务拆分与开发计划（G0–G6 子任务组、M0–M6 里程碑、T0–T7 任务清单、验证命令与首版范围）。

## 子文件夹

当前暂无子文件夹。后续可按需创建 `design/`（详细设计）、`dev/`（开发/接口/测试）等。

## 关联文档

- `../../domain-module-design.md`（4.1 商品域）
- `../../agent-design.md`（Product Agent 与子图）
- `../../agent-api-design.md`（Agent 运行时 API/SSE/恢复）
- `../../technical-decision.md`（技术栈与 ADR）
- `../../prd.md`（F1–F5）
- `../../ui-draft/page-designs.md`（商品域页面）
