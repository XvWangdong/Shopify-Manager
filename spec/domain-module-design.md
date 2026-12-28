# Shopify 独立站 ERP · 业务域与子模块设计

> 位置：`spec/domain-module-design.md`
> 版本：v1.0（2026-12-28）
> 状态：已落稿（基于 PRD v1.3、技术方案 v1.5、UI 设计 v0.9 讨论整理）
> 关联：`spec/prd.md`、`spec/technical-decision.md`、`spec/ui-draft/page-designs.md`
> 说明：本文回答"业务域怎么分、每个域对应哪个子模块、子模块包含哪些页面与数据"，是后续 `plan/tasks` 与代码目录划分的依据。

---

## 1. 结论与边界

### 1.1 一句话结论

- 采用 **7 个业务域 → 7 个后端子模块**，每个域一个模块、一个 PostgreSQL schema；
- 另设**全域共享底座** `shared`（schema `shared`，与 7 域同级但不是第 8 个业务域、无 UI 导航）：为 7 域与 `agent` 运行时提供站点上下文、字典、编号、文件对象、幂等、Outbox/Inbox、事件契约与操作审计等公共内核；详见 `domains/shared/README.md`、`spec/domains/shared/data-model-design.md`、`spec/domains/shared/api-design.md`；
- 每个业务域在 UI 上对应一个一级导航，域内按 UI 的「子模块 / 页签 / 页面」组织；
- **工作台、Agent 副驾驶、登录认证**不作为第 8/9 个业务域，分别归入 **跨域聚合视图 / 跨域 Agent 能力 / 平台域 IAM**；
- UI 设计稿当前缺少登录/认证页面，本文在平台域补充 `platform.auth` 子模块与页面清单，作为 UI 文档同步补充项。

### 1.2 7 个业务域与子模块

| # | 业务域 | 后端子模块 | UI 一级导航 | 域内子模块（二级） | PRD |
|---:|---|---|---|---|---|
| 1 | 商品域 | `product` | 商品 | 选品 / 尽调 / 公司商品库 / 内容与素材 / 上架 | F1–F5 |
| 2 | 营销域 | `marketing` | 营销 | 营销增长：广告 / 复盘参考库 / 邮件营销 | F6–F8 |
| 3 | 交易域 | `trade` | 交易 | 订单 / 采购 / 库存 / 履约 / 售后 | F9–F11 |
| 4 | 客服域 | `service` | 客服 | 客服会话 / 工单 / 客户 360 | F12 |
| 5 | 财务域 | `finance` | 财务 | 站点归属 / 充值管理 / 成本 / 利润 / 提成 / 对账 | F13 |
| 6 | 数据域 | `intelligence` | 数据 | 经营看板 / 站内漏斗 / 语义问答 / 指标口径与语义层 | F14、F16 |
| 7 | 平台域 | `platform` | 平台 | 登录认证 / 连接 / 用户与权限 / 审批中心 / 调度 / 迁移 / Skill 管理 | F15 |

### 1.3 跨域对象

| 对象 | 归属 | 说明 |
|---|---|---|
| 工作台 | 跨域聚合视图（BFF / 前端壳层） | 不单独建业务域/不建 schema；聚合各域待办、KPI、站点表现、Agent 建议；默认主 Agent |
| Agent 副驾驶 | 跨域 Agent 能力 | 不归属业务域；由 `agent-runtime` + 平台域 Tool Gateway/审批/Skill Registry 承接；UI 保留入口与上下文 |
| 登录/认证页面 | 平台域 `platform.auth`（IAM/Keycloak） | 属平台域子模块，不是独立业务域；为本次识别出的 UI 缺口，详见 4.7.1 |

---

## 2. 划分原则

1. **按业务能力与数据所有权划分**：一个域拥有自己的聚合、写入入口与数据表；跨域只通过领域 API、领域事件或只读模型获取数据，禁止跨 schema 直接 JOIN/写入。
2. **一域一模块一 schema**：7 个业务域对应 `product` / `marketing` / `trade` / `service` / `finance` / `intelligence` / `platform` 七个后端子模块与 schema；写操作必须带 `store_id` 过滤并受 RLS 兜底。
3. **UI 与域对齐**：UI 一级导航 = 业务域；域内二级分组 = 子模块；页面 = 子模块下的具体功能页。UI 的「商品 → 子模块 → 页面」三级面包屑继续沿用。
4. **平台域只提供能力，不拥有业务状态**：连接、凭证、IAM、审批、调度、文件、迁移、Skill/MCP 工具治理在 Platform；业务数据仍归属业务域。
5. **Agent 不直连业务库**：Agent 只通过 Tool Gateway 调用域工具；只读分析走数据域语义层；R3 动作（开启广告、采购下单、退款/赔偿）永不自动，必须人工审批。
6. **数据域只读**：`intelligence` 拥有语义层定义、指标版本、看板配置、分析快照与查询审计；不拥有订单、广告、商品等源业务数据。
7. **工作台不是业务域**：只做跨域聚合与待办展示，不落业务表、不产生业务命令。
8. **登录认证属于平台域**：`platform.auth` 负责登录壳层与 IAM 集成，不暴露任何业务数据。

