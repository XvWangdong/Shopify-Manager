# Shopify 独立站 ERP · 选品 / 广告 / Shopify / 独立站相关 MCP 服务调研

> 位置：`spec/mcp-services-research.md`
> 依据：`spec/prd.md`（v1.3）、`spec/technical-decision.md`（v1.5）
> 信息检索时间：2026-12-28
> 说明：MCP 生态变化很快（尤其官方 MCP 的 Alpha / Early Access 状态），本文用于 Phase 0 候选盘点与 PoC 选型，**最终接入前必须以官方文档和实测为准**。

---

## 1. 调研结论（TL;DR）

1. **选品最直接可用**：卖家精灵官方 MCP（Amazon 商品/类目/关键词/评论/竞品广告洞察），以及 Keepa 官方 MCP（价格/BSR 历史、Product Finder、Deals）；Helium 10、Jungle Scout MCP 作为已有订阅时的备选。
2. **Meta 广告库**：官方 Meta Ads MCP 自带只读工具 `ads_library_search`，可作为第一入口；普通商业广告覆盖不足时，用第三方 Meta Ad Library MCP（Proxy / ScrapeAdLibrary / 开源 CLI / Apify）补充，但需评估 ToS、限流与数据稳定性，且公开广告库没有转化/ROAS 数据。
3. **单链接 / 竞品列表页抓取**：Firecrawl MCP、Apify MCP、Playwright MCP 可做加速或兜底；按 `technical-decision.md`，生产核心仍建议保留 Playwright + Scrapy/httpx + 代理池，MCP 只作为可选加速器，原始 HTML/截图与解析结果由本系统留存。
4. **广告发布**：Meta、TikTok 官方 MCP 都提供创建能力且 Meta 明确创建为 paused；TikTok 官方约 400 个工具覆盖最全。**Google Ads 官方 MCP 目前以查询/报表和有限资产变更为主，没有公开的 Campaign/AdGroup/Ad 创建工具**，F6 需要 Google Ads API 直连适配或第三方托管 MCP 补位。
5. **Shopify**：官方 **Shopify Dev MCP** 只提供文档/schema/校验，不碰店铺数据；**Shopify MCP**（`mcp.shopify.com`）是 Early Access/Partner 申请，提供 Admin GraphQL 读写；**Shop MCP / UCP Catalog 等**面向买家侧购物，不是内部 ERP 管理后台。**没有正式 GA 的官方 Shopify Admin MCP**。
6. **50 站生产核心不建议依赖 MCP**：Shopify 多店铺上架、订单同步、退款、广告数据采集等核心链路，应按技术方案走**平台域适配器 + 官方 API + Webhook**；MCP 主要用于 Agent 工具（如 Agent 发起广告发布/取数）与开发辅助（Shopify Dev MCP）。
7. **独立站扩展**：Klaviyo MCP（邮件）、Stripe MCP（支付/退款）、GA4 MCP（分析）、DataForSEO/Ahrefs/Semrush MCP（SEO）、Google Merchant Center MCP（Alpha，Shopping 商品诊断）、ComfyUI MCP（素材生成）可作为对应 PRD 功能的候选或备选。
8. **治理是前提**：所有 MCP 写入类工具必须经 Tool Gateway 做 R0–R3 分级；**激活广告、采购下单、退款/赔偿永不自动**；Meta 的 `ads_activate_entity`、TikTok 的投放/预算变更、Shopify 的 `order-cancel/refund-create`、Stripe 的 `stripe_api_write` 等必须从自动可执行工具中剔除或强制人工审批。

---

## 2. PRD 能力 → MCP 映射总览

| PRD 功能 | 相关 MCP 候选 | 结论/备注 |
|---|---|---|
| F1 多渠道选品采集 | 卖家精灵 MCP、Keepa MCP、Helium 10/Jungle Scout MCP、Meta Ads MCP（`ads_library_search`）、第三方 Meta Ad Library MCP、Firecrawl/Apify/Playwright MCP | 卖家精灵与 Meta 广告库优先 PoC；单链接/列表页生产仍建议自建抓取 |
| F2 商品尽调 | 卖家精灵/Keepa（数据补齐）、LLM/Agent 内部工具 | 无专门“尽调 MCP”，尽调编排走自有 Agent + Tool Gateway |
| F4 详情页 / 素材生成 | ComfyUI MCP（或直连 GPU Worker）、DataForSEO/Ahrefs/Semrush MCP（SEO 数据，可选） | 素材生产按技术方案走 ComfyUI GPU Worker + 工作流注册表；MCP 可作为 Agent 控制面 |
| F5 多店铺上架 | Shopify Dev MCP（开发期）、Shopify MCP（Early Access）、社区 Shopify Admin MCP | 生产建议 Shopify Admin GraphQL API 适配器；社区 MCP 仅 dev/PoC |
| F6 广告生成与暂停态发布 | Meta Ads MCP、TikTok for Business MCP、Google Ads MCP（能力缺口） | Meta 创建即 paused；TikTok 覆盖全但需过滤激活/预算工具；Google 需 API 直连/第三方补位 |
| F7 广告数据采集与复盘 | Meta/Google/TikTok Ads MCP 的只读报表工具、GA4 MCP | 150 账户规模建议 API 直连 + 内部归一化，MCP 用于 Agent 探索性查询 |
| F8 自营邮件营销 | Klaviyo MCP（如使用 Klaviyo） | PRD 方案为 SES + 按店铺发件身份；Klaviyo 仅在业务已用 Klaviyo 时考虑 |
| F9 / F10 / F11 订单/采购/退款 | Shopify Admin MCP（社区）、Stripe MCP（支付退款） | 核心走官方 API + 审批；MCP 写入必须 R3 人工审批 |
| F12 客服 | 无直接 MCP；Shopify/客户主数据走内部 API | 不依赖 MCP |
| F13 财务核算 | Stripe MCP / GA4 / 广告报表 MCP 仅作数据补充 | 财务口径仍由内部账务与语义层负责 |
| F14 / F16 分析/语义层 | GA4 MCP、Search Console API/社区 MCP、SEO MCP | AI 只能经语义层读业务数据；外部 MCP 数据先入仓再语义化 |

