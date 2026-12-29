# frontend/src/pages

各业务域页面实现（产品、营销、交易、客服、财务、数据、平台、登录认证、工作台、Agent）。产品域已按步骤 05 接入真实 `/api/v1/product` API（位于 `product/` 子目录）；其余业务域页面仍为基于 mock 数据的交互页面。

## 文件

- `README.md`：本目录说明
- `workbench.tsx`：工作台首页（核心指标、趋势、待办等）
- `marketing.tsx`：营销域页面（广告、竞品参考库、邮件营销等）
- `trade.tsx`：交易域页面（订单、采购、库存、合约、售后）
- `service.tsx`：客服域页面（客服会话、工单、客户 360）
- `finance.tsx`：财务域页面（站点、充值、成本、结算、对账等）
- `intelligence.tsx`：数据域页面（经营分析、站点风险、智能问答、指标口径等）
- `platform.tsx`：平台域页面（连接管理、用户权限、审批、迁移、Skill 管理等）
- `auth.tsx`：登录与认证页面（登录、注册、找回密码、SSO、MFA、403/404 等）
- `agent.tsx`：Agent 对话入口页

## 子目录

- `product/`：商品域真实 API 接入页面（抓取/候选/尽调/商品库/详情页/素材生成/上架），详见 `product/README.md`。