---

## 3. 页面 → 域 → 子模块总映射

> 页面 ID 与 `spec/ui-draft/page-designs.md` / `index.html` 保持一致；带 `*` 的认证页面为本次补充的 UI 缺口。

| 域 / 模块 | 子模块（二级） | 页面 ID | UI 页面 | PRD | 默认 Agent |
|---|---|---|---|---|---|
| 跨域 | 工作台 | `workbench` | 工作台 | F14 | 主 Agent |
| product | 选品 | `product-discovery` | 商品抓取动作 | F1 | Product Agent |
| product | 选品 | `product-candidates` | 商品候选库 | F1 | Product Agent |
| product | 选品 | `product-candidate-detail` | 查看候选库详情 | F1 | Product Agent |
| product | 尽调 | `product-due-diligence` | 尽调 | F2 | Product Agent |
| product | 尽调 | `product-dd-records` | 尽调历史记录 | F2 | Product Agent |
| product | 尽调 | `product-dd-detail` | 尽调详情 | F2 | Product Agent |
| product | 公司商品库 | `product-products` | 商品库 | F3 | Product Agent |
| product | 公司商品库 | `product-manual-upload` | 手动上传商品 | F3 | Product Agent |
| product | 公司商品库 | `product-detail` | 商品详情 | F3 | Product Agent |
| product | 内容与素材 | `product-content` | 详情页 | F4 | Product Agent |
| product | 内容与素材 | `product-media-gen` | 素材生成 | F4 | Product Agent |
| product | 上架 | `product-listing` | 上架 | F5 | Product Agent |
| marketing | 广告 | `marketing-ads` | 广告 | F6 | Marketing Agent |
| marketing | 复盘参考库 | `marketing-review` | 复盘参考库 | F7 | Marketing Agent |
| marketing | 邮件营销 | `marketing-email` | 邮件营销 | F8 | Marketing Agent |
| trade | 订单 | `trade-orders` | 订单 | F9 | Trade Agent |
| trade | 采购 | `trade-purchase` | 采购 | F10 | Trade Agent |
| trade | 库存 | `trade-inventory` | 库存 | F10 | Trade Agent |
| trade | 履约 | `trade-fulfillment` | 履约 | F9 | Trade Agent |
| trade | 售后 | `trade-aftersales` | 售后 | F11 | Trade Agent |
| service | 客服会话 | `service-inbox` | 客服会话 | F12 | Service Agent |
| service | 工单 | `service-tickets` | 工单 | F12 | Service Agent |
| service | 客户 360 | `service-customer360` | 客户 360 | F12 | Service Agent |
| finance | 站点归属 | `finance-assignment` | 站点归属 | F13 | Finance Agent |
| finance | 充值管理 | `finance-recharge` | 充值管理 | F13 | Finance Agent |
| finance | 成本 | `finance-cost` | 成本 | F13 | Finance Agent |
| finance | 利润 | `finance-profit` | 利润 | F13 | Finance Agent |
| finance | 提成 | `finance-commission` | 提成 | F13 | Finance Agent |
| finance | 对账 | `finance-reconcile` | 对账 | F13 | Finance Agent |
| intelligence | 经营分析 | `data-dashboard` | 经营看板 | F14 | Intelligence Agent |
| intelligence | 经营分析 | `data-funnel` | 站内漏斗 | F14 | Intelligence Agent |
| intelligence | 语义层 | `data-semantic` | 语义问答 | F16 | Intelligence Agent |
| intelligence | 语义层 | `data-semantic-layer` | 指标口径 / 语义层 | F16 | Intelligence Agent |
| platform | 登录认证 | `platform-auth-login` * | 登录 | F15 | 主 Agent（登录前不启用） |
| platform | 登录认证 | `platform-auth-forgot` * | 忘记密码 | F15 | 主 Agent（登录前不启用） |
| platform | 登录认证 | `platform-auth-reset` * | 重置密码 | F15 | 主 Agent（登录前不启用） |
| platform | 登录认证 | `platform-auth-callback` * | SSO/OIDC 回调 | F15 | 主 Agent（登录前不启用） |
| platform | 登录认证 | `platform-auth-mfa` * | 二次验证（可选） | F15 | 主 Agent（登录前不启用） |
| platform | 登录认证 | `platform-auth-first-login` * | 首次登录/强制改密 | F15 | 主 Agent（登录前不启用） |
| platform | 登录认证 | `platform-auth-403` * | 无权访问 | F15 | 主 Agent |
| platform | 登录认证 | `platform-auth-404` * | 页面不存在 | F15 | 主 Agent |
| platform | 连接 | `platform-connections` | 连接 | F15 | 主 Agent |
| platform | 用户与权限 | `platform-users` | 用户与权限 | F15 | 主 Agent |
| platform | 审批中心 | `platform-approvals` | 审批中心 | F15 | 主 Agent |
| platform | 调度 | `platform-scheduler` | 调度 | F15 | 主 Agent |
| platform | 迁移 | `platform-migration` | 迁移 | F15 | 主 Agent |
| platform | Skill 管理 | `platform-skills` | Skill 管理（架构扩展） | 架构扩展 | 主 Agent |
| Agent | 跨域能力 | `agent-copilot` | Agent 副驾驶 | 全 PRD | 自动：当前域 Agent / 可切主 Agent |