---

## 3. 服务清单与评估

### 3.1 选品与市场研究

| 服务 | 类型/接入 | 关键能力 | 限制与注意 | 对应 PRD | 建议 |
|---|---|---|---|---|---|
| **卖家精灵 MCP** | 官方；托管 Streamable HTTP；地址 `https://mcp.sellersprite.com/v2/mcp`；请求头 `secret-key` | 官方接口说明列 28 个工具：`asin.detail`、`asin.list`、`product_research`、类目/关键词/评论、`ads.insights.lookup` 等；覆盖选品、竞品、关键词、市场、评论、竞品广告洞察 | 按成功调用计费（翻页另计，评论每 20 条计 1 次）；列表有深度上限（约 2,000–3,000 条）；销量为估算值；不支持实时自然/广告排名；只覆盖 Amazon 公开数据，不读自有店铺；MCP 套餐与网页版/插件/API 不互通 | F1 / F2 | **P0 PoC 首选** |
| **Keepa MCP** | 官方；`https://keepa.com/mcp`；OAuth 或 Bearer API Key | 27 个工具：商品/价格/Buy Box、价格与 BSR 历史、Offers/费用、Product Finder、Deals、Best Sellers、Seller Finder、价格提醒 | 需要 Keepa API 订阅或 Keepa Pro 的小额 API 额度；调用消耗 token，响应含余额；部分 OAuth 客户端兼容性需实测 | F1 / F2 | **推荐（补历史价格/BSR）** |
| **Helium 10 MCP** | 官方；`https://mcp.helium10.com/mcp`；OAuth 2.1 + PKCE + DCR；GitHub `helium10/Helium10-MCP` | 商品研究、关键词/ABA、Listing 评分、P&L、库存、广告查询；覆盖 Amazon、Walmart US、TikTok Shop US | 需 Diamond 及以上；官方口径约 186 工具/30 分组（不同页面工具数不一致，以连接后 `tools/list` 为准）；每月 1,000 次调用，超出另购；**不能直接读 Seller Central**，数据来自 Helium 10 | F1 / F2 | 备选（已有 H10 订阅） |
| **Jungle Scout MCP** | 官方（Cobalt 数据）；需 Demo/CSM 开通 | 商品数据库、销量估算、关键词、市场份额等 | 主要面向 Cobalt 客户，公开文档与自助接入信息少 | F1 / F2 | 备选（已有 JS Cobalt） |
| **Meta Ads MCP（`ads_library_search`）** | Meta 官方；`https://mcp.facebook.com/ads`；OAuth / User Token / System User Token | 除广告管理外，提供公开 Meta Ad Library 检索（`ads_library_search`），可做竞品广告与素材线索 | 公开广告库多数商业广告无花费/曝光/转化；EU/UK 及政治广告才有透明度数据；需注意权限与广告库条款 | F1 | **Meta 广告库首选入口** |
| **Proxy（原 facebook-ads-library-mcp）** | 第三方托管 `https://mcp.useproxy.dev/mcp`；开源自托管 `proxy-intell/facebook-ads-library-mcp` | 托管版覆盖 Meta / Google / LinkedIn / TikTok(EU) 广告库、TikTok/Instagram 自然内容；关键词/广告主/国家筛选、广告素材分析、竞品追踪 | 托管版免费 20 credits/天；自托管需 ScrapeCreators credits + Gemini；非官方，需评估 ToS 与稳定性 | F1 | 备选/PoC |
| **ScrapeAdLibrary MCP** | 第三方托管 `https://api.scrapeadlibrary.com/mcp`；OAuth | `search_ads`、`get_ad`、`get_page`、`get_page_ads`、`search_pages`；支持 EU/UK 透明度数据 | 按 credits 计费；空结果/错误不扣；依赖第三方数据源 | F1 | 备选/PoC |
| **facebook-ad-library-mcp-cli** | 开源 CLI+MCP（npm `@thenavidm/facebook-ad-library-mcp-cli`），9 个只读工具 | 关键词/广告主搜索、广告详情、素材查看、视频转录、广告主新增/停止对比、EU 透明度 | 免费后端靠浏览器抓取，易被限流；视频转录需 ScrapeCreators；无转化/ROAS 数据 | F1 | 备选（低成本验证） |
| **AdRadar MCP** | 第三方托管 `https://adradarmcp.cloud/mcp`；OAuth/Bearer | Meta 广告库搜索、Google Ads 透明度、广告文案评分 | 托管闭源服务，免费 3 次扫描后按 credits；非官方 | F1 | 备选 |
| **Firecrawl MCP** | 官方；`https://github.com/firecrawl/firecrawl-mcp-server`；远程 `https://mcp.firecrawl.dev/v2/mcp`，支持 keyless 有限免费 / OAuth / API Key；可自托管 | `firecrawl_scrape`、`firecrawl_search`、`map`、`crawl`、`interact`、`monitor`、`parse`；支持 Markdown、结构化/品牌信息、页面交互 | 免费 keyless 只开放有限的 scrape/search/parse；其余按 credits；结构化字段仍需 AI 解析；需评估目标站反爬与条款 | F1 / F2 | 备选（单链接/列表页加速） |
| **Apify MCP** | 官方；`https://mcp.apify.com`（OAuth/Bearer）或本地 `npx @apify/actors-mcp-server` | `search-actors`、`fetch-actor-details`、`call-actor`、`get-dataset-items` 等；可调用 Apify Store 上 Amazon、Meta 广告库、社媒、电商爬虫 Actors | `call-actor` 默认最多等待 45 秒，长任务需轮询/取 dataset；Actors 单独计费；Actor 质量参差 | F1 | 备选（按 Actor 验证） |
| **Playwright MCP** | Microsoft 官方开源；本地 stdio | 真实浏览器操作页面；适合登录态/动态页面/反爬兜底 | 不是数据源；需要自建代理/限速/重试与原始页面留存 | F1 | 兜底 / 开发辅助 |
| **DataForSEO MCP** | 官方；`https://mcp.dataforseo.com/v3/mcp` 或本地/自托管；OAuth | SERP、Labs 关键词/市场、Backlinks、Domain Analytics、Business Data 等；按量计费 | 需 DataForSEO 账号；按 API 用量付费；数据需自行入仓 | F1 / F4 / F14 | SEO 备选 |
| **Ahrefs MCP** | 官方；`ahrefs.com/seo-mcp`；托管 | 关键词、竞品流量、外链、内容/SEO 研究 | 需 Ahrefs Lite 及以上付费套餐；按 API units；单次行数受限 | F1 / F4 / F14 | SEO 备选（已有 Ahrefs） |
| **Semrush MCP** | 官方；`https://mcp.semrush.com/v2/mcp`；OAuth/API Key | SEO API、Trends API、Projects 只读；关键词/竞品/流量数据 | 需对应 Semrush 订阅与 API units；MCP 主要提供数据查询 | F1 / F4 / F14 | SEO 备选（已有 Semrush） |

