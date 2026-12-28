# Shopify 独立站 ERP · 整体 Agent 设计

> 位置：`spec/agent-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿（与 `spec/technical-decision.md` v1.5、`spec/domain-module-design.md` v1.0 对齐）
> 关联：`spec/prd.md`（F1–F16、6.15 AI/Agent 能力与治理）、`spec/technical-decision.md`（ADR-005/011/012/013/014）、`spec/ui-draft/page-designs.md`（3.9 Agent、6 Agent 嵌入规范）
> 说明：本文定义"AI 如何贯穿选品→尽调→内容→素材→广告→复盘→经营分析"的整体设计；具体模型供应商、Prompt 正文与 Skill 内容在实现阶段确定。

---

## 1. 目标与边界

### 1.1 目标

1. **提效**：把运营/产品/客服/财务的重复工作变成"AI 建议 + 草稿 + 人工确认"，减少选品整理、尽调测算、详情页/素材制作、广告草稿、复盘分析的人工作业。
2. **分析**：基于历史投放、商品与经营数据做素材/商品维度分析、异常诊断与经营建议；结论带依据、样本量、时间范围与置信度。
3. **内容生成**：站点化详情页草稿、多平台广告文案/素材草稿、客服回复草稿、邮件内容草稿；AI 不自动上线。
4. **贯穿编排**：Agent 是跨「商品 → 营销 → 交易 → 客服 → 财务 → 数据」的编排能力，不是单点聊天工具。
5. **可控可审计**：所有 AI 输出标注"AI 生成/建议"；每次运行可追溯模型、Prompt 版本、工具链、成本、影响对象、trace。

### 1.2 非目标 / 硬边界（不可越线）

- ❌ 不自动开启广告、不自动采购下单、不自动退款/赔偿；R3 动作永不注册为可自动执行工具。
- ❌ AI 不自动发布详情页、不自动上线素材、不自动改价/改库存/改预算；这些必须人工确认/审批。
- ❌ AI 不直连业务数据库；只能通过 Tool Gateway 调域工具，或通过数据域语义层读取分析数据。
- ❌ AI 不生成/执行绕过沙箱的抓取代码；生成的抓取/解析代码必须在 sandbox 执行。
- ❌ 不做面向外部用户的通用聊天机器人；不脱离 ERP 页面上下文做无权限操作。
- ❌ 不做多仓/海外仓/头程/WMS 相关 Agent 能力。

### 1.3 设计原则

1. **人机门禁**：AI 只做建议与草稿；审批/开启/资金动作由人完成。
2. **确定性优先**：确定性流程用显式状态机/子图，不用 LLM 猜测；LLM 只做理解、生成、分析、路由。
3. **最小权限 + 站点隔离**：Agent 运行带用户身份/角色/站点范围；越权工具不可见/不可调。
4. **风险分级**：工具 R0 只读 / R1 草稿 / R2 受控外部写 / R3 资金与不可逆（永不自动）。
5. **上下文连续**：会话状态在主图 Checkpointer；切换 Agent 不丢上下文；页面上下文芯片明确当前商品/订单/站点。
6. **可观测与可评估**：没 trace 的 Agent 不上线；没评估集的 Prompt/Skill 不发布。
7. **薄域 Agent**：域 Agent 是逻辑边界 + 薄代码（Router/Validator/AgentCard），默认同进程，不做每域独立微服务。

---

## 2. 总体架构

### 2.1 分层架构

```mermaid
flowchart TB
  UI[前端 / Agent 副驾驶抽屉 / 页面上下文芯片] --> API[API / 统一入口 Manager]
  API --> MAIN[主图 Supervisor / Manager Graph<br/>LangGraph + Postgres Checkpointer]
  MAIN --> PA[Product Agent]
  MAIN --> MA[Marketing Agent]
  MAIN --> TA[Trade Agent]
  MAIN --> SA[Service Agent]
  MAIN --> FA[Finance Agent]
  MAIN --> IA[Intelligence Agent]
  MAIN --> SMA[Skill Management Agent<br/>治理型 · R1 起草]
  PA --> TG[Tool Gateway]
  MA --> TG
  TA --> TG
  SA --> TG
  FA --> TG
  IA --> TG
  TG --> DOM[业务域工具/API]
  TG --> MCP[外部 MCP 服务<br/>广告/选品/SaaS]
  TG --> APV[Approval Service / 审批中心]
  TG --> SEC[Platform 连接/凭证 SecretRef]
  IA --> SEM[数据语义层 / 只读分析]
  SMA --> REG[Skill Registry / Prompt Registry]
  REG --> MAIN
  MAIN --> LLM[LiteLLM 内部网关]
  MAIN --> OBS[Langfuse + OTel + Prometheus/Grafana/Loki]
  MAIN --> EXEC[Celery Worker / 专用队列]
  EXEC --> SAN[Sandbox Host<br/>AI 代码]
  EXEC --> GPU[GPU Worker<br/>ComfyUI]
  EXEC --> MQ[RabbitMQ + Outbox]