---

## 4. 各业务域详细设计

### 4.1 商品域 `product`

**对应 UI**：商品  
**对应 PRD**：F1 选品采集、F2 商品尽调、F3 公司商品库与自主研发直传、F4 详情页与素材生成、F5 多店铺上架  
**默认 Agent**：Product Agent

#### 子模块与页面

| 子模块 | 页面 | 说明 |
|---|---|---|
| 选品 `product.selection` | 商品抓取动作、商品候选库、查看候选库详情 | 多渠道抓取 → AI 解析 → 去重 → 预览确认 → 候选库；候选库只保存商品信息，不提前产出尽调结论 |
| 尽调 `product.due_diligence` | 尽调、尽调历史记录、尽调详情 | 成本/物流/售价/ROAS/费率/退款率测算；AI 建议 + 运营建议并存；运营结论「可上架」才可保存到公司商品库 |
| 公司商品库 `product.catalog` | 商品库、手动上传商品、商品详情 | 两路入库：尽调导入（带尽调记录引用）与自主研发直传（免尽调、保留上传人与时间）；SPU/SKU、成本基线、主数据 |
| 内容与素材 `product.content` | 详情页、素材生成 | 基于站点 SEO + 商品信息生成详情页草稿；ComfyUI 工作流生成素材候选，人工挑选入库；详情页/广告只读引用已入库素材 |
| 上架 `product.listing` | 上架 | 商品 × 店铺矩阵、Listing 发布/重试/下架；统一经平台域店铺连接出口 |

> UI v0.9 目前仅为「选品 / 尽调 / 公司商品库」建了模块切换条；建议后续把「内容与素材」「上架」也纳入商品域的二级子模块（页面可保持现状入口）。

#### 数据所有权与核心实体

- 拥有：抓取任务、原始响应/页面快照引用、候选商品、去重记录、尽调记录、SPU/SKU、站点 SEO、内容草稿/版本、素材候选/入库资产、Listing/发布记录。
- 只读引用：平台域的店铺连接与站点注册表、对象存储/文件；营销域引用商品与素材；交易域引用 SKU。

#### 核心命令 / 事件（建议）

- 命令：`CreateCrawlTask`、`ConfirmCandidates`、`MarkDuplicate`、`TransferToDueDiligence`、`SaveDueDiligence`、`SaveToProductLibrary`、`CreateManualProduct`、`GenerateContentDraft`、`PublishContent`、`GenerateAssets`、`SelectAssets`、`PublishListing`、`RetryPublish`、`UnpublishListing`。
- 事件：`candidate.imported`、`candidate.duplicate_skipped`、`due_diligence.completed`、`product.created`、`content.generated`、`product.assets.generated`、`listing.published`、`listing.failed`。

#### 边界与依赖

- 抓取/AI 解析代码在沙箱执行；外部密钥只存平台域 `SecretRef`；原始响应与页面快照留存可重放。
- 上架与发布统一走平台域连接适配器；失败重试幂等，不重复创建 Listing。
- 素材生成不自动上线，必须人工挑选入库；AI 只给参数/风格建议。
- 商品域不直接写营销广告/订单/库存/财务数据。

---

### 4.2 营销域 `marketing`

**对应 UI**：营销（模块切换条：`[MK] 营销增长`，含广告 / 复盘参考库 / 邮件营销）  
**对应 PRD**：F6 广告生成与暂停态发布、F7 广告数据采集与复盘参考库、F8 自营邮件营销  
**默认 Agent**：Marketing Agent

#### 子模块与页面

| 子模块 | 页面 | 说明 |
|---|---|---|
| 广告 `marketing.ads` | 广告 | 广告设置、AI 文案/素材草稿、合规检查、人工合规确认、提交审批、暂停态发布状态、平台后台链接；不提供自动开启 |
| 复盘参考库 `marketing.review` | 复盘参考库 | 一张广告历史表现多维表（地域/小时/广告系列/广告组/广告维度/素材/商品维度），筛选后复制配置到广告发布草稿；AI 历史表现建议只读 |
| 邮件营销 `marketing.email` | 邮件营销 | 活动/人群、发件身份、计划发送、送达率/退订/投诉；发送前检查（域名认证/退订抑制/频控/模板/审批）；审批后由平台域发信 |