**重点说明：**

- **卖家精灵**是 PRD F1 中唯一被点名的选品渠道，官方 MCP 直接提供 `asin.detail` / `asin.list` 等接口，接入成本最低；注意 PRD 写“10 站点”，而官方接口文档 2026-11-25 列了 19 个 `marketplace` 代码、FAQ 仍写 10 个主要站点，需在采购/ PoC 时确认实际账号权限。
- **Meta 广告库**：官方 Meta Ads MCP 的 `ads_library_search` 适合“关键词/广告主搜广告”，但对普通商业广告的覆盖、花费和曝光有限；第三方 MCP 多依赖爬虫，结果波动和条款风险更高，必须做“空结果不误判为无广告”的校验（AC-F1-06）。
- **Keepa 与卖家精灵**可互补：卖家精灵强在 Amazon 选品、关键词、评论、类目；Keepa 强在长周期价格/BSR、Buy Box、Product Finder 与 Deals。
- **Firecrawl / Apify / Playwright MCP** 不替代“原始页面留存 + 自建解析”的架构要求；如使用第三方抓取服务，原始 HTML/截图仍需回存本公司对象存储，AI 解析在沙箱执行。

---

### 3.2 广告投放、数据与复盘

| 服务 | 类型/接入 | 关键能力 | 限制与注意 | 对应 PRD | 建议 |
|---|---|---|---|---|---|
| **Meta Ads MCP（官方）** | Meta 托管远程 MCP：`https://mcp.facebook.com/ads`；OAuth / User Token / System User Token；权限含 `ads_mcp_management` + `ads_read`/`ads_management` 等 | 报表与洞察、Campaign/AdSet/Ad 创建与编辑、Catalog 管理、Signals、A/B 测试与 Conversion Lift、Activity Logs、帮助检索、`ads_library_search` | 写工具创建实体默认 **paused**，但存在 `ads_activate_entity`（会开始花钱）→ 必须禁止自动调用；据第三方说明当前无图片/视频上传工具，Creative 只能引用广告账户已有素材；System User Token 仅支持 Employee-role；需 Meta App/OAuth 配置 | F6 / F7 | **P0 PoC 首选（Meta）** |
| **Pipeboard Meta Ads MCP / All Ads MCP** | 第三方托管；`https://meta-ads.mcp.pipeboard.co/`；All Ads：`https://ads.mcp.pipeboard.co/`；OAuth | Meta/Google/TikTok/LinkedIn/Microsoft/Pinterest/Snap/Reddit/Amazon Ads/Amazon DSP/AppLovin 多平台；Meta 130+ 工具，含 Campaign/AdSet/Ad/Creative/Insights/定向/素材上传等 | 非 Meta 官方；托管服务按套餐/credits；需评估供应商锁定与数据合规 | F6 / F7 | 备选（多平台统一或 Google 补位） |
| **Google Ads MCP（官方）** | `github.com/googleads/google-ads-mcp`；Python 3.11+；stdio 或 Streamable HTTP；ADC / OAuth | GAQL 查询、账户发现、资源元数据、资产创建（文本/图片/YouTube 视频/Sitelink/Callout/Structured Snippet）、视频上传、标签、否定关键词/共享否定集；写操作有 **Propose & Confirm** 校验和 | **按当前公开工具清单没有 Campaign/AdGroup/Ad 创建工具**；对 F6 完整“生成并暂停态发布”存在能力缺口；写工具需人工确认；Google Ads API 访问受 Cloud 项目审批/访问等级影响 | F6 / F7 | **只读/诊断可用；创建需补位** |
| **Google Ads API 直连 / 第三方 Google Ads MCP** | Google Ads API 直连；或 Pipeboard 等多平台托管 MCP | 直连可完整创建 Campaign/AdGroup/Ad 并设置 paused；第三方可省接入工作 | 直连需自行封装 OAuth/刷新、限流、合规与审计；第三方非官方 | F6 / F7 | **F6 Google 建议直连 API 或 PoC 第三方** |
| **TikTok for Business MCP（官方）** | TikTok 托管远程；Progressive：`https://business-api.tiktok.com/open_mcp/tt-ads-mcp-layer`；Flat：`.../tt-ads-mcp-flat`；OAuth + DCR + PKCE；授权 30 天 | 约 400 个工具：Upgraded Smart+、GMV Max、Campaign/AdGroup/Ad、报表、受众、Pixel、Creative/素材/音乐、Catalog、Business Center 等 | 单工具 6 QPS/用户；30 天需重新授权；写工具可创建/修改/改变状态并可能花钱，**必须过滤激活/预算变更工具并强制审批**；创建默认是否 paused 需 PoC 验证 | F6 / F7 | **P0 PoC 首选（TikTok）** |
| **AdsMCP TikTok（本地开源只读）** | `AdsMCP/tiktok-ads-mcp-server`；本地 stdio；自带 TikTok 开发者应用 | 20 个只读工具：Campaign/AdGroup/Ad、报表、受众、Pixel、定向、浪费花费审计 | 无写工具；需自行创建 TikTok 开发者应用与 token | F7 | 备选（只读/安全验证） |
| **get-mcp-ads TikTok Ads MCP** | 开源 `get-mcp-ads/tiktok-ads-mcp-server`；本地 stdio；或托管 getmcpads | 39 个读工具 + 43 个可选写工具；写工具默认关闭，写入需 preview + `confirm: true`；277 指标/16 维度 | 写工具需显式开启；托管版另计费；非官方 | F6 / F7 | 备选（安全写模式参考） |
| **AI-Shopping-Feeds TikTok Ads MCP** | 开源自托管；Python 3.11+ | 65 工具；dry-run、确认词、预算/出价涨幅保护、审计日志、只读模式、工具分组、新 Campaign 默认 paused | 需 TikTok 开发者应用；非官方 | F6 / F7 | 备选（安全护栏参考） |
| **Google Analytics MCP（官方）** | `github.com/googleanalytics/google-analytics-mcp`；官方文档 `developers.google.com/analytics/devguides/MCP`；本地 stdio 或远程 HTTP + OAuth | 账户/Property、`run_report`、`run_funnel_report`、`run_conversions_report`、实时报表、关键事件、自定义维度等 | 默认只读；写工具需 `--allow-write` + `analytics.edit`；需 GA4 权限；数据延迟/口径需标注 | F7 / F14 / F16 | **推荐（GA4 分析）** |
| **Google Merchant Center MCP（官方 Alpha）** | 托管 `https://merchantapi.googleapis.com/mcp`；OAuth 或 Service Account；需要 Google Cloud 项目与 Bearer Token | 13 个工具：商品状态/详情、`report_search` 商品表现/价格洞察/竞争可见性、账户问题、数据源、Program 等 | **Alpha 实验性**；只读 + 有限写（如创建数据源）；与 Merchant API 共享配额；不建议用于高可靠生产 | F6（Google Shopping）/ F14 | 关注/备选（Alpha） |