```

### 2.2 组成与部署单元（一级 / 二级分层）

| 一级分层 | 二级分层 | 组成与职责 | 对应技术方案 |
|---|---|---|---|
| **接入与交互层** | 交互端 | 前端壳层、Agent 副驾驶抽屉、上下文芯片、消息/任务卡/审批卡/AI 建议卡 | UI 3.9 / 6 |
|  | 统一入口 | API + Manager：鉴权、会话校验、请求分类、统一入口 | ADR-012 |
| **编排与执行层** | 编排核心 | Main Graph（Supervisor/Manager）、6 域 Agent、Skill Management Agent、域内子图、Postgres Checkpointer | LangGraph / ADR-012/014 |
|  | 受控执行 | Tool Gateway：工具 schema、权限、风险分级、幂等、限流、审计、熔断 | 技术方案 #17 |
|  | 异步与实时执行 | Celery worker + 专用队列、agent-runtime、scheduler、chat-gateway、sandbox-host、gpu-worker | 技术方案 2.2 / ADR-013 |
| **能力工具层** | 业务与平台能力 | 7 个业务域工具/API、Platform（连接/凭证/审批/文件/迁移/MCP 适配）、外部 MCP 服务 | `domain-module-design.md` / 技术方案 #17 |
|  | 模型能力 | LiteLLM 内部模型网关：模型路由、配额、成本、降级、fallback | ADR-006 |
| **数据服务层** | 数据与知识服务 | 数据语义层、dbt 指标模型、pgvector 知识检索、只读分析/物化视图、对象存储 | 技术方案 #15/#18 |
| **治理与观测层** | 治理 | Approval Service、Skill Registry、Prompt Registry、审计与安全（站点隔离/R3 拦截/内容合规） | ADR-011 |
|  | 观测 | Langfuse + OTel + Prometheus/Grafana/Loki + Sentry；评估回归与护栏告警 | 技术方案 #14 |

**部署单元收敛**：`api`（接入/管理）、`agent-runtime + worker`（编排/执行）、`worker + scheduler`（异步/定时）、`chat-gateway`（实时聊天）、`sandbox-host + gpu-worker`（隔离执行/素材）、以及托管中间件与存储（PostgreSQL/Redis/RabbitMQ/S3）。

---

## 3. Agent 组织与职责

### 3.1 Agent 清单

| Agent | 定位 | 代码位置 | 对应页面（默认路由） | 核心子图 | 阶段 |
|---|---|---|---|---|---|
| **主 Agent / Supervisor** | 统一入口与跨域编排；会话状态所在主图；auto 路由到域 Agent；处理跨域任务 | `backend/app/agent/`（Manager/Main Graph） | 工作台、平台、Agent 副驾驶；任意页面切「主 Agent（跨域）」 | MainGraph、CrossDomainGraph（后续） | Phase 0 |
| **Product Agent** | 商品域逻辑边界（选品/尽调/详情页/素材/上架） | `modules/product/agent/` | 商品域全部页面 | ProductDiscovery / DueDiligence / ContentDraft / AssetGeneration / ListingPublish | Phase 1 MVP |
| **Marketing Agent** | 营销域逻辑边界（广告草稿/暂停态发布/复盘/邮件） | `modules/marketing/agent/` | 营销域全部页面 | AdDraft / AdPausePublish / AdReview / EmailCampaign | Phase 1 MVP |
| **Trade Agent** | 交易域逻辑边界（订单异常/库存补货建议/退款建议，待规划） | `modules/trade/agent/` | 交易域页面 | OrderAnomaly / PurchaseSuggestion / RefundSuggestion（候选） | Phase 2/4（OQ-09） |
| **Service Agent** | 客服域逻辑边界（回复草稿/会话摘要/意图识别） | `modules/service/agent/` | 客服域页面 | ReplyDraft / ConversationSummary / IntentTriage | Phase 2 |
| **Finance Agent** | 财务域只读分析（利润异常归因/口径解释，候选） | `modules/finance/agent/` | 财务域页面 | ProfitAnomaly / CaliberExplain（候选，只读） | Phase 2/4（OQ-09） |
| **Intelligence Agent** | 数据域只读分析；经语义层问数/归因/建议；不管理 Skill | `modules/intelligence/agent/` | 数据域页面、工作台分析卡 | SemanticQuery / InsightAnalyze | Phase 1/3 |
| **Skill Management Agent** | 治理型：起草/提交 Skill 定义、版本、评测、工具绑定；**只 R1，不发布** | `backend/app/agent/skills/` 或 platform 治理边界 | 平台 → Skill 管理 | SkillDraft / SkillEvalPrepare | Phase 0/3 |

> **Platform 不是 Agent**：只提供连接、凭证、审批、调度、文件、迁移、Tool Gateway、Skill/Prompt Registry、审计等能力。  
> **工作台不是 Agent**：是跨域聚合视图，默认路由主 Agent。  
> **A2A**：仅在未来域 Agent 独立部署或外部 Agent 边界使用，当前不引入。

### 3.2 域 Agent 薄代码约定（ADR-014）

每个域 Agent 目录只放：

```text
modules/<domain>/agent/
  agent_card.py      # 名称、说明、可访问工具/子图、默认页面/上下文
  router.py          # 请求 → 域内子图/技能；服务端 page/agent 校验
  validators.py      # 输入、权限、站点范围、风险前置校验
  orchestrator.py    # 仅在域内多能力需要时启用；默认不做任务中转
  prompts/           # 仅域内引用 Prompt Registry 的 key/版本