#### 数据所有权与核心实体

- 拥有：广告草稿、合规检查、广告发布/暂停态记录、MCP 调用记录、广告历史表现事实/参考条目、AI 复盘洞察、邮件活动/模板/发送记录/退订与抑制名单。
- 只读引用：商品域的 SPU/SKU/详情页/入库素材；平台域的店铺连接、广告账户/MCP 工具、审批、发信通道与发件身份/域名认证配置。

#### 核心命令 / 事件（建议）

- 命令：`GenerateAdDraft`、`SubmitAdApproval`、`PublishPausedAd`、`SyncAdMetrics`、`CopyReviewConfigToDraft`、`CreateEmailCampaign`、`SubmitEmailApproval`、`SendEmailCampaign`。
- 事件：`ad.draft.created`、`ad.published_paused`、`ad.metrics.synced`、`insight.created`、`email.sent`、`email.complaint_recorded`。

#### 边界与依赖

- 广告发布经平台域 MCP/Tool Gateway，**只允许暂停态**；`ads_activate_entity` 等开启/预算调整工具不进入自动可执行集合；批量发布/预算调整需审批。
- 邮件发送由平台域发信通道执行；营销域不直连外部邮箱；按店铺维护发件身份与 SPF/DKIM/DMARC 校验。
- AI 复盘只产出建议，不自动暂停广告、改预算或改素材；结论标注数据时间范围与样本量。
- 广告数据采集规模化优先走平台 API 适配器；MCP 只用于 Agent 查询/操作。

---

### 4.3 交易域 `trade`

**对应 UI**：交易  
**对应 PRD**：F9 订单与履约、F10 采购与单仓库存、F11 售后退款  
**默认 Agent**：Trade Agent  
**优先级**：P1

#### 子模块与页面

| 子模块 | 页面 | 说明 |
|---|---|---|
| 订单 `trade.orders` | 订单 | 订单聚合/去重、状态机、异常标记、库存预留、查看详情 |
| 采购 `trade.purchase` | 采购 | 补货建议、采购申请、人工审批、供应商下单、到货入库 |
| 库存 `trade.inventory` | 库存 | SKU/仓库/可用/预留/安全库存/预警、调整、补货、出入库流水 |
| 履约 `trade.fulfillment` | 履约 | 拣货、打包、发货、运单/轨迹、回写店铺、异常队列 |
| 售后 `trade.aftersales` | 售后 | 退款申请/建议、人工审批、执行退款、记账、状态回写 |

#### 数据所有权与核心实体

- 拥有：销售订单/订单行、库存预留、采购单/审批记录/入库单、库存余额/流水、履约单/包裹/运单轨迹、售后单/退款单/审批记录。
- 只读引用：平台域店铺连接；商品域 SKU/成本基线（快照）；客服域客户 ID（不复制客户主数据）。
- 客户主数据唯一来源在客服域；交易域只存 `customer_id` 引用与订单收货快照。

#### 核心命令 / 事件（建议）

- 命令：`SyncOrders`、`ReserveInventory`、`CreateFulfillment`、`ShipFulfillment`、`CreatePurchaseRequest`、`ApprovePurchase`、`ReceivePurchase`、`CreateRefundRequest`、`ApproveRefund`、`ExecuteRefund`。
- 事件：`order.received`、`inventory.reserved`、`order.shipped`、`purchase.approved`、`purchase.received`、`refund.requested`、`refund.approved`、`inventory.low`。

#### 边界与依赖

- 采购/退款必须人工审批，永不自动下单/退款；重复订单/重复退款幂等拦截；默认不允许负库存。
- 单仓备货；不实现多仓/海外仓/头程/WMS。
- 订单接收通过平台域 Shopify 连接适配器 + webhook；发货/物流回写店铺。
- 与财务域通过订单/退款/库存事件联动，不直接互相写表。

---

### 4.4 客服域 `service`

**对应 UI**：客服  
**对应 PRD**：F12 统一客服工作台  
**默认 Agent**：Service Agent  
**优先级**：P1

#### 子模块与页面

| 子模块 | 页面 | 说明 |
|---|---|---|
| 客服会话 `service.inbox` | 客服会话 | 50 站点站内聊天统一接入、排队分配、实时收发、AI 回复草稿、转工单、退款建议、离线留言转邮件 |
| 工单 `service.tickets` | 工单 | 会话转工单、类型、SLA、负责人、处理记录、关闭 |
| 客户 360 `service.customer360` | 客户 360 | 客户档案、身份合并、订单/会话/工单/黑名单、时间线 |

#### 数据所有权与核心实体

- 拥有：客户主数据（`CustomerProfile`，唯一来源）、访客身份、会话/消息、工单/SLA、黑名单、会话摘要、客服草稿。
- 只读引用：交易域订单/物流上下文（只读 API/只读模型）；平台域用户/权限与 Chat Gateway 会话。
- 订单上下文不可在本域直接修改；退款只能生成建议并提交交易域/审批。