**重点说明：**

- **Meta 官方 MCP 的 paused 语义与 PRD 很契合**：`ads_create_campaign` / `ads_create_ad_set` / `ads_create_ad` 创建即为 paused；但 `ads_activate_entity` 必须从 Tool Gateway 中移除/禁止自动调用（R3）。另据第三方项目说明，当前 Meta Ads MCP 无图片/视频上传工具，若 F6 需要上传新素材，需先用 Meta Marketing API 上传素材，或使用第三方 MCP 补位。
- **TikTok 官方 MCP 工具数量最多**（约 400），覆盖报表、Campaign、Creative、Catalog、Audience；但“写入可能直接花费预算”的风险最高，建议只加载只读 + 创建（paused）白名单工具，激活/预算调整/删除工具不注册或 R3 审批。
- **Google Ads 是当前最大缺口**：官方 MCP 适合 GAQL 查询、诊断、否定关键词、资产和标签管理；F6 的“创建广告并保持暂停”目前需用 Google Ads API 直连适配，或 PoC Pipeboard 等多平台托管 MCP。不要把“官方 MCP 已覆盖全部写能力”作为前提。
- **广告复盘（F7）**：平台只读 MCP 适合 Agent 按需查询/诊断；150 个账户、日常定时采集仍建议走平台 API + 内部归一化/物化视图，避免把 MCP 当数据管道。

