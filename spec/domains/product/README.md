# spec/domains/product

本目录存放 **产品域（Product）** 的需求与开发文档。

## 基本信息

- 后端模块 / schema：`product`
- UI 一级菜单：产品
- 功能模块：选品、尽调、公司产品库、内容与素材、上架
- 对应 PRD：F1 选品采集、F2 产品尽调、F3 公司产品库（含独立站）、F4 详情页与素材生成、F5 刊登与上架
- 默认 Agent：Product Agent
- 主要职责：多源抓取、AI 尽调与人工审核、候选品去重、产品库/站点化、详情页内容、素材生成、Listing 上架
- 关键边界：素材人工勾选；AI 只出草稿；上架经平台审批；原始页面/证据留档

## 文件

- `README.md`：本目录说明与文件/子目录用途
- `data-model-design.md`：产品域 `product` schema 数据表设计（抓取/候选/尽调/产品库/详情页/素材任务/上架）
- `api-design.md`：产品域 `/api/v1/product` API 接口、JSON 数据格式、错误码、事件
- `implementation-design.md`：产品域 Agent 与 API 落地实现方案（分层、异步、错误码、Product Agent 路由/子图/工具/人工门槛、实施顺序）
- `development-plan.md`：产品域开发分组与开发计划（G0–G6、里程碑 M0–M6、任务清单、验证、部署范围）

## 子目录

- `steps/`：按步骤组织的子计划 + 任务 + 当前状态/进度文件，总进度见 `steps/status.md`，步骤说明见 `steps/README.md`。当前 00–06 本地可验证能力已完成（05 前端已接入真实 API；T6.9 SSE Last-Event-ID 已补齐；T6.7 真实 PostgreSQL 与 T6.8 真实外部适配器待环境）

## 相关文档

- `../../domain-module-design.md`：4.1 产品域
- `../../agent-design.md`：Product Agent 的流程图
- `../../agent-api-design.md`：Agent 运行时 API/SSE/恢复
- `../../technical-decision.md`：技术栈与 ADR
- `../../prd.md`：F1–F5
- `../../ui-draft/page-designs.md`：产品域页面