#### 核心命令 / 事件（建议）

- 命令：`AssignConversation`、`ReplyConversation`、`GenerateAgentDraft`、`CreateTicket`、`CloseConversation`、`MergeCustomerIdentity`、`BlacklistCustomer`、`CreateRefundSuggestion`。
- 事件：`conversation.started`、`conversation.assigned`、`ticket.created`、`customer.merged`、`refund.suggested`。

#### 边界与依赖

- 实时消息经 `chat-gateway`（WebSocket + Redis Pub/Sub）；断线重连不丢不重；高峰排队限流。
- 客服只读订单/物流；退款走建议 + 人工审批；AI 草稿必须人工确认后发送。
- 隐私最小化采集、授权导出、留存策略。

---

### 4.5 财务域 `finance`

**对应 UI**：财务  
**对应 PRD**：F13 财务核算与提成  
**默认 Agent**：Finance Agent  
**优先级**：P1

#### 子模块与页面

| 子模块 | 页面 | 说明 |
|---|---|---|
| 站点归属 `finance.assignment` | 站点归属 | 站点 × 运营分配、期间快照、变更历史 |
| 充值管理 `finance.recharge` | 充值管理 | 充值提报、审批、统一充值、分摊、审批记录 |
| 成本 `finance.cost` | 成本 | 商品/物流/平台/其他成本导入、调整、导出、来源明细 |
| 利润 `finance.profit` | 利润 | 销售额、广告费、成本、物流、退款、净利润；按期间/站点下钻；口径版本化 |
| 提成 `finance.commission` | 提成 | 运营/站点净利润、8% 提成、月度结算、提交审批、重算记录 |
| 对账 `finance.reconcile` | 对账 | 批次/报表/差异/处理记录/对账标记 |

#### 数据所有权与核心实体

- 拥有：站点归属快照、充值提报/分摊、成本条目、利润快照、财务口径版本、提成结算单、对账批次/差异。
- 只读引用/消费事件：交易域订单/退款/库存事件；营销域广告花费；商品域成本基线；平台域站点/汇率/文件。
- 记账基准 USD；账务只追加、冲正用反向；提成 = 净利润 × 8%。

#### 核心命令 / 事件（建议）

- 命令：`FreezeOwnershipSnapshot`、`CreateRechargeRequest`、`ApproveRecharge`、`ImportCosts`、`CalculateProfit`、`CalculateCommission`、`SubmitCommissionApproval`、`StartReconciliation`。
- 事件：`ownership.frozen`、`recharge.approved`、`profit.calculated`、`commission.calculated`、`commission.approved`、`reconciliation.diff_found`。

#### 边界与依赖

- 财务口径由 Finance 定义并版本化；数据域语义层只能消费/映射指标，不修改财务口径。
- 汇率缺失阻止结算；跨期退款按口径归属并留痕；归属变更以期间快照为准。
- 财务不直接写业务源表；通过消费事件/快照与只读查询归集。

---

### 4.6 数据域 `intelligence`

**对应 UI**：数据  
**对应 PRD**：F14 站内分析与经营看板（P0）、F16 数据语义层与 AI 经营建议（P1）  
**默认 Agent**：Intelligence Agent

#### 子模块与页面

| 子模块 | 页面 | 说明 |
|---|---|---|
| 经营分析 `intelligence.analytics` | 经营看板、站内漏斗 | GMV/订单/广告/ROAS/利润/站点排名；流量→加购→下单→支付→转化与 SEO 漏斗；只读分析 |
| 语义层 `intelligence.semantic` | 语义问答、指标口径 / 语义层 | 业务对象与指标定义、口径版本、owner、维度、血缘；自然语言问数、依据、下钻、保存报告 |

#### 数据所有权与核心实体

- 拥有：指标定义/指标版本、语义模型、数据权限映射、看板配置、分析快照、语义查询审计、保存的报告。
- 不拥有：订单、广告、商品、库存、财务等源业务数据；通过只读副本/物化视图/dbt 模型/领域事件构建分析数据。
- 工作台 KPI 可复用本域看板读模型，但工作台本身不落业务表。

#### 核心命令 / 事件（建议）

- 命令：`PublishMetricVersion`、`AskSemanticQuestion`、`SaveReport`、`RefreshMaterializedView`（后台任务）。
- 事件：`metric.version_published`、`semantic_query.executed`（审计）。

#### 边界与依赖

- AI 只能通过语义层读取业务数据，不能直连业务库；按站点/角色权限裁剪，越权隐藏/脱敏。
- 指标口径冲突以版本化定义为准并标注版本；数据不足/延迟标注样本量与时间。
- 只读，不回写业务数据；分析结论必须可解释、可下钻。

---

### 4.7 平台域 `platform`