---

### 3.3 Shopify 与独立站交易/运营

#### 3.3.1 Shopify 官方 MCP

| 服务 | 类型/接入 | 能力 | 限制/注意 | 建议 |
|---|---|---|---|---|
| **Shopify Dev MCP** | 官方开源；`npx -y @shopify/dev-mcp@latest`；本地 stdio，无鉴权 | 搜索 Shopify 文档与 API schema、Admin GraphQL schema introspection、校验 GraphQL/Liquid/theme/UI extension 代码、版本解析 | **不访问店铺数据**；仅开发辅助；遥测会上报工具输入/结果到 shopify.dev/mcp/usage（可按需评估） | **开发期推荐**（团队/Agent 写 Shopify API 代码时） |
| **Shopify MCP（Early Access）** | 官方远程；`mcp.shopify.com`；Partner access by request；OAuth/商家授权 | 通过 GraphQL Admin API 读写店铺：商品、主题、常见店铺任务；支持商家在 AI 客户端连接器中管理已有店铺 | **Early Access**，工具名/schema 可能变化；直连 `mcp.shopify.com` 只支持创建/设置新店，已有店铺通过 Shopify 官方 AI 连接器；一次连接一个店铺；第三方说明称连接器不支持退款、取消/捕获订单、标记已付、退货等（以官方/实测为准）；写操作会要求确认 | 关注/申请 Early Access；**不替代 50 站生产 API 适配** |
| **Shop MCP / UCP 系列** | 官方托管 `https://mcp.shop.com/`；以及 Storefront Catalog、Cart、Checkout、Order、Customer Accounts MCP（UCP `/api/ucp/mcp`） | 面向买家侧：搜索商品、购物车、结账、订单历史、客户账户；Global Catalog MCP 可跨 Shopify 商户搜商品 | 不是内部 ERP 管理后台；原 Storefront MCP 的 catalog/cart 工具已移除，改用 Shop MCP 或 UCP；Storefront Catalog 需 UCP agent profile | 不用于 ERP 管理；Global/Storefront Catalog 可研究用于选品线索 |
| **Shopify AI Toolkit** | 官方插件 + skills；含 Dev MCP + Shopify CLI `store auth/execute`；GitHub `Shopify/Shopify-AI-Toolkit` | 文档/schema/校验 + 通过 Shopify CLI 执行经过验证的 Admin GraphQL；`--allow-mutations` 才允许写 | 面向开发/运维工作流，不是 50 站多租户集成方案；store execute 需人工控制 mutation | 开发/运维 PoC 可用 |

#### 3.3.2 社区 Shopify Admin MCP（均非 Shopify 官方）

| 服务 | 能力 | 接入/认证 | 注意 | 建议 |
|---|---|---|---|---|
| **GeLi2001/shopify-mcp** | 31 工具：商品 CRUD、客户、订单查询/取消/退款/履约、Metafield、库存、标签；GraphQL Admin API 2026-01 | 本地；Dev Dashboard Client ID/Secret 自动换取 token；npm `shopify-mcp` | 社区项目，第三方页面显示维护活跃度较低（约 7 个月未更新），需自行复核；含 `order-cancel`、`refund-create` 等危险工具 | 仅 dev/PoC 或参考实现 |
| **acoderacom/shopify-admin-mcp** | 59 个便捷工具 + 原始 GraphQL + live schema search；覆盖商品/集合/发布/元对象/客户/订单/库存/折扣/文件/主题/市场；支持只读模式、工具集、rate-limit 自动重试 | 本地；Dev Dashboard client credentials / OAuth / legacy `shpat_` token | 社区项目；API 目标 2026-10；仍有大量写工具与主题写工具 | 若必须用社区 MCP，优先评估此类的只读模式/工具集 |
| **colbymchenry/shopify-graphql-admin-mcp** | 29 个便捷工具 + 原始 GraphQL + 启动时 live schema introspection（2700+ 类型） | 本地；OAuth client credentials 或 `shpat_` | 社区项目；写工具直接暴露 | 备选 |
| **untitled-developers/shopify-mcp（Kockatoos）** | 136 工具：商品、订单、客户、履约、折扣等 | 本地；client_credentials OAuth | 工具面广、风险面也大；社区项目 | 参考/不优先 |
| **aserper/shopify-mcp** | 75 工具：商品、订单、退款、履约、ShopifyQL 分析等 | 本地；静态 token / OAuth client credentials | 社区项目；含退款/取消等敏感写工具 | 参考 |
| **benwmerritt/shopify-mcp** | 30+ 工具：商品/集合/订单/客户/草稿订单/库存/Metafield/重定向/批量操作；OAuth；fail-closed 只读模式 | 本地；Shopify custom app OAuth/Admin token | 社区项目，基于 GeLi 项目发展；需复核维护状态 | 参考 |

**Shopify 结论：**