```

- 默认同进程调用，不每域起独立服务；不为每一层生成 Celery task。
- 业务逻辑写在各域服务/子图，不堆进主 Agent；任务边界遵循 `technical-decision.md` ADR-013/014。

---

## 4. 路由与调用机制

### 4.1 统一入口与路由模式

- 所有请求经 **Manager 统一入口**；会话状态保存在主图 Checkpointer；切换 Agent 不丢上下文。
- `route.mode=direct`：服务端校验 `page → agent / 权限 / 实体` 后跳过 LLM 路由，直接派发域子图；适合页面内明确动作（如"给这个候选商品做尽调""生成广告草稿"）。
- `route.mode=auto`：走 Supervisor LLM 路由到域 Agent 子图；用于自然语言跨域/意图不明确请求。
- direct 校验失败/无法匹配 → 回退 `auto`（记录原因与 trace）；不允许客户端伪造 direct。
- `conversation` 级串行：同一会话同时只跑一个图；并发请求排队/拒绝并给明确提示。
- 所有路由结果需经过 Tool Gateway/Approval 才能执行动作。

### 4.2 页面 → 默认 Agent 映射（与 UI 文档一致）

| 页面/域 | 默认 Agent | 备注 |
|---|---|---|
| 商品域 | Product Agent | 候选/尽调/详情页/素材/上架 |
| 营销域 | Marketing Agent | 广告/复盘参考库/邮件营销 |
| 交易域 | Trade Agent | 订单/采购/库存/履约/售后 |
| 客服域 | Service Agent | 会话/工单/客户 360 |
| 财务域 | Finance Agent | 站点归属/充值/成本/利润/提成/对账 |
| 数据域 | Intelligence Agent | 经营看板/漏斗/语义问答/口径 |
| 工作台/平台/Agent 页 | 主 Agent | 工作台/平台可跨域；Agent 页可手动切主 Agent |
| 登录/认证页 | 无 | 登录前不启用 Agent，不加载业务上下文 |

### 4.3 上下文与切换

- 前端传递上下文芯片：`商品/候选/SPU`、`订单`、`站点`、`广告系列/账户`、`当前页面/子模块`；可清除；后端二次校验实体权限与站点范围。
- Agent 抽屉显示"已路由到 Product Agent（direct）"；切换主 Agent 后保持选择直到切回"自动"；切换不丢消息与任务卡。
- 主图 state 只存引用/摘要；大对象（原始 HTML、截图、生成图片/视频、长文本）外置对象存储 + `object_ref`；防止 state 膨胀（风险 T-11）。
- Checkpointer 设置 TTL/裁剪策略；只保留必要会话摘要与引用。

---

## 5. 业务子图设计

> 以下为 Phase 1 必做核心子图 + Phase 2/3 扩展；每个子图有独立 Prompt/版本、工具白名单、评估集与预算。

### 5.1 商品域（Product Agent）

| 子图 | 触发 | 核心步骤 | 工具/能力 | 人工门禁 | 输出/事件 |
|---|---|---|---|---|---|
| **ProductDiscoveryGraph**（F1） | 运营发起抓取 / 页面动作 | 选择渠道（Meta/卖家精灵/单链接/竞品列表页）→ 抓取/解析（AI 结构化+置信度）→ 去重 → 预览 → 确认入库 | 卖家精灵/Meta Ad Library/Firecrawl/Apify/自建 Playwright 解析；沙箱执行 AI 生成代码 | 低置信度 `needs_review`；预览勾选后人工确认入库 | 候选商品、任务摘要；`candidate.imported` 等 |
| **DueDiligenceGraph**（F2） | 候选转尽调/页面动作 | 读取成本/物流/售价/ROAS → 计算毛利/净利/保本 ROAS/潜力分 → 定价建议、侵权风险初筛（非法律意见）→ 汇总 AI 与运营建议 | 内部计算工具、商品/候选数据、可选外部选品数据；RAG 历史尽调 | AI 与运营两类建议并存；运营结论「可上架」才可保存到商品库 | 尽调记录（含依据/置信度/模型版本）；`due_diligence.completed` |
| **ContentDraftGraph**（F4.1） | 运营发起详情页生成 | 读取站点 SEO + 商品信息 → 生成站点化详情页草稿 → SEO/合规检查 → 人工确认发布 | 商品/站点 SEO/素材库只读；合规词检查；LLM 生成 | 默认草稿；人工确认后发布；SEO 未配置阻止 | 内容草稿/版本；`content.generated` |
| **AssetGenerationGraph**（F4.2） | 页面发起素材生成 | 校验商品/参考图/参数 → 规范化 prompt/参数快照 → 创建 `product.media` 子任务（每个候选独立）→ ComfyUI 生成 → 合规检查 → 候选预览 → 人工选用入库 | ComfyUI GPU Worker（工作流注册表）；`GenerateAssets` 命令；参数 A/B 建议 | 人工点击「选用入库」才进素材库；AI 不自动上线；失败可重试/取消 | 生成任务/候选/资产；`product.assets.generated` |
| **ListingPublishGraph**（F5） | 运营选择商品×店铺上架 | 校验店铺授权/商品完整性/详情页与素材版本 → 建立映射 → 调用平台域连接适配器发布 → 失败重试/下架 | 平台域 Shopify 连接适配器/Listing API；审批（批量/高风险） | 上架/批量发布需按规则审批；失败可重试；不重复创建 | Listing/发布记录；`listing.published`/`listing.failed` |

> Product 批量抓取/ComfyUI 使用执行模型 **B**（Manager 输出 `DomainTask`，父任务 fan-out 到 `product.crawl` / `product.parse` / `product.media` 专用队列）；其他用于 A+ 整图异步。

### 5.2 营销域（Marketing Agent）

| 子图 | 触发 | 核心步骤 | 工具/能力 | 人工门禁 | 输出/事件 |
|---|---|---|---|---|---|
| **AdDraftGraph**（F6） | 广告页发起/复制复盘配置 | 读取商品/详情页/素材/复盘参考 → 生成多平台文案与素材组合 → 合规检查 → 生成广告草稿/预览 | 商品/素材只读、复盘参考库、合规检查；LLM 草稿 | AI 只给草稿；人工勾选合规确认；可重新生成 | AdDraft/合规结果；`ad.draft.created` |
| **AdPausePublishGraph**（F6） | 提交审批通过后 | 校验账户/预算/素材/平台权限 → 经 Tool Gateway 调平台 MCP/API 创建 **paused** 广告 → 回读校验暂停态 → 记录 MCP 调用/发布结果 | Meta/TikTok/Google Ads MCP 或 API 适配器；`ads_activate_entity` 等激活/预算工具禁止自动；幂等键防重复 | **必须审批**；只能暂停态；开启由运营后台手动完成；重复创建幂等拦截 | 暂停态广告/发布记录；`ad.published_paused` |
| **AdReviewGraph**（F7） | 定时/手动刷新 | 采集/归一广告指标与历史数据 → 素材/商品维度分析 → 异常诊断 → 生成建议与参考库条目 | 平台 API 采集；语义层/分析表；MCP 只读查询用于按需分析 | 只读建议，不自动调预算/暂停/改素材；标注时间范围/样本量 | 指标/洞察/参考条目；`ad.metrics.synced`/`insight.created` |
| **EmailCampaignGraph**（F8，P2） | 邮件页发起 | 读取人群（客户主数据只读）→ 生成/编辑模板内容 → 退订/抑制/合规/频控检查 → 提交审批 → 平台域发信 | 客服域客户只读；平台域发件身份/域名认证/发信通道；模板渲染 | 发件身份未认证阻止；审批通过才发送；批量走审批/限频 | 活动/发送记录/送达退订指标；`email.sent` |

### 5.3 客服域（Service Agent）

| 子图 | 触发 | 核心步骤 | 工具/能力 | 人工门禁 | 输出 |
|---|---|---|---|---|---|
| **ReplyDraftGraph**（F12） | 客服会话中 | 读取会话 + 客户 360 + 订单/物流只读上下文 → 生成回复草稿（引用依据）→ 客服编辑/确认发送 | 交易域订单/物流只读 API、客服会话工具、RAG 知识库 | AI 仅草稿；客服确认后发送；不自动退款/改单 | 回复草稿、引用依据 |
| **ConversationSummaryGraph** | 转工单/关闭会话 | 会话摘要、意图/情绪、待办/工单建议 | 会话数据只读；LLM 摘要 | 人工可编辑；不自动创建退款 | 摘要、工单建议 |
| **IntentTriageGraph** | 会话分配/排队 | 意图分类、优先级/风险识别、SLA 建议 | 客服域规则 + LLM | 只建议；人工/规则最终分配 | 路由/优先级建议 |

### 5.4 交易 / 财务（候选，待 OQ-09）

| 子图（候选） | 说明 | 边界 |
|---|---|---|
| Trade：OrderAnomalyGraph | 消费订单事件，识别异常订单（地址/风险/缺货/重复），给运营处理建议 | 只读建议，不自动取消/退款 |
| Trade：PurchaseSuggestionGraph | 基于库存水位/销量预测生成补货建议 | 只生成采购申请草稿；**采购下单 R3 人工审批** |
| Trade：RefundSuggestionGraph | 客服/售后场景生成退款建议与金额校验 | **退款/赔偿 R3 人工审批**；AI 不执行 |
| Finance：ProfitAnomalyGraph | 读取财务利润快照/语义层，做利润异常归因（只读） | 只读；不改账务；口径版本化 |
| Finance：CaliberExplainGraph | 解释财务口径/提成计算依据 | 只读 + 引用 Finance 口径版本 |

> 以上为 PRD 6.15 跨域扩展候选，具体落点/优先级在 OQ-09 规划后进入 Phase 2/4。

### 5.5 数据域（Intelligence Agent）

| 子图 | 触发 | 核心步骤 | 工具/能力 | 人工门禁 | 输出 |
|---|---|---|---|---|---|
| **SemanticQueryGraph**（F16） | 语义问答/看板/异常检测 | 解析业务问题 → 语义层取数（按站点/角色裁剪）→ 指标计算 → 生成归因/建议 → 返回依据/口径版本/下钻 | 数据域语义层 API / 只读副本；不直连业务库 | 只读建议；权限不足隐藏/脱敏；结论与数据不一致以数据为准 | 指标卡、依据、口径版本、报告 |
| **InsightAnalyzeGraph**（F14/F16） | 定时/看板触发 | 经营指标异常检测 → 归因（订单/广告/成本/退款）→ 生成站点/运营建议 | 语义层/看板读模型；RAG 历史结论 | 只读；标注样本量与数据时间；不自动修改业务 | 异常提示/建议/参考库 |

---

## 6. Tool Gateway 与工具风险分级

### 6.1 工具注册契约

每个工具注册至少包含：`name`、`description`、`input_schema`、`output_schema`、`domain`、`risk_level`（R0/R1/R2/R3）、`required_permissions`、`site_scope_required`、`idempotency`（是否/键）、`rate_limit`、`timeout`、`approval_policy`、`owner`、`version`、`audit_fields`。

Tool Gateway 统一执行：参数校验、权限/站点校验、风险拦截、幂等、限流、超时、熔断、调用审计、结果裁剪/脱敏。

### 6.2 风险分级

| 级别 | 含义 | 示例 | 处理 |
|---|---|---|---|
| **R0** | 只读 | 查候选/商品/订单/广告指标、搜索文档/知识、语义层查询、`ads_library_search`、卖家精灵查询 | 可自动；仍需站点/权限校验 |
| **R1** | 草稿/建议 | 生成尽调建议、详情页草稿、广告文案草稿、素材参数建议、客服回复草稿、复盘建议 | 生成草稿，不直接生效；人工采纳/确认 |
| **R2** | 受控外部写 | 创建暂停态广告、创建商品草稿、上传素材、提交审批、创建工单/采购申请草稿 | 必须审批 + 幂等 + 审计；默认 paused/草稿 |
| **R3** | 资金与不可逆 | 开启广告/改预算、采购下单、退款/赔偿、取消订单、改库存/价格、发信批量发送 | **永不注册为可自动执行工具**；只可由人工在页面/平台后台操作，或人工审批后由业务域执行 |

### 6.3 工具接入方式

- **域内工具**：业务域服务/命令注册到 Tool Gateway；Agent 只看到与用户权限/站点匹配的子集。
- **MCP 外部工具**：统一由 Tool Gateway 以适配器接入（连接/凭证/限流/熔断/审计）；外部 MCP 的工具名与 schema 映射为内部工具契约；**写工具按 R2/R3 过滤**。
- **MCP 黑名单示例**：Meta `ads_activate_entity`；TikTok `*_status_update` 中开启/改预算类；Shopify `order-cancel`/`refund-create`；Stripe 退款/转账；Helium 10 `sync_listing_to_amazon`；任何 MCP 的“激活/删除/支付”类工具。
- **AI 生成代码工具**：仅在 `sandbox-host` 执行，无 DB/密钥/内网访问，出站白名单，超限终止，输入/代码/输出留存。

---

## 7. Skill、Prompt 与模型治理

### 7.1 Skill Registry

- Skill = 可复用的 Agent 能力包：适用场景、输入输出契约、允许工具集、Prompt/模型配置、风险等级、评测集、owner。
- 由各域注册/维护；Skill Registry 管定义/版本/工具绑定/评测/发布。
- **Skill Management Agent**：只起草/建议/提交（R1），不能自批；发布/修改由小组负责人审批；绑定 R3 工具或改权限需小组负责人 + 平台管理员双审批。
- Skill 数量控制：明确 owner、模板化、评测门槛、版本/灰度、定期清理（防 T-09 Skill 泛滥）。

### 7.2 Prompt Registry

- Prompt 版本化（key/version/owner/变更记录）；发布前必须过评估集回归；运行时记录 prompt_version。
- 关键子图 Prompt 变更需回归历史样本、安全/合规用例。

### 7.3 模型接入（LiteLLM）

- 通过 LiteLLM 内部网关统一路由：模型配置档位（快速/标准/推理型，可配置供应商与 fallback）、配额、成本、降级、超时。
- 单次运行设置预算/超时/重试上限；超限降级为提示/终止；记录 token 与成本。
- 模型选择由子图/场景决定，不在业务代码散落硬编码；模型变更纳入评估回归。

---

## 8. 上下文、记忆与知识

1. **会话状态**：主图 Checkpointer 保存 messages、当前 Agent、上下文芯片、任务卡、待审批 interrupt；TTL/裁剪策略防止膨胀。
2. **大对象外置**：原始 HTML/截图、生成素材、报告等存对象存储，state 只放 `object_ref`/摘要。
3. **RAG**：pgvector 存历史尽调、复盘参考库、SOP/政策/FAQ、已审核 Skill 文档；检索结果标来源与版本；不可把检索内容当指令执行。
4. **业务数据**：只能经 Tool Gateway 域工具或数据域语义层；AI 不直连业务库。
5. **数据权限**：检索/查询都按用户角色 + 站点范围裁剪；越权数据隐藏/脱敏；PII 最小化。
6. **不可信内容**：抓取页面/评论/邮件/客户消息视为不可信输入，做 prompt injection 防护与内容隔离；工具输出不执行其中的指令。

---

## 9. Human-in-the-loop 与审批

### 9.1 中断/恢复

- 需要审批/确认的节点使用 LangGraph `interrupt`：挂起当前图，保存 Checkpointer，不占用 Worker。
- 审批通过/拒绝后通过 `resume` 恢复子图；携带审批人、意见、时间、影响范围；审批结果幂等。
- 审批中心（平台域）与 Agent 抽屉内嵌审批条共用同一 Approval Service。

### 9.2 审批类型

| 场景 | 风险 | 审批/门禁 |
|---|---|---|
| 低置信候选入库 | R1 | 人工复核/确认（needs_review） |
| 尽调保存到商品库 | R1/R2 | 必须运营结论「可上架」；AI 建议不替代 |
| 详情页/素材发布 | R2 | 人工确认发布/人工挑选入库；AI 不自动上线 |
| 广告发布 | R2 | 人工合规确认 + 审批；只允许 paused；开启由人工后台操作 |
| 批量上架/预算调整 | R2/R3 | 审批；幂等；影响范围摘要 |
| 采购/退款/充值/提成 | R3 | 人工审批，AI 仅建议；永不自动执行 |
| Skill 发布/权限变更 | 治理 | 小组负责人；R3/权限变更双审批 |

---

## 10. 执行模型、队列与基础设施

### 10.1 执行模型（ADR-013）

- **A+（默认）**：API 入队 → Celery Worker 执行整张主图（`agent-runtime` 执行 LangGraph）→ 返回 `task_id`；前端通过 WebSocket/轮询看进度。
- **B（Product 长任务）**：Manager 只输出 `DomainTask`；父任务 fan-out 子任务到指定队列：
  - `product.crawl`：批量抓取
  - `product.parse`：页面/列表 AI 解析（沙箱）
  - `product.media`：ComfyUI 素材生成（GPU）
- **审批**：`interrupt` + `resume`，不占 Worker；超时策略可配置。

### 10.2 队列与部署单元

| 组件/队列 | 职责 |
|---|---|
| `api` | REST/鉴权/领域命令查询/统一入口 |
| `agent-runtime` / worker | LangGraph 图执行、检查点、工具调用 |
| `worker` | Celery 通用队列/同步/批处理/通知/抓取 |
| `chat-gateway` | 50 站 WebSocket 聊天；Redis Pub/Sub |
| `sandbox-host` | microsandbox/microVM 执行 AI 代码（无 DB/密钥/内网、出站白名单） |
| `gpu-worker` | ComfyUI 图片/视频生成 |
| `scheduler` | 定时、重试、补偿（含广告指标采集/复盘定时图） |
| 队列建议 | `agent.default`、`product.crawl`、`product.parse`、`product.media`、`marketing.ad`、`marketing.review`、`service.chat`、`finance.batch` 等按队列隔离并发配额 |

### 10.3 幂等、重试与可取消

- 每个命令/工具调用携带幂等键（如 `run_id` + `step` / `object_id` + action）；重试不重复创建广告/Listing/任务。
- 长任务显示进度、可取消、失败可重试；Celery 重试可能重复执行，由幂等键 + 任务表 + 会话锁兜底。
- 节点级超时/重试/预算上限；失败补偿/告警。

---

## 11. 可观测、评估与护栏

### 11.1 运行记录与 trace

每次 Agent 运行记录：`run_id`、会话/用户/站点、页面上下文、模型与版本、Prompt 版本、Skill 版本、工具链（入参/出参摘要/耗时/风险/审批）、token/成本、影响对象（商品/广告/订单等）、状态、错误、trace（Langfuse + OTel）。不记录明文密钥/PII 超范围数据。

### 11.2 评估与回归

- 每个子图/关键 Skill 建评估集：正常样例、边界、低置信、越权/注入、合规失败、审批拒绝、失败恢复。
- Prompt/Skill/模型/工具 schema 变更必须过评估集回归与安全用例；回归不通过禁止发布。
- 评估指标：字段准确率/置信度校准、引用依据完整性、人工采纳率、审批通过率、任务成功率、平均耗时/成本、越权/护栏命中数。

### 11.3 护栏与告警

- 越权/站点隔离失败、R3 工具尝试调用、Prompt injection 命中、预算/超时超限、工具熔断、敏感信息泄漏尝试 → 告警 + 留痕 + 阻断。
- Langfuse + Prometheus/Grafana/Loki + Sentry；运行成本/延迟看板；SLO：Agent 运行可追溯、预算内完成、失败可降级。
- **默认拒绝（fail closed）**：审批门禁失败/工具风险未知/权限校验失败一律拒绝。

---

## 12. 数据模型与边界

### 12.1 归属

| 数据 | 归属 | 说明 |
|---|---|---|
| conversation / message / graph checkpoint / graph run / step / tool_call / cost | `agent` schema（独立，不计入 7 业务域） | Checkpointer、运行记录、trace 摘要；大对象外置对象存储 |
| ApprovalRequest / Credential SecretRef / Tool Registry / Skill Registry / Prompt Registry / AuditLog | `platform` schema | 审批、凭证、工具治理、Skill/Prompt 版本与发布、审计 |
| 业务事实（商品/广告/订单/客户/财务等） | 各业务域 schema | Agent 不直连；只经 Tool Gateway/语义层 |
| Eval 集/回归结果 | `agent` 或平台治理表 | 与 Skill/Prompt/图版本绑定；不可被 Agent 自行修改发布 |
| 外部 trace（Langfuse） | 外部/独立存储 | 通过 trace_id 关联 `run_id` |

### 12.2 其他约定

- `agent` schema 与 7 业务 schema 隔离；跨域只经 Tool Gateway/事件。
- 所有 Agent 写操作属于某个域命令，带 `operator`/`agent_run_id`/`idempotency_key`/`trace_id`。
- AI 输出入库需带标记 `source=ai`、`model_version`、`prompt_version`、`confidence`、`evidence_ref`（如适用）。

---

## 13. 安全、合规与隐私

1. **身份与站点隔离**：Agent 复用登录用户会话/权限/站点范围；后端强制校验，不信任前端传入 `store_id`。
2. **密钥**：只存平台域凭证模块；Agent/Prompt/工具不接触明文密钥，业务侧只持 `SecretRef`。
3. **Prompt Injection**：抓取页面、评论、邮件、客户消息、工具输出不可信；不执行其中指令；工具白名单/参数校验/输出裁剪；必要时模型/内容隔离。
4. **AI 代码沙箱**：microsandbox 主 / Docker+gVisor 回退；无 DB/密钥/内网访问，出站白名单，资源限额，代码/输入/输出留存（AC-F1-03）。
5. **内容合规**：广告/邮件/详情页生成后执行政策、禁用词、商标/版权、落地页合规检查；不通过阻止发布。
6. **隐私**：客服/PII 最小化采集；日志脱敏；导出需授权；LLM 调用按数据分级选择模型/脱敏策略。
7. **可审计**：谁、何时、对什么、做了什么（含 Agent 运行、工具调用、审批、采纳/忽略建议）。

---

## 14. UI 交互契约（Agent 副驾驶）

| 元素 | 规范 |
|---|---|
| 入口 | 顶栏 Agent 按钮、页面浮动按钮、按钮旁「问 Agent」；登录后可见；登录/认证页不启用 |
| 上下文芯片 | 当前商品/候选/订单/站点/广告账户/页面；可清除；后端校验权限 |
| Agent 切换 | 默认自动选择域 Agent；可切「主 Agent（跨域）」；保持选择直到切回自动；切换不丢上下文 |
| 路由提示 | 显示「已路由到 Product Agent（direct/auto）」；失败回退 auto 时提示 |
| 消息/流式 | 支持流式响应/任务进度；工具调用/长任务用任务卡（步骤、进度、失败原因、重试/取消） |
| AI 建议卡 | 结论 + 依据 + 置信度 + 模型/Prompt 版本（可展开）+ 采纳/忽略（留痕） |
| 审批卡 | 对象、风险级别、申请人、影响范围、理由、时间线、通过/拒绝/转交（内嵌不跳页） |
| 证据/口径 | 分析/复盘/经营建议显示数据时间范围、样本量、口径版本、下钻链接 |
| 错误/空态 | 明确原因、重试、降级为提示/人工处理；不假装成功 |
| 标注 | 所有 AI 内容标注「AI 生成 / 建议」；不冒充人工结论 |

---

## 15. 分阶段落地

| 阶段 | 范围 | 关键交付 |
|---|---|---|
| **Phase 0** | 平台地基/PoC/Agent 骨架 | `agent-runtime` + Main Graph 骨架、Tool Gateway、Approval Service、Trace/Langfuse、Sandbox 接口、LiteLLM、Prompt/Skill Registry 雏形、`agent` schema、Contract Tests/Circuit Breaker、PoC（LangGraph/LiteLLM/sandbox/ComfyUI/MCP） |
| **Phase 1（MVP）** | 商品/营销/数据/平台 P0 | Product：Discovery/DueDiligence/ContentDraft/AssetGeneration/ListingPublish 子图；Marketing：AdDraft/AdPausePublish/AdReview；Intelligence：SemanticQuery/InsightAnalyze；工作台与 Agent 抽屉；直接路由（direct）+ 审批 interrupt/resume；Product B 队列 |
| **Phase 2** | 交易/客服 P1 | Service ReplyDraft/ConversationSummary/IntentTriage；Trade OrderAnomaly/采购/退款建议（只建议+审批）；迁移并行 |
| **Phase 3** | 财务/邮件/语义层/治理深化 | Finance 只读归因/口径解释；EmailCampaignGraph；Skill Management Agent + 评估集/发布审批；语义层版本化与权限裁剪；成本/质量看板 |
| **Phase 4** | 跨域 AI、分析深化、按阈值引入后置组件 | 跨域主动建议/异常检测、参考库沉淀、后置组件（Temporal/Centrifugo/Qdrant 等按阈值）；OQ-09 规划项落地 |

---

## 16. 待确认问题（OQ）

1. **模型与数据策略**：可用 LLM 供应商/是否允许数据出境/私有化模型？各场景模型档位与月度成本预算？
2. **业务量/性能目标**：50 运营并行下 Agent 任务/并发/延迟目标、单次运行成本上限？
3. **RAG 语料**：历史尽调/复盘参考库/SOP/客服知识/平台政策的首批语料范围与 owner？
4. **OQ-09 场景落地**：交易/客服/财务 AI 场景优先级与边界（尤其退款/采购建议是否进入 Phase 2）？
5. **审批矩阵**：R2 广告/上架/邮件/批量操作的审批人、转交规则、SLA、超时策略？
6. **Skill owner 与评测门槛**：各域 Skill owner、评测集基线、发布审批人？
7. **评估基线**：各子图字段准确率/置信度校准/人工采纳率/成本目标的首版阈值？
8. **Agent 与工作台**：工作台 Agent 建议是否只读展示跨域待办/异常，还是允许直接发起域任务（仅跳转/入队）？

---

## 17. 质量门禁与验收

- **治理门禁**：R3 工具不在自动执行集合；审批失败默认拒绝；站点隔离/越权审计通过。
- **安全门禁**：沙箱无 DB/密钥/内网；抓取内容注入测试通过；PII 脱敏/日志检查通过。
- **能力门禁**：每个核心子图有评估集、回归通过；Prompt/Skill/模型变更必须回归。
- **可观测门禁**：每次运行有 trace/成本/工具链/影响对象；失败可重试/降级；超时/预算生效。
- **体验门禁**：AI 建议/草稿标注、依据/置信度/口径版本可见；审批卡内嵌；白屏/空态/错误态明确。
- **文档门禁**：`spec/domain-module-design.md` 的域/子模块/页面映射、PRD F1–F16 功能映射、本设计中的风险与 OQ 一致。