**对应 UI**：平台（另含 UI 缺口补充：登录/认证页面）  
**对应 PRD**：F15 平台基础能力（P0）+ Agent 架构扩展（Skill 管理）  
**默认 Agent**：主 Agent

#### 子模块与页面

| 子模块 | 页面 | 说明 |
|---|---|---|
| 登录认证 `platform.auth` | 登录*、忘记密码*、重置密码*、SSO/OIDC 回调*、二次验证*、首次登录/强制改密*、403*、404* | UI 设计缺口补充；IAM/Keycloak 统一登录，不暴露业务数据 |
| 连接 `platform.connections` | 连接 | Shopify/广告/邮件/支付等平台连接、授权、同步、停用、错误日志 |
| 用户与权限 `platform.users` | 用户与权限 | 用户、角色、站点范围、邀请/编辑/停用、权限明细、审计 |
| 审批中心 `platform.approvals` | 审批中心 | 采购/退款/充值/广告发布/提成/Skill 等审批单；对象摘要、风险、影响、时间线、通过/拒绝/转交 |
| 调度 `platform.scheduler` | 调度 | 任务/队列/计划/上次运行/状态、运行/暂停/重试、日志与失败原因 |
| 迁移 `platform.migration` | 迁移 | 店小秘/旧 ERP 数据映射、预览、执行、对账、暂停/回滚 |
| Skill 管理 `platform.skills` | Skill 管理（架构扩展） | Skill 定义/版本/owner/风险/评测/状态、工具绑定、提交审批（治理型 Agent 只起草） |
| 平台内部能力（无独立 UI） | — | 凭证/SecretRef、对象存储、通知、审计、MCP Tool Registry/风险分级、Outbox/事件总线、分布式调度、文件导出 |

#### 4.7.1 登录与认证页面（UI 缺口补充）

> 说明：`spec/ui-draft/page-designs.md` 当前只覆盖业务页面，未包含登录/认证相关页面。登录属于平台域 `platform.auth`（IAM/Keycloak），不归属任何业务域；建议 UI 文档下一次修订时同步补充以下页面。

| 页面 | 路由建议 | 模板 | 核心内容与交互 | 验收/边界 |
|---|---|---|---|---|
| 登录 | `/login` | 简单表单 | 系统 Logo/名称；账号（邮箱/用户名）+ 密码；「记住我」；「忘记密码」；「SSO / 企业登录」按钮；错误提示（统一不泄露账号是否存在）；登录中 loading | 未登录访问任意业务页面重定向 `/login?redirect=原路径`；登录后跳回原路径（仅允许站内相对路径，防开放重定向）；禁用/锁定账号禁止登录并提示联系管理员；登录成功/失败/登出写审计 |
| 忘记密码 | `/forgot-password` | 简单表单 | 输入邮箱；发送重置链接（不提示邮箱是否存在）；返回登录 | 发送频率限流；重置链接短时有效、一次性；审计 |
| 重置密码 | `/reset-password` | 简单表单 | 新密码 + 确认新密码；密码强度校验；成功提示返回登录 | token 失效/过期给明确提示；成功后使旧会话失效 |
| SSO/OIDC 回调 | `/auth/callback` | 无 UI | 处理 OIDC Authorization Code + PKCE 回调、换取会话、跳回 redirect | state/nonce 校验；失败回登录并提示；禁止把 token 放 URL 长期暴露 |
| 二次验证（可选） | `/mfa` | 简单表单 | 输入 TOTP/验证码；重发/备用码（如启用） | 仅对开启 MFA 的账号；失败次数限制 |
| 首次登录/强制改密 | `/first-login` | 简单表单 | 初始密码/临时密码登录后强制修改密码；密码强度与确认 | 未改密前禁止进入业务页面；完成后跳转工作台 |
| 无权访问 | `/403` | 空状态 | 无权限说明、当前账号/站点、返回工作台/切换账号 | 前端路由守卫与后端权限双校验；越权 API 返回 403 并审计 |
| 页面不存在 | `/404` | 空状态 | 说明、返回工作台 | 不影响登录态 |

**登录后会话与站点上下文：**

- 登录成功 → 建立会话（Keycloak OIDC + 后端会话/Redis）→ 加载用户、角色、可访问站点范围 → 进入工作台（或 redirect 原页面）。
- 顶栏显示当前用户、可切换站点（受角色/站点范围限制）、退出登录；Agent/业务 API 均携带会话与站点上下文。
- 退出登录清除会话并回 `/login`；会话过期时业务页提示并跳转 `/login?reason=session_expired`。
- 所有登录、登出、失败、改密、SSO 回调写登录审计（谁、何时、来源 IP/UA、结果）；不记录明文密码/token。
- 登录页面不加载业务数据与 Agent 能力；登录前不得调用任何业务 MCP/领域 API。

**登录页线框（补充）：**