- 多店铺（50 站）的生产链路，**推荐自建 Platform Shopify 适配器 + 官方 Admin GraphQL API + Webhook**，使用 Dev Dashboard App 的 client credentials / 每店铺凭证集中管理；这符合 `technical-decision.md` 的“外部系统只经平台域适配器出入”。
- **Shopify Dev MCP** 可直接用于开发阶段，避免 Agent 猜 GraphQL 字段；**Shopify MCP（Early Access）** 可申请跟踪，但暂不作为核心依赖。
- 社区 Admin MCP 适合快速原型或单店验证，不应直接承载 50 站、资金/退款类动作；如使用必须套 Tool Gateway 风险分级与只读限制。

#### 3.3.3 支付、邮件、分析等独立站扩展

| 服务 | 类型/接入 | 能力 | 限制/注意 | 对应 PRD | 建议 |
|---|---|---|---|---|---|
| **Stripe MCP（官方）** | 托管 `https://mcp.stripe.com`；OAuth 或 Agent API Key | `stripe_api_search/details/read/write`、账户信息、Analytics、退款等（`stripe_api_write` 需人工确认）；支持连接 live/sandbox 账号 | OAuth refresh token 14 天过期；2027-01-11 起不再接受 full-access secret key/非 agent restricted key；写操作按 Stripe 的 Human confirmation 与客户端审批；非 Shopify Payments 退款链路 | F11（若用 Stripe） | 备选（支付/退款扩展） |
| **Klaviyo MCP（官方）** | 托管 `https://mcp.klaviyo.com/mcp`；OAuth；可加 `?read-only=true` | 300+ 工具：Profiles、Lists、Segments、Campaigns、Flows、Templates、Events、Metrics、Reporting 等 | 需 Klaviyo 管理员在 Integrations 批准；OAuth 按人授权，多店铺/多账号需规划；发信合规（退订/抑制）仍需本系统约束 | F8 | 备选（已用 Klaviyo 时） |
| **Google Analytics 4 MCP（官方）** | 见 3.2；本地/远程 | 报表、漏斗、转化/ROAS、实时、账户/Property 查询 | 默认只读；数据延迟/口径需标注 | F14 / F16 | 推荐（分析） |
| **Google Search Console** | 无可依赖的正式官方 MCP；`searchconsole.googleapis.com/mcp` 是未公开端点，Google 表示非正式且可能下线；可用 Search Console API 或社区 `mcp-gsc` | 站点搜索表现、点击/曝光/CTR/排名 | 未公开端点不适合生产；社区服务器写操作需谨慎 | F4 / F14 | 用 Search Console API 直连；社区 MCP 仅 PoC |
| **Google Merchant Center MCP（官方 Alpha）** | `https://merchantapi.googleapis.com/mcp`；OAuth/Service Account | 商品状态、 disapprovals、报告、数据源、账户问题；13 工具 | Alpha，可能变更；共享 Merchant API 配额；只读+有限写 | F6 / F14 | 关注/备选 |
| **ComfyUI MCP** | 官方 `Comfy-Org/comfy-mcp`（本地 stdio，经 `comfy-cli` 驱动本地/自有 ComfyUI）；Comfy Cloud MCP `https://cloud.comfy.org/mcp`（远程，按云端 GPU 计费） | 运行工作流（API/UI 导出）、文生图、异步任务监控/取消、输出收集、节点/模型/模板内省、工作流校验/变体 | 本地版需安装 ComfyUI + comfy-cli；部分 partner/云模型消耗 credits；工作流节点仍需白名单与合规检查 | F4.2 | 备选/控制面（生产按技术方案 GPU Worker + 工作流注册表） |

---

## 4. 推荐组合与 Phase 0 PoC

### 4.1 建议组合

| PRD | 推荐路径 | 说明 |
|---|---|---|
| F1 选品 | 卖家精灵官方 MCP + Meta Ads MCP `ads_library_search` +（可选）Keepa MCP；单链接/列表页用自建 Playwright/Scrapy，Firecrawl/Apify 仅作备选 | 原始响应/页面留存，AI 解析入沙箱；跨来源去重按 PRD |
| F2 尽调 | 内部 Agent + 内部计算工具；可选调用卖家精灵/Keepa 补数据 | 不依赖单一 MCP 完成尽调 |
| F4 素材 | ComfyUI GPU Worker + 工作流注册表为主；ComfyUI MCP 可作 Agent 控制/开发试验；SEO 数据可选 DataForSEO/Ahrefs/Semrush MCP | 人工挑选入库、合规检查、参数快照留痕 |
| F5 上架 | 自建 Shopify Admin GraphQL 适配器 + Webhook；开发期用 Shopify Dev MCP；关注 Shopify MCP Early Access | 50 站多租户、幂等、重试、失败重放由本系统承接 |
| F6 广告发布 | Meta Ads MCP（过滤 `ads_activate_entity`、确认 paused）；TikTok for Business MCP（白名单工具、强制 paused/审批）；Google Ads 用 API 直连或 PoC Pipeboard | Tool Gateway 统一做 R2/R3、幂等、审计；绝不自动开启 |
| F7 复盘 | 平台 API 定时采集 + 内部数据仓库；MCP 只读工具供 Agent 按需分析；GA4 MCP 补充站内分析 | 避免 MCP 作为定时数据管道 |
| F8 邮件 | 自建 SES 适配器；若已有 Klaviyo 用 Klaviyo MCP | 仍按店铺发件身份、退订/抑制/投诉流程 |
| F14 / F16 | 内部语义层/dbt + GA4 MCP/SEO 数据入仓 | AI 只能经语义层读业务数据 |