```text
┌ 登录 ─────────────────────────────────────────────┐
│                [ Logo / Shopify 管理后台 ]         │
│                                                    │
│  账号  [ 邮箱 / 用户名                        ]    │
│  密码  [ ••••••••••••                         ]    │
│  ☐ 记住我                          [ 忘记密码 ]    │
│                                                    │
│  [ 登 录 ]                                         │
│  ─────────────── 或 ───────────────                │
│  [ 使用 SSO / 企业账号登录 ]                       │
│                                                    │
│  错误提示：账号或密码错误，或账号已被禁用（统一文案）│
└────────────────────────────────────────────────────┘
```

#### 数据所有权与核心实体

- 拥有：用户/角色/站点授权、连接与凭证引用（SecretRef）、审批单、调度任务/运行记录、迁移任务、Skill 定义/版本/评测、MCP 工具注册与风险等级、审计日志、Outbox/事件元数据、通知与文件元数据。
- 不拥有：商品、广告、订单、库存、退款、利润、会话等业务数据。

#### 核心命令 / 事件（建议）

- 命令：`Login` / `Logout`（由 IAM 集成）、`CreateApproval`、`ApproveRequest`、`RejectRequest`、`TransferApproval`、`UpsertConnection`、`GrantSiteScope`、`ScheduleJob`、`StartMigration`、`PublishSkillVersion`。
- 事件：`approval.requested`、`approval.decided`、`connection.status_changed`、`job.failed`、`skill.submitted`、`user.login_audited`。

#### 边界与依赖

- 平台域向下提供能力，不直接修改业务表；审批通过后由业务域执行对应命令。
- 所有外部系统连接/密钥/凭证集中在平台域；业务侧只持 `SecretRef`。
- Agent 运行时使用独立 `agent` schema（checkpoint/trace/tool call），与 7 个业务 schema 隔离；Agent 工具注册与风险分级在平台域治理。

---

## 5. 跨域对象设计

### 5.1 工作台（跨域聚合视图）

- UI 页面：`workbench`；路由建议 `/workbench`。
- 归属：前端壳层 + BFF 聚合接口；**不建业务域、不建独立 schema**。
- 数据来源：各域待办（候选/尽调/待上架/广告异常/审批/工单等）、数据域经营看板、平台域通知。
- 行为：只读；主操作如「抓取商品」「生成广告」仅跳转到对应域页面并带上下文，不在工作台直接写业务数据。
- 默认 Agent：主 Agent（跨域）。

### 5.2 Agent 副驾驶（跨域能力）

- UI 页面：`agent-copilot`；全局抽屉；可在任意业务页面呼出并携带商品/订单/站点上下文芯片。
- 归属：`agent-runtime`（LangGraph 图执行、Postgres checkpointer、中断/恢复）+ 各域薄域 Agent（Router/Validator/AgentCard）+ 平台域 Tool Gateway/Approval/Skill Registry；**不是业务域**。
- 路由：UI 页面默认域 Agent 映射：商品→Product、营销→Marketing、交易→Trade、客服→Service、财务→Finance、数据→Intelligence；工作台/平台/Agent 页默认主 Agent；`route.mode=direct` 校验后直跳子图，`auto` 走 Supervisor LLM 路由。
- 权限：所有工具经 Tool Gateway（schema/权限/风险/幂等/限流/审计）；R3 工具永不注册为可自动执行；每次运行记录模型/Prompt/工具链/成本/trace。
- 数据：只经域工具或数据域语义层访问业务数据；不直连业务库。

---

## 6. 模块与代码组织建议

### 6.1 后端

```text
backend/
  app/
    modules/
      product/          # 商品域（schema: product）
      marketing/        # 营销域（schema: marketing）
      trade/            # 交易域（schema: trade）
      service/          # 客服域（schema: service）
      finance/          # 财务域（schema: finance）
      intelligence/     # 数据域（schema: intelligence）
      platform/         # 平台域（schema: platform）
    agent/              # 跨域 Agent 运行时/编排（非业务域，独立 agent schema）
    shared/             # 共用内核（不承载业务状态）
```

每个域模块内部建议：

```text
modules/<domain>/
  api/             # FastAPI routers / 权限校验
  schemas/         # Pydantic 请求/响应
  models/          # SQLAlchemy 模型（本域 schema）
  services/        # commands / queries / 领域服务
  repositories/    # 数据访问
  events/          # 领域事件与 Outbox 发布/消费
  agent/           # 域 Agent 薄代码：Router/Validator/AgentCard/可选 orchestrator
  tools/           # 向 Tool Gateway 注册的本域工具（含风险等级）
```

- 域间禁止 import 对方内部实现；仅允许跨域契约/API/事件；`import-linter` + DB 权限兜底。
- 外部系统只经平台域适配器出入；业务域不直接持有明文密钥。
- 新模块/文件夹按 `AGENTS.md` 要求创建 `README.md`，说明整体作用、文件与子文件夹作用。

### 6.2 前端

```text
frontend/src/
  app/               # 应用壳、路由守卫、布局、权限
  auth/              # 登录/SSO/忘记密码/403/404（platform.auth 页面）
  workbench/         # 工作台聚合视图
  modules/
    product/
    marketing/
    trade/
    service/
    finance/
    intelligence/
    platform/
  components/        # 共享组件（表格/抽屉/审批条/AI 建议卡/任务卡）
  agent/             # Agent 副驾驶抽屉与上下文
```

- 路由：`/login`、`/workbench`、`/product/*`、`/marketing/*`、`/trade/*`、`/service/*`、`/finance/*`、`/data/*`、`/platform/*`、`/agent/*`（或抽屉）。
- API 前缀建议：`/api/v1/product`、`/marketing`、`/trade`、`/service`、`/finance`、`/intelligence`、`/platform`、`/agent`。
- 页面三级导航：`域 / 子模块 / 页面`；商品域与营销域沿用现有模块切换条，后续补充 `内容与素材`、`上架` 二级子模块切换。

---

## 7. Schema、权限与跨域约定

### 7.1 Schema 与数据隔离

| 业务域 | 子模块 | 建议 schema | 说明 |
|---|---|---|---|
| 商品 | `product` | `product` | 候选/尽调/SPU/SKU/内容/素材/Listing |
| 营销 | `marketing` | `marketing` | 广告/复盘/邮件 |
| 交易 | `trade` | `trade` | 订单/采购/库存/履约/售后 |
| 客服 | `service` | `service` | 客户主数据/会话/工单/客户 360 |
| 财务 | `finance` | `finance` | 站点归属/充值/成本/利润/提成/对账 |
| 数据 | `intelligence` | `intelligence` | 指标口径/语义层/看板/查询审计 |
| 平台 | `platform` | `platform` | 认证/连接/权限/审批/调度/迁移/Skill |
| 全域共享底座（非业务域） | —（公共内核） | `shared`（独立） | 站点上下文/字典/编号/文件对象/幂等/Outbox-Inbox/事件契约/操作审计；不拥有业务状态、无 UI 页面 |
| Agent 运行时 | —（架构层） | `agent`（独立） | checkpointer/运行记录/工具调用/trace，不计入 7 业务域 |

- 业务表带 `store_id`（如适用）+ RLS；一域一 schema；跨 schema 只经接口/事件，不共享表。
- 关键闭环/审批/审计日志追加写；财务账务只追加、冲正反向。

### 7.2 权限角色（初版）

| 角色/范围 | 可访问域 | 说明 |
|---|---|---|
| 运营 | 商品、营销、数据；工作台 | 站点范围隔离；可发起抓取/尽调/广告草稿/上架/详情页/素材 |
| 产品开发 | 商品、数据 | 选品/尽调/自主研发直传；站点范围按授权 |
| 采购 | 交易（采购/库存）、平台（审批查看） | 采购/补货/入库；需审批 |
| 仓储/履约 | 交易（订单/履约/库存） | 拣货/发货/物流回写 |
| 客服 | 客服、交易（订单只读） | 会话/工单/客户 360；退款只提建议 |
| 财务 | 财务、数据（只读） | 站点归属/成本/利润/提成/对账 |
| 管理层 | 数据、工作台、跨域只读 | 经营看板/排名/利润 |
| 平台管理员 | 平台（全部）、所有域配置 | 连接/用户权限/审批/调度/迁移/Skill；不默认拥有业务写权限 |

> 权限校验：后端强制按角色 + 站点范围裁剪；前端路由/按钮隐藏只是体验优化；越权返回 403 并审计。

### 7.3 跨域依赖方向（允许）

```text
platform  ← 所有域（连接/凭证/审批/调度/通知/文件/工具治理）
product   ← marketing（商品/素材只读）、trade（SKU 引用）、finance（成本基线）
service   ← trade（订单/物流只读）；trade ← customer_id（不复制主数据）
finance   ← 事件/快照（订单/广告/成本/退款）；不反向写业务域
intelligence ← 只读副本/物化视图/语义层；不回写业务域
workbench ← 各域待办只读聚合；不写业务域
agent     ← 经 Tool Gateway 调域工具；不直连业务库
```

---

## 8. 后续待办（文档同步）

1. **UI 文档补充**：将 4.7.1 的登录/认证页面、`platform.auth` 子模块补充到 `spec/ui-draft/page-designs.md`（下次修订 v1.0），并同步 `index.html` 原型壳入口。
2. **商品域 UI 模块切换条**：确认是否将「内容与素材」「上架」纳入商品域二级子模块的模块切换条。
3. **页面路由表**：基于本文第 3 节生成前端路由表与菜单配置（可用于 `plan`/`tasks`）。
4. **领域事件清单**：结合业务实现细化事件 schema、幂等键与 Outbox 重放策略。
5. **权限矩阵细化**：按站点/角色/操作（读/写/审批/导出）形成正式 RBAC 表并与 Keycloak 角色映射。