### 4.2 Phase 0 PoC 清单（建议至少覆盖）

- **P-01 卖家精灵 MCP**：验证 `asin.detail` / `asin.list` / `product_research` 字段映射、配额与分页深度、19 vs 10 站点、密钥与 SecretRef 管理；验证空结果/超时/配额耗尽错误。
- **P-02 Meta Ads MCP**：测试账号验证 OAuth/System User Token、创建 paused Campaign/AdSet/Ad、`ads_activate_entity` 隔离、`ads_library_search`、素材上传缺口与权限范围。
- **P-03 TikTok for Business MCP**：验证 OAuth DCR/30 天授权、创建是否默认 paused、工具白名单过滤、6 QPS 限流、报表字段。
- **P-04 Google Ads**：确认官方 MCP 的写能力缺口；验证 Google Ads API 直连创建 paused 广告的可行性；如走第三方（Pipeboard 等）做安全/合规评估。
- **P-05 Meta Ad Library 第三方**：对比 `ads_library_search`、Proxy、ScrapeAdLibrary、Apify/free CLI 的商业广告覆盖率、限流、空结果识别、条款风险与成本。
- **P-06 Shopify**：开发 store 上验证 Dev MCP + Shopify CLI `store auth/execute`；视资格申请 Shopify MCP Early Access；用社区 Admin MCP 只读模式做对照；确定 50 站官方 API 适配器的认证/凭证模型（Dev Dashboard client credentials vs legacy token）。
- **P-07 抓取服务对比**：Firecrawl / Apify / 自建 Playwright 对典型单链接与竞品列表页采集质量、反爬、成本、原始页面留存方式。
- **P-08 ComfyUI MCP**：验证 ComfyUI MCP 调用工作流与现有 GPU Worker/工作流注册表的边界；确定是否只把 MCP 用于开发/Agent 控制面。
- **P-09 扩展 MCP（可选）**：GA4 MCP、Klaviyo MCP、Stripe MCP 的账号/权限、多店铺授权、数据落库与审计。

---

## 5. 风险、治理与待确认问题

### 5.1 治理要点

1. **MCP 不是系统记录源**：核心业务数据同步、上架、订单、财务仍由本公司适配器/服务承接；MCP 仅作为 Agent 工具或外部数据接入方式，符合 `technical-decision.md` 的 Tool Gateway + 契约测试 + 熔断要求。
2. **风险分级与工具白名单**：
   - R0 只读：SellerSprite、Keepa、GAQL 查询、广告报表、`ads_library_search` 等。
   - R1 草稿：AI 生成广告草稿/商品解析，不直接写平台。
   - R2 受控外部写：创建 paused 广告、上传素材、创建草稿商品等，必须审批 + 幂等 + 审计。
   - R3 资金/不可逆：**激活广告、预算调整、采购下单、退款/赔偿、取消订单**永不自动；相关 MCP 工具从自动集合中剔除。
   - 需要重点屏蔽/审批的工具示例：Meta `ads_activate_entity`；TikTok 激活/预算/删除类写工具；Shopify `order-cancel`、`refund-create`、`theme` 写入；Stripe `stripe_api_write`（尤其退款）；Google Ads 变更工具。
3. **凭证与多租户**：MCP 客户端配置中不存明文密钥；统一存平台凭证模块，业务侧只持 `SecretRef`。多数托管 MCP 按“用户 OAuth”授权（Stripe、Klaviyo、Shopify、Meta 等），与 50 站/150 广告账户的服务端无人值守场景不匹配，需优先考虑 System User / Service Account / 自建 API 适配器。
4. **限流、配额与成本**：卖家精灵按次、Keepa 按 token、Helium 10 月度调用上限、TikTok 6 QPS/工具/用户、Apify Actors 与 Firecrawl credits 单独计费；需在 Tool Gateway 做每租户限流、预算和熔断。
5. **数据与合规**：Meta 广告库无转化/ROAS 公开数据；EU/UK 才有花费/曝光透明度；第三方爬虫 MCP 需评估目标平台条款与住宅代理要求；抓取页面内容视为不可信输入，防 prompt injection；AI 解析代码必须沙箱执行。
6. **实验性/稳定性风险**：Shopify MCP 为 Early Access；Google Merchant MCP 为 Alpha；Google Search Console MCP 未公开且可能下线；Shopify Storefront MCP 的 catalog/cart 工具已被移除；官方 MCP 工具名和 schema 可能变化。必须锁版本、做契约测试，并为每个高风险 MCP 准备直连 API 回退路径。
7. **写操作“暂停态”验证**：即使文档称创建为 paused，也要在 PoC 中实际查询平台状态并确认；不要信任单一字段，必要时创建后回读校验，审批恢复后由人工在平台后台开启。

### 5.2 待确认问题（OQ）

- 卖家精灵采购：MCP 独立套餐还是 API？需要哪些站点（10 还是 19 个 `marketplace` 代码）？配额与并发？
- 是否已有 Keepa / Helium 10 / Jungle Scout / Ahrefs / Semrush 订阅？避免重复采购。
- Meta：是否有 Business Manager / System User？`ads_mcp_management` 权限能否申请？素材上传缺口由 Marketing API 还是第三方 MCP 补？
- TikTok：是否有 TikTok for Business 开发者应用/广告账户授权？官方 MCP 的 30 天授权如何批量化管理？
- Google Ads：账号访问等级/Cloud 项目审批状态？F6 是否接受 Google Ads API 直连开发量？
- Shopify：是否能申请 Shopify MCP Early Access？50 站采用 Dev Dashboard App client credentials 还是各店 legacy custom app？是否需要多店切换审计？
- 广告/退款等 R3 动作的审批人、审批流与审计保留要求？
- 邮件用 SES 还是 Klaviyo？支付/退款用 Shopify Payments 还是 Stripe？决定是否引入对应 MCP。
- 第三方 MCP（Proxy、ScrapeAdLibrary、Apify、Pipeboard 等）的采购/法务/数据出境合规是否允许？

---

## 6. 主要来源

**官方/一手文档（检索于 2026-12-28）**

- 卖家精灵 MCP 接口说明：`https://www.sellersprite.com/cn/v3/knowledge/feature/mcp-interface-description`
- 卖家精灵 MCP 开放平台：`https://open.sellersprite.com/mcp`
- Keepa MCP：`https://keepa.com/api-docs/mcp.html`
- Helium 10 MCP：`https://mcp.helium10.com/mcp`；GitHub `https://github.com/helium10/Helium10-MCP`；帮助中心 `https://kb.helium10.com/hc/en-us/articles/51580564409883-Getting-Started-with-Helium-10-MCP`
- Meta MCP 总览：`https://developers.facebook.com/documentation/mcp`
- Meta Ads MCP：`https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-overview`
- Meta Ads MCP 工具（创建/激活/广告库）：`https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-tools-ad-creation-and-management`
- Google Ads MCP：`https://github.com/googleads/google-ads-mcp`；文档 `https://developers.google.com/google-ads/api/docs/developer-toolkit/mcp-server`
- TikTok for Business MCP：`https://business-api.tiktok.com/portal/docs/tiktok-ads-mcp-server/v1.3`
- Google Analytics MCP：`https://github.com/googleanalytics/google-analytics-mcp`；`https://developers.google.com/analytics/devguides/MCP`
- Google Merchant Center MCP（Alpha）：`https://developers.google.com/merchant/api/guides/agentic-tools/merchant-data-mcp`
- Shopify Dev MCP：`https://www.npmjs.com/package/@shopify/dev-mcp`
- Shopify AI Toolkit：`https://shopify.dev/docs/api/ai-toolkit`
- Shopify MCP（Early Access）：`https://shopify.dev/docs/api/shopify-mcp`
- Shopify Agentic commerce / Shop MCP：`https://shopify.dev/docs/agents`
- Shopify Storefront Catalog MCP：`https://shopify.dev/docs/agents/catalog/storefront-catalog`
- Shopify Storefront MCP 迁移说明：`https://shopify.dev/docs/apps/build/storefront-mcp`
- Klaviyo MCP：`https://developers.klaviyo.com/en/docs/klaviyo_mcp_server`
- Stripe MCP：`https://docs.stripe.com/mcp`
- Firecrawl MCP：`https://github.com/firecrawl/firecrawl-mcp-server`
- Apify MCP：`https://github.com/apify/apify-mcp-server`
- DataForSEO MCP：`https://dataforseo.com/model-context-protocol`
- Ahrefs MCP：`https://ahrefs.com/seo-mcp`
- Semrush MCP：`https://developer.semrush.com/api/v3/introduction/semrush-mcp/`
- ComfyUI MCP：`https://github.com/Comfy-Org/comfy-mcp`

**第三方/社区项目（需自行复核维护状态与风险）**

- Proxy / facebook-ads-library-mcp：`https://github.com/proxy-intell/facebook-ads-library-mcp`
- ScrapeAdLibrary MCP：`https://github.com/scrapeadlibrary/mcp-server`
- facebook-ad-library-mcp-cli：`https://github.com/thenavidm/facebook-ad-library-mcp-cli`
- AdRadar MCP：`https://github.com/Egggy1998/meta-ad-library-mcp`
- Pipeboard Meta Ads MCP：`https://github.com/pipeboard-co/meta-ads-mcp`
- GeLi2001/shopify-mcp：`https://github.com/GeLi2001/shopify-mcp`
- acoderacom/shopify-admin-mcp：`https://github.com/acoderacom/shopify-admin-mcp`
- colbymchenry/shopify-graphql-admin-mcp：`https://github.com/colbymchenry/shopify-graphql-admin-mcp`
- untitled-developers/shopify-mcp：`https://github.com/untitled-developers/shopify-mcp`
- aserper/shopify-mcp：`https://github.com/aserper/shopify-mcp`
- benwmerritt/shopify-mcp：`https://github.com/benwmerritt/shopify-mcp`
- AdsMCP TikTok（本地只读）：`https://github.com/AdsMCP/tiktok-ads-mcp-server`
- get-mcp-ads TikTok：`https://github.com/get-mcp-ads/tiktok-ads-mcp-server`
- AI-Shopping-Feeds TikTok：`https://github.com/AI-Shopping-Feeds/tiktok-ads-mcp`
- Playwright MCP：`https://github.com/microsoft/playwright-mcp`

> 备注：以上第三方项目的 Star/活跃度/版本会变化；引入前需做许可证、维护状态、安全审计（尤其会写店铺/广告账户的工具）与供应链评估。
