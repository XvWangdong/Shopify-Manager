# Shopify 独立站 ERP · MCP 服务 Tools 清单与功能说明

> 位置：`spec/mcp-tools-inventory.md`
> 依据：`spec/mcp-services-research.md`（2026-12-28 调研）
> 说明：
> 1. 工具名以官方文档当前写法为准；部分 MCP 的工具集**随账号权限、套餐、客户端、是否开启写工具、灰度策略动态变化**，接入时最终以 `tools/list` 为准。
> 2. 官方未公开完整工具清单 / 仅提供动态能力（如 Shopify MCP Early Access、Keepa 官方 MCP、DataForSEO、Ahrefs、Semrush、Pipeboard、Proxy 等）的，本文列出可确认的类别/代表工具并注明。
> 3. 超大规模托管服务（TikTok for Business 约 400、Klaviyo 300+、Helium 10 186、Meta Ads 90+）按官方文档可枚举工具尽量完整列出；若不同页面数量不一致，以官方 `tools/list` 为准。

---

## 0. 总览

| # | MCP 服务 | 工具数量（公开文档口径） | 清单完整度 | 备注 |
|---:|---|---:|---|---|
| 1 | 卖家精灵 MCP | 28 | 完整 | 官方接口说明列 28 个；营销页另有 40+/45 说法 |
| 2 | Keepa MCP | 27 | 部分（官方未逐个公开名称） | 官方称 27 个工具/8 组；按能力组列出 |
| 3 | Helium 10 MCP | 186 | 完整 | 官方帮助中心列 30 组 186 工具 |
| 4 | Jungle Scout MCP | 未公开 | 仅类别 | Cobalt 数据，Demo/CSM 开通 |
| 5 | Meta Ads MCP（官方） | 约 90+（2026-12 文档约 94；实连随账号变化） | 较完整 | 7 大类别，写工具创建默认 paused |
| 6 | Pipeboard Meta Ads / All Ads MCP | Meta 130+；All Ads 700+ | 动态/未全列 | 第三方托管，工具按连接平台动态加载 |
| 7 | Google Ads MCP（官方） | 9 | 完整 | 查询/资产/标签/否定词；无 Campaign 创建 |
| 8 | TikTok for Business MCP（官方） | 约 400 | 部分（官方页面动态、按类别） | 页面持续更新；下列出已确认类别与工具 |
| 9 | AdsMCP TikTok（本地只读） | 20 | 完整 | 20 个只读工具 |
| 10 | get-mcp-ads TikTok Ads MCP | 39 读 + 43 写 | 未逐一展开 | 写工具需 preview + confirm |
| 11 | AI-Shopping-Feeds TikTok Ads MCP | 65 | 未逐一展开 | dry-run/confirm/audit 保护 |
| 12 | Google Analytics 4 MCP（官方） | 13 | 完整 | 默认只读，写工具需 --allow-write |
| 13 | Google Merchant Center MCP（官方 Alpha） | 13 | 完整 | Alpha；只读+有限写 |
| 14 | Shopify Dev MCP（官方） | 5（现版）；旧版 2 | 完整 | 不碰店铺数据 |
| 15 | Shopify MCP（Early Access） | 动态（GraphQL Admin API + 常见任务） | 未公开固定清单 | Partner 申请；一次连接一个店铺 |
| 16 | Shop MCP / UCP 系列（官方） | 约 20+（Catalog/Cart/Checkout/Order/Customer Accounts） | 基本完整 | 面向买家侧购物，不是内部管理后台 |
| 17 | Shopify AI Toolkit | 非固定 MCP 工具（Skills + CLI） | — | 含 Dev MCP + `shopify store auth/execute` |
| 18 | GeLi2001/shopify-mcp | 31 | 完整 | 社区；含订单取消/退款等危险工具 |
| 19 | acoderacom/shopify-admin-mcp | 59 | 完整 | 社区；有只读模式/工具集/主题保护 |
| 20 | colbymchenry/shopify-graphql-admin-mcp | 29 | 完整 | 社区；live schema introspection |
| 21 | untitled-developers/shopify-mcp | 136 | 只有类别 | 社区；全量清单需看 README |
| 22 | aserper/shopify-mcp | 75 | 只有类别 | 社区；含 ShopifyQL 分析 |
| 23 | benwmerritt/shopify-mcp | 30+ | 部分 | 社区；OAuth + 只读模式 |
| 24 | Klaviyo MCP（官方） | 300+（官方页面列出约 380 条） | 较完整 | 按账号/Preview/Beta 动态加载 |
| 25 | Stripe MCP（官方） | 16 + 通用 API 读写工具 | 完整 | `stripe_api_read/write` 包装大量 Stripe API |
| 26 | ComfyUI MCP（Comfy-Org 官方） | 44 | 完整 | 本地 stdio；另有 Comfy Cloud MCP |
| 27 | Firecrawl MCP | 41（全量配置；keyless 3） | 较完整 | 部分工具按账号/配置注册 |
| 28 | Apify MCP | 约 50（官方文档表） | 完整（文档表） | 另可按 Actor 动态暴露 |
| 29 | Playwright MCP | 60+（按 --caps 开关） | 完整 | 浏览器自动化；含 vision/pdf/devtools 等可选能力 |
| 30 | Proxy / facebook-ads-library-mcp | 动态/未全公开 | 仅能力 | 托管版覆盖多广告库 |
| 31 | ScrapeAdLibrary MCP | 5 | 完整 | 第三方托管 |
| 32 | facebook-ad-library-mcp-cli | 9 | 完整 | 开源只读 |
| 33 | AdRadar MCP | 4 | 完整 | 第三方托管 |
| 34 | DataForSEO MCP | 动态（按 DataForSEO API 模块） | 未全列 | 工具由 API 端点动态映射 |
| 35 | Ahrefs MCP | 未公开完整清单 | 仅能力 | 付费套餐可用 |
| 36 | Semrush MCP | 未公开完整清单 | 仅能力 | SEO/Trends/Projects 只读 |

---

# 1. 选品与市场研究

## 1.1 卖家精灵 MCP（28 tools）

> 地址：`https://mcp.sellersprite.com/v2/mcp`；鉴权：`secret-key` 请求头。

### 商品（4）

| Tool | 功能 |
|---|---|
| `asin.detail` | 按 ASIN 批量查询商品基础资料（一次最多 20 个） |
| `asin.list` | 按关键词、类目、品牌、ASIN 集合等查找商品，并按价格/销量/评分/上架时间/卖家所在地/配送方式等条件筛选 |
| `asin.content.list` | 查询商品五点描述原文与商品图片链接 |
| `asin.related.list` | 查询亚马逊站内关联流量：经常一起购买、看了又看、相似商品对比、关联广告位等 |

### 销量与价格（4）

| Tool | 功能 |
|---|---|
| `asin.sales.trend` | 查询商品按月销量、销售额、价格、BSR、评分、评论数走势（父体与子体口径） |
| `asin.prediction.sales` | 查询商品最近 1–65 天逐日估算销量与 BSR，并给出区间合计与日均 |
| `bsr.prediction.sales` | 根据一级类目与大类 BSR 排名估算对应日销量与月销量 |
| `keepa.trend` | 查询商品逐日历史：价格、促销价、购物车价格与卖家、BSR、评分、评论数、卖家数、优惠券等 15 项指标 |

### 类目市场（8）

| Tool | 功能 |
|---|---|
| `category.search` | 按类目名或产品词查找类目，返回完整节点路径；也可列出子类目 |
| `category.stats.list` | 按市场规模、价格、竞争、新品、卖家结构等指标批量筛选/对比类目 |
| `category.report.detail` | 查询单个类目市场报告：规模、价格、评分、品牌/卖家集中度、新品表现、卖家所在地等；支持近 30 天快照或近 24 个月逐月 |
| `category.trend` | 查询类目内部结构：销量趋势、上架时间、评分/评论分布、价格带、卖家类型/所在地、A+/视频配置等 |
| `category.top.list` | 查询类目头部商品/品牌/卖家排名及其销量、销售额、份额 |
| `category.demand.trend` | 查询类目需求关键词池（最多 2000 个）及前 10 关键词近 24 个月搜索量走势 |
| `category.demand.report` | 查询亚马逊选品指南针口径类目数据：商品总数、搜索/点击趋势、热门关键词、浏览/销量趋势、退货率、搜索购买比 |
| `category.ai.feature.list` | 查询卖家精灵对类目商品的 AI 归纳标签：人群、场景、卖点及各自覆盖率/销量占比 |

### 关键词（9）

| Tool | 功能 |
|---|---|
| `keyword.batch.info` | 批量查询关键词当前搜索量、购买量、购买率、竞争商品数、PPC 竞价（一次最多 20 词） |
| `keyword.trend` | 查询单个关键词按月搜索量、购买量、购买率，及同比/环比/近 3 月增长率 |
| `keyword.related.list` | 基于种子词扩展相关关键词，返回搜索量、购买量、购买率、竞争度、PPC 竞价、相关度等并支持筛选排序 |
| `keyword.asin.list` | 根据 1–10 个 ASIN 查询竞品流量词，返回搜索量、流量占比、自然/广告排名、流量类型及命中的 ASIN |
| `asin.coreKeyword.trend` | 查询商品流量占比最高的核心词（默认 5、最多 10）及按月搜索量走势 |
| `keyword.aba.list` | 查询 ABA 搜索词排名、搜索量、点击/购买份额、点击前三商品；也可由 ASIN 反查 ABA 搜索词 |
| `keyword.aba.trend` | 查询关键词 ABA 排名、搜索量、点击前三/转化前三份额的历史走势（按周/月） |
| `keyword.conversion.analysis` | 分析关键词广告指标：点击、转化、购买、CTR、CVR、CPA、ACOS、建议竞价/预算；支持词组/广泛匹配 |
| `keyword.google.trend` | 查询关键词在 Google 搜索（WEB）或购物搜索（SHOPPING）的热度走势 |

### 评论（2）

| Tool | 功能 |
|---|---|
| `asin.review.list` | 查询商品评论标准版（一次最多 100 条），可按星级/是否带图视频筛选并按日期/星级/有用数排序 |
| `asin.review.list.extended` | 查询商品评论扩展版（一次最多 500 条），筛选/排序同标准版 |

### 广告（1）

| Tool | 功能 |
|---|---|
| `ads.insights.lookup` | 查询商品 SP 广告活动与广告组，以及各广告组按周/月是否出现、热度如何 |

## 1.2 Keepa MCP（27 tools，官方未逐个公开名称）

> 地址：`https://keepa.com/mcp`；认证：Keepa OAuth 或 `Authorization: Bearer <API_KEY>`。官方文档说明为 27 个工具/8 组；以下按官方能力组列出，具体工具名以连接后 `tools/list` 为准。

| 能力组 | 功能 | 对应典型操作 |
|---|---|---|
| Products & prices | 商品当前价格、Buy Box、销售排名、变体及 100+ 字段，跨站点对比 | 按 ASIN 查商品/批量查商品 |
| Price history & analysis | 价格变化历史、历史最低/最高/均价、Keepa 图表 | 价格/BSR/评论历史、图表渲染 |
| Offers, Buy Box & fees | 各卖家 Offer、Buy Box 归属、费用估算与利润参考 | Offers/Buy Box/费用 |
| Search & categories | 按关键词搜索商品、浏览类目树 | Amazon 商品搜索/类目查询 |
| Product Finder | 按 120+ 字段筛选全库商品（价格、销量、卖家、评分等） | Product Finder 数据库查询 |
| Deals | 最近 12 小时价格变化过滤、Lightning Deals | 浏览 Deals/Lightning Deals |
| Best sellers & sellers | Best Sellers 榜单、Top Sellers、Seller Finder、卖家档案与店铺 | 类目 Best Sellers/卖家信息 |
| Price alerts | 用自然语言添加/查看/删除价格提醒 | 价格追踪/通知管理 |

## 1.3 Helium 10 MCP（186 tools）

> 地址：`https://mcp.helium10.com/mcp`；OAuth 2.1 + PKCE + DCR；Diamond 及以上；1000 次/月（主账号与子账号共享）。

### 关键词研究与扩展（8）

| Tool | 功能 |
|---|---|
| `get_keywords_by_keyword` | 将种子词扩展为长尾词，返回搜索量、CPC、IQ、CPR、标题密度、ABA 数据 |
| `get_keywords_by_asin` | 反查 ASIN 自然/广告/推荐流量关键词 |
| `compare_asin_keywords` | 对比 2–3 个竞品 ASIN 的关键词重叠、差距与机会 |
| `analyze_keywords` | 批量评分并丰富最多 200 个关键词指标 |
| `find_keywords_with_multi_source` | 从多来源构建去重关键词库（最多 300 行）并给优先级评分 |
| `get_keywords_search_volume_history` | 跟踪关键词搜索量历史变化 |
| `search_amazon_keywords` | 搜索 Amazon 关键词数据库，批量发现关键词机会 |
| `analyze_walmart_keywords` | 扩展 Walmart 关键词并返回 Walmart 搜索趋势评分 |

### 商品研究与选品（10）

| Tool | 功能 |
|---|---|
| `search_products` | 按类目、价格、BSR、评论数、收入、利润率搜索活跃 Amazon 商品 |
| `search_inactive_products` | 搜索不活跃/已下架商品，分析市场失败案例 |
| `search_niche_by_keyword` | 发现关键词背后的细分市场（规模、竞争、均价、评论密度） |
| `search_competitors_by_asin` | 在同类别/价格/评论区间寻找 ASIN 直接竞品 |
| `list_my_products` | 按品牌、名称、ASIN、SKU 查询自有商品 |
| `get_listing_details` | 获取 ASIN 完整 Listing：标题、五点、描述、A+、图片、价格、评论、BSR、FBA 状态 |
| `get_listing_score` | 获取 Listing 质量审计分数与详细反馈 |
| `compare_listings` | 并排对比 2–3 个竞品 ASIN 的内容差距与关键词覆盖 |
| `search_product_targets_by_asin` | 寻找适合 SP 广告商品定向的 ASIN |
| `get_product_live_status` | 获取 ASIN 实时快照：价格、FBA 费、Buy Box、库存、评论数、BSR |

### Listing Builder 与内容生成（7）

| Tool | 功能 |
|---|---|
| `generate_listing` | 基于关键词库生成完整 Amazon Listing（标题/五点/描述/A+/后台关键词） |
| `rewrite_listing_section` | 重写 Listing 某一部分，保持关键词优化与合规 |
| `retrieve_listing_by_asin` | 获取当前 Amazon 目录 Listing 的图片、内容与元数据 |
| `analyze_product_images` | 分析商品图片，提取颜色、材质、尺寸、用途、品牌元素等属性 |
| `request_image_upload_url` | 申请预签名上传凭证，上传本地图片到 Helium 10 |
| `sync_listing_to_amazon` | **危险**：将 Listing 内容（标题/五点/描述/A+）推送回 Amazon 卖家账户 |
| `get_keyword_performance_with_competitors` | 基于竞品分析评估关键词集写入 Listing 的程度 |

### 排名跟踪与关键词监控（4）

| Tool | 功能 |
|---|---|
| `get_keywords_rank_history` | 拉取已跟踪关键词的排名历史、变化与趋势（Amazon/Walmart US） |
| `get_keywords_new_suggestion` | 基于当前 Keyword Tracker 列表给出新关键词建议 |
| `list_tracked_keywords` | 列出 ASIN/品牌跟踪的关键词及当前排名、BSR、搜索量、匹配类型、页码 |
| `list_tracked_competitor_keywords` | 列出竞品跟踪关键词及当前排名 |

### P&L：Amazon（8）

| Tool | 功能 |
|---|---|
| `get_account_profit_and_loss_summary` | Amazon 账户整体 P&L 摘要 |
| `get_account_profit_and_loss_summary_series` | Amazon 账户 P&L 趋势序列 |
| `get_account_profit_and_loss_breakdown` | Amazon 账户 P&L 明细拆分 |
| `get_account_profit_and_loss_breakdown_series` | Amazon 账户 P&L 明细趋势 |
| `get_product_profit_and_loss_summary` | 单个 Amazon 商品 P&L 摘要 |
| `get_product_profit_and_loss_summary_series` | 单个 Amazon 商品 P&L 趋势 |
| `get_product_profit_and_loss_breakdown` | 单个 Amazon 商品 P&L 明细 |
| `get_product_profit_and_loss_breakdown_series` | 单个 Amazon 商品 P&L 明细趋势 |

### P&L：Walmart（8）

| Tool | 功能 |
|---|---|
| `get_wmt_account_profit_and_loss_summary` | Walmart 账户 P&L 摘要 |
| `get_wmt_account_profit_and_loss_summary_series` | Walmart 账户 P&L 趋势 |
| `get_wmt_account_profit_and_loss_breakdown` | Walmart 账户 P&L 明细 |
| `get_wmt_account_profit_and_loss_breakdown_series` | Walmart 账户 P&L 明细趋势 |
| `get_wmt_product_profit_and_loss_summary` | Walmart 商品 P&L 摘要 |
| `get_wmt_product_profit_and_loss_summary_series` | Walmart 商品 P&L 趋势 |
| `get_wmt_product_profit_and_loss_breakdown` | Walmart 商品 P&L 明细 |
| `get_wmt_product_profit_and_loss_breakdown_series` | Walmart 商品 P&L 明细趋势 |

### P&L：TikTok Shop（8）

| Tool | 功能 |
|---|---|
| `get_tt_account_profit_and_loss_summary` | TikTok Shop 账户 P&L 摘要（US） |
| `get_tt_account_profit_and_loss_summary_series` | TikTok Shop 账户 P&L 趋势 |
| `get_tt_account_profit_and_loss_breakdown` | TikTok Shop 账户 P&L 明细 |
| `get_tt_account_profit_and_loss_breakdown_series` | TikTok Shop 账户 P&L 明细趋势 |
| `get_tt_product_profit_and_loss_summary` | TikTok Shop 商品 P&L 摘要 |
| `get_tt_product_profit_and_loss_summary_series` | TikTok Shop 商品 P&L 趋势 |
| `get_tt_product_profit_and_loss_breakdown` | TikTok Shop 商品 P&L 明细 |
| `get_tt_product_profit_and_loss_breakdown_series` | TikTok Shop 商品 P&L 明细趋势 |

### 库存管理：Amazon / Walmart / TikTok Shop（各 3，共 9）

| Tool | 功能 |
|---|---|
| `get_sales_velocity` | 任意商品销量速度（随时间） |
| `get_inventory_values` | Amazon 商品当前库存数量指标 |
| `get_fba_inventory_health_status` | FBA 库存健康：供应天数、IPI、冗余/滞留/老化库存 |
| `get_wmt_inventory_values` | Walmart 库存数量指标（按履约类型） |
| `get_wmt_sales_velocity` | Walmart 商品销量速度 |
| `get_my_wmt_seller_accounts` | 发现已连接的 Walmart 卖家账户 |
| `get_my_tt_seller_accounts` | 发现已连接的 TikTok Shop 卖家账户 |
| `get_tt_inventory_values` | TikTok Shop 库存数量指标（按履约类型） |
| `get_tt_sales_velocity` | TikTok Shop 商品销量速度 |

### 流量分析（2）

| Tool | 功能 |
|---|---|
| `get_amazon_seller_traffic` | 店铺级日流量序列（会话、PV、转化率） |
| `get_amazon_product_traffic` | 商品级日流量序列 |

### 搜索查询与品牌分析（3）

| Tool | 功能 |
|---|---|
| `get_search_query_performance` | 真实 Amazon 搜索词下 Listing 表现（曝光、点击、CTR、转化） |
| `search_amazon_brand_analytics` | 查询 Amazon Brand Analytics（需 Diamond + Brand Registry） |
| `get_brand_seller_profiles` | 发现并消歧已注册品牌的 Amazon 卖家账户 |

### 广告与活动管理（22）

| Tool | 功能 |
|---|---|
| `get_ads_query_platforms` | 查询第 1 步：列出可用广告平台与已连接 Profile |
| `get_ads_query_list` | 查询第 2 步：探索数据层级（账户/活动/广告组/关键词/指标） |
| `get_ads_query_schema` | 查询第 3 步：获取可用字段与筛选器 |
| `get_ads_query_materials` | 查询第 4 步：按筛选条件查找活动/广告组/关键词与定向 |
| `execute_ads_query` | 查询第 5 步：执行自定义过滤与聚合广告查询 |
| `get_ads_campaign_mgmt_platforms` | 广告管理第 1 步：列出可管理平台与 Profile |
| `get_ads_campaign_mgmt_schema` | 广告管理第 2 步：获取可执行动作、字段与约束 |
| `execute_ads_campaign_mgmt_actions` | 广告管理第 3 步：暂停/恢复/创建活动或调整出价 |
| `get_ads_rule_platforms` | 自动化规则第 1 步：列出可建规则的平台与 Profile |
| `get_ads_rule_schema` | 自动化规则第 2 步：支持 7 类规则（出价/预算/广告位/关键词收割/否定定向/分时调度/预算计划） |
| `manage_ads_rule` | 自动化规则第 3 步：用自然语言创建/编辑/管理 Amazon 规则（草稿优先、审批门禁） |
| `get_ads_suggestion_platforms` | 规则建议第 1 步：列出有规则建议的平台与 Profile |
| `get_ads_suggestion_schema` | 规则建议第 2 步：获取可用筛选与动作 |
| `list_ads_suggestions` | 规则建议第 3 步：查看 Bids/New Keywords/Negative Keywords/Budget/Placement 建议及依据 |
| `manage_ads_suggestions` | 规则建议第 4 步：批准/延后/忽略/恢复建议（确认前不生效） |
| `get_ads_changelog_platforms` | 变更历史第 1 步：列出可查询广告平台 |
| `get_ads_changelog_schema` | 变更历史第 2 步：获取变更日志查询 schema |
| `execute_ads_changelog_query` | 变更历史第 3 步：查询出价/预算/关键词/活动状态变更（旧值/新值/操作人/时间） |
| `get_ads_tags_schema` | 活动标签第 1 步：获取活动标签查询/筛选 schema |
| `list_ads_tags` | 活动标签第 2 步：列出 Profile 上的标签及各标签下活动 |
| `get_ads_tag` | 读取单个标签的广告表现（花费、销售额、ACoS） |
| `get_ads_tags_for_entities` | 查看特定活动已打标签，或查找无标签活动 |

### 卖家账户健康与监控（9）

| Tool | 功能 |
|---|---|
| `get_seller_account_health` | 账户健康：账户状态、反馈评分、封号风险 |
| `search_alert_events` | 查询 Listing 变更告警：价格、评论数、排名、Buy Box 变化 |
| `get_monitoring_status` | 获取账户监控配置状态 |
| `search_b2b_offer_change_notifications` | 查询 B2B Any Offer Changed 通知事件 |
| `search_fee_promotion_notifications` | 查询费用与促销通知事件 |
| `get_asin_price_history` | 任意 ASIN 价格历史 |
| `get_asin_bsr_history` | 任意 ASIN BSR 历史 |
| `get_asin_reviews_history` | 任意 ASIN 评论数历史 |
| `get_change_rollup` | 近 24 小时/7 天账户级变化汇总 |

### 评论分析与客户洞察（3）

| Tool | 功能 |
|---|---|
| `get_asin_review_analysis` | ASIN 评论洞察：评分分布、情感、关键词抽取、投诉主题 |
| `get_category_review_analysis` | 类目/细分市场评论洞察 |
| `search_browse_nodes` | 搜索 Amazon 类目 browse nodes 层级 |

### Buy Box 与卖家声誉（3）

| Tool | 功能 |
|---|---|
| `get_buybox_summary` | 所有监控 ASIN 的当前 Buy Box 状态 |
| `search_buybox_history` | 任意 ASIN 某日期范围的 Buy Box 归属历史 |
| `get_seller_feedback` | 品牌/卖家反馈评分及近期负面反馈摘要 |

### FBA 优化（1）

| Tool | 功能 |
|---|---|
| `get_size_tier_suggestions` | FBA 尺寸分档建议，用于降低费用 |

### 成本配置：Amazon（9）

| Tool | 功能 |
|---|---|
| `list_amazon_cogs` | 列出所有 COGS 记录 |
| `create_amazon_cogs` | 创建 COGS 配置 |
| `edit_amazon_cogs` | 更新 COGS 条目 |
| `delete_amazon_cogs` | 批量删除 COGS 记录（最多 100） |
| `list_amazon_indirect_cost_settings` | 列出间接成本设置 |
| `create_amazon_indirect_cost` | 创建间接成本设置 |
| `edit_amazon_indirect_cost` | 更新间接成本设置 |
| `delete_amazon_indirect_costs` | 批量删除间接成本设置 |
| `list_amazon_indirect_costs` | 列出展开后的间接成本 |

### 成本配置：Walmart（8）

| Tool | 功能 |
|---|---|
| `list_wmt_cogs` | 列出 Walmart COGS 记录 |
| `edit_wmt_cogs` | 更新 Walmart COGS |
| `delete_wmt_cogs` | 批量删除 Walmart COGS |
| `list_wmt_indirect_cost_settings` | 列出 Walmart 间接成本设置 |
| `list_wmt_indirect_costs` | 列出展开后的 Walmart 间接成本 |
| `create_wmt_indirect_cost` | 创建 Walmart 间接成本设置 |
| `edit_wmt_indirect_cost` | 更新 Walmart 间接成本设置 |
| `delete_wmt_indirect_costs` | 批量删除 Walmart 间接成本设置 |

### 成本配置：TikTok Shop（8）

| Tool | 功能 |
|---|---|
| `list_tt_cogs` | 列出 TikTok Shop COGS 记录 |
| `edit_tt_cogs` | 更新 TikTok Shop COGS |
| `delete_tt_cogs` | 批量删除 TikTok Shop COGS |
| `list_tt_indirect_cost_settings` | 列出 TikTok Shop 间接成本设置 |
| `list_tt_indirect_costs` | 列出展开后的 TikTok Shop 间接成本 |
| `create_tt_indirect_cost` | 创建 TikTok Shop 间接成本设置 |
| `edit_tt_indirect_cost` | 更新 TikTok Shop 间接成本设置 |
| `delete_tt_indirect_costs` | 批量删除 TikTok Shop 间接成本设置 |

### 账户管理与用户信息（3）

| Tool | 功能 |
|---|---|
| `get_current_user_info` | 当前用户信息与账户权限 |
| `get_mcp_usage_info` | 当月 MCP 使用情况 |
| `get_my_amazon_seller_accounts` | 列出已关联的 Amazon 卖家账户 |

### 高级关键词与竞品（2）

| Tool | 功能 |
|---|---|
| `get_top_keywords` | 获取指定 Listing 的 top 关键词 |
| `check_asin_keyword_index` | 检查 ASIN 是否被指定关键词收录 |

### 关键词趋势（1）

| Tool | 功能 |
|---|---|
| `get_google_trends_history` | 查询关键词 Google Trends 搜索热度历史 |

### TikTok 研究与选品（4）

| Tool | 功能 |
|---|---|
| `search_tiktok_products` | 按关键词、品牌、类目、价格、评分、运费、上架时间、销量、GMV 搜索 TikTok Shop 商品 |
| `search_tiktok_influencers` | 按关键词、类目、粉丝数、互动率搜索 TikTok 达人（含 Est. Post Rate、PPS） |
| `get_tiktok_product_influencers` | 按商品 ID 列出推广该商品的达人及 Est. Post Rate、PPS |
| `search_tiktok_hot_videos` | 按关键词、类目、时间窗搜索热门 TikTok Shop 视频 |

### TikTok Shop 商品管理（3）

| Tool | 功能 |
|---|---|
| `list_my_tiktok_products` | 列出自有 TikTok Shop 商品（含缺货），返回 SKU、价格、库存、状态，支持按标题筛选（每页 20 条） |
| `create_my_tiktok_product` | 创建新商品并提交 TikTok 审核（每商品最多 50 SKU；图片/资质需先 `request_image_upload_url`） |
| `update_my_tiktok_product` | 编辑 SKU 价格/库存或标题/描述/图片/属性/品牌/包装/资质；仅传需修改字段 |

### Keyword Tracker 管理（11）

| Tool | 功能 |
|---|---|
| `list_tracked_products` | 列出 Keyword Tracker 中跟踪的商品 |
| `add_untracked_product_keywords` | 向 Keyword Tracker 添加关键词 |
| `delete_tracked_keywords` | 删除指定跟踪关键词 |
| `delete_tracked_product` | 删除整个跟踪商品 |
| `add_keyword_competitors` | 为关键词添加竞品 ASIN 跟踪 |
| `remove_keyword_competitors` | 移除关键词竞品跟踪 |
| `link_keyword_tag` | 给跟踪关键词附加标签 |
| `unlink_keyword_tag` | 移除跟踪关键词标签 |
| `add_keyword_note` | 给跟踪关键词添加备注 |
| `update_keyword_note` | 更新关键词备注 |
| `remove_keyword_note` | 删除关键词备注 |

### My List：关键词与收藏商品（11）

| Tool | 功能 |
|---|---|
| `list_keyword_folders` | 浏览 My List 关键词文件夹 |
| `list_folder_keywords` | 列出文件夹内关键词 |
| `create_keyword_folder` | 创建关键词文件夹 |
| `rename_keyword_folder` | 重命名关键词文件夹 |
| `delete_keyword_folder` | 删除文件夹及其全部关键词 |
| `add_keywords_to_folder` | 向文件夹添加关键词 |
| `delete_keywords_from_folder` | 从文件夹移除关键词 |
| `move_keywords_between_folders` | 在文件夹间移动关键词 |
| `list_saved_products` | 列出 My List 收藏商品 |
| `add_saved_product` | 添加收藏商品 |
| `delete_saved_product` | 移除收藏商品 |

### Amazon 达人发现与管理（10）

| Tool | 功能 |
|---|---|
| `search_amazon_influencers` | 按领域、粉丝数、互动指标、内容类型搜索达人 |
| `get_amazon_influencer_profile` | 获取单个达人详细档案 |
| `search_amazon_influencer_videos` | 查询某达人视频 |
| `list_amazon_influencer_folders` | 浏览达人 Finder 的文件夹 |
| `list_amazon_influencers_in_folder` | 列出文件夹内存档达人 |
| `add_amazon_influencers_to_folder` | 将达人加入文件夹 |
| `remove_amazon_influencers_from_folder` | 从文件夹移除达人 |
| `create_amazon_influencer_folder` | 创建达人文件夹 |
| `rename_amazon_influencer_folder` | 重命名达人文件夹 |
| `delete_amazon_influencer_folders` | 删除达人文件夹 |

### Follow-Up 邮件自动化（6）

| Tool | 功能 |
|---|---|
| `get_followup_account_status` | Follow-Up 配置与发送额度 |
| `list_followup_automations` | 列出所有 Follow-Up 自动化 |
| `get_followup_automation` | 获取单个自动化完整配置 |
| `get_followup_automation_performance` | 获取单个自动化性能时序数据 |
| `get_followup_email_stats` | 获取自定义邮件自动化时序统计 |
| `get_followup_review_request_stats` | 获取 Amazon Request-a-Review 自动化统计 |

### Market Tracker 与类目研究（5）

| Tool | 功能 |
|---|---|
| `list_user_markets` | 列出 Market Tracker 360 市场（需 MT360 插件） |
| `get_market_overall` | 获取市场整体历史序列 |
| `get_market_statistics` | 获取市场概览统计 |
| `get_market_leaderboard` | 获取市场排名榜单 |
| `get_market_products` | 获取市场当前商品行数据 |

> 合计 30 组 186 个工具（与官方帮助中心"Complete Tool Reference"一致）。注意 Helium 10 工具数量/名称可能随版本更新；`sync_listing_to_amazon`、`execute_ads_campaign_mgmt_actions`、`manage_ads_rule`、`manage_ads_suggestions`、TikTok 商品写入等属于写操作，接入需做风险分级/白名单/审批。

---

# 2. 广告投放、数据与复盘

## 2.1 Meta Ads MCP（官方，约 90+ tools）

> 地址：`https://mcp.facebook.com/ads`；认证：OAuth / User Token / System User Token（System User 仅支持 Employee 角色）；权限至少 `ads_mcp_management` + `ads_read` 或 `ads_management`，额外权限会解锁更多工具。工具数量随 Meta 灰度与授权动态变化（2026-12 官方文档约 94 个，历史上曾为 29/82/91 等）。写工具创建实体默认 paused，但 `ads_activate_entity` 会真正开启投放，必须禁止自动调用。

### Comprehensive reporting（7）

| Tool | 功能 |
|---|---|
| `ads_get_ad_entities` | 获取 Campaign/AdSet/Ad 及表现指标（花费、曝光、CTR、CPC、CPM、转化），支持筛选、拆分、排序、日期范围；也是主要报表工具 |
| `ads_get_opportunity_score` | 返回广告账户优化分（0–100）及可执行改进建议 |
| `ads_insights_advertiser_context` | 汇总业务背景与营销漏斗，辅助选择优化目标 |
| `ads_insights_anomaly_signal` | 检测广告表现异常波动/偏离（只提示调查方向，非定论） |
| `ads_insights_auction_ranking_benchmarks` | 查看竞价排名表现与出价/广告质量改进点 |
| `ads_insights_industry_benchmark` | 与相似广告主基准对比 AdSet 表现 |
| `ads_insights_performance_trend` | 跟踪 CPC、CPM、单次结果成本、ROAS、CTR、CVR 等指标随时间变化 |

### Ad creation and management

**账户与主页发现（5）**

| Tool | 功能 |
|---|---|
| `ads_get_ad_accounts` | 列出用户可访问的广告账户（名称、状态、币种、时区） |
| `ads_get_ad_account_pages` | 列出某广告账户用过的 Facebook 主页 |
| `ads_get_pages_for_business` | 列出 Business 拥有的 Facebook 主页 |
| `ads_get_user_pages` | 列出用户可投放的全部 Facebook 主页（跨 Business） |
| `ads_get_field_context` | 查广告字段元数据（类型、可筛选性、枚举值、支持实体层级） |

**Campaign / AdSet / Ad 生命周期（5）**

| Tool | 功能 |
|---|---|
| `ads_create_campaign` | 创建新广告系列（paused） |
| `ads_create_ad_set` | 在 Campaign 下创建 AdSet（定向、预算、优化目标；paused） |
| `ads_create_ad` | 在 AdSet 下用 Creative 创建广告（paused） |
| `ads_update_entity` | 更新现有 Campaign/AdSet/Ad 字段 |
| `ads_activate_entity` | 将 paused 的 Campaign/AdSet/Ad 改为 active —— **会开始花钱，R3 禁止自动** |

**Creative 与媒体（6）**

| Tool | 功能 |
|---|---|
| `ads_create_creative` | 创建单图链接广告 Creative；也支持版位定制/多素材优化（图片/视频，有限开放）；可用于 Partnership Ad Creative |
| `ads_get_creatives` | 列出广告账户中的 Creative |
| `ads_get_creative_ads` | 列出使用某 Creative 的广告 |
| `ads_get_ad_images` | 列出广告账户已上传图片 |
| `ads_get_ad_videos` | 列出广告账户已上传视频 |
| `ads_get_ad_preview` | 渲染某广告/Creative 在指定版位（Feed/Story/Reels 等）的预览 |

**查询与发现（2）**

| Tool | 功能 |
|---|---|
| `ads_get_ad_entities` | 搜索/获取 Campaign、AdSet、Ad（同报表工具） |
| `ads_library_search` | 搜索公开 Meta Ad Library，用于竞品广告与素材研究 |

**Instagram（3）**

| Tool | 功能 |
|---|---|
| `ads_get_ig_accounts` | 列出广告账户关联的 Instagram Business/Creator 账号 |
| `ads_get_ig_media` | 列出 IG 账号近期可推广的帖子/Reels/Story |
| `ads_boost_ig_post` | 将已有自然 Instagram 帖子转为推广广告（也用于 Partnership Ad） |

**Partnership Ads（5，部分与上面重名）**

| Tool | 功能 |
|---|---|
| `ads_boost_ig_post` | 用账户权限或 creator ad code 推广达人已有 Instagram 帖子 |
| `ads_create_creative` | 用新媒体创建 IG Partnership Ad Creative，或用 creator ad code/已有权限创建 FB Partnership Ad Creative |
| `ads_create_ad` | 用 Partnership Ad Creative 创建广告，或按 ID 复用合格 Facebook Partnership Ads 帖子 |
| `ads_ig_partnership_permission_manager` | 检查/申请 Instagram Partnership Ads 账户级权限（需广告主确认） |
| `ads_fb_partner_permission_manager` | 检查/申请 Facebook Partnership Ads 账户级权限（需广告主确认） |

**Custom audiences（7）**

| Tool | 功能 |
|---|---|
| `ads_get_ad_account_custom_audiences` | 列出广告账户 Custom Audiences（可按 subtype 筛选） |
| `ads_get_custom_audience` | 获取单个 Custom Audience 详情（规模、状态、subtype） |
| `ads_get_custom_audience_adsets` | 列出正在定向某 Custom Audience 的 AdSet |
| `ads_create_custom_audience` | 创建 Custom Audience（客户文件、网站、Lookalike、App、互动、线下转化） |
| `ads_update_custom_audience` | 更新 Custom Audience 名称、描述、规则或标签 |
| `ads_update_custom_audience_users` | 通过上传哈希个人数据添加/移除客户名单用户 |
| `ads_delete_custom_audience` | 删除 Custom Audience |

### Catalog creation and management

**Catalogs（7）**

| Tool | 功能 |
|---|---|
| `ads_catalog_create` | 创建商品目录，并可经 feed URL、inline items 或文件上传初始商品数据 |
| `ads_catalog_update_catalog` | 更新目录设置（如重命名） |
| `ads_catalog_list_catalogs` | 列出可访问目录/某 Business/AdAccount 的目录，或获取单个目录及计数 |
| `ads_catalog_list_dpa_eligible_catalogs` | 查找并排序可用于动态广告/Advantage+ 目录广告的目录，返回推荐目录（支持落地页/Pixel/Page/广告形式上下文与健康信号） |
| `ads_catalog_get_diagnostics` | 列出目录问题（错误、警告、机会），可能影响投放 |
| `ads_catalog_get_dynamic_ads_health` | 检查目录/商品集是否健康到可投放 Advantage+ 目录广告 |
| `ads_catalog_get_data_sources` | 列出目录的数据源（feed URL、上传、API 源） |

**Products（4）**

| Tool | 功能 |
|---|---|
| `ads_catalog_list_products` | 列出目录/商品集内商品、结构化筛选搜索或获取单个商品；`top_products` 返回 Product Views 排行 |
| `ads_catalog_product_create` | 在目录中创建商品 |
| `ads_catalog_update_product` | 更新商品字段与主图/附图/视频；媒体处理可异步完成 |
| `ads_catalog_delete_product` | 从目录删除商品（不可逆） |

**Product sets（5）**

| Tool | 功能 |
|---|---|
| `ads_catalog_get_suggested_filter` | 将自然语言选品（如“红色 50 美元以下有货连衣裙”）转为目录商品集过滤规则（只生成规则） |
| `ads_catalog_create_product_set` | 按过滤规则创建动态商品集 |
| `ads_catalog_update_product_set` | 更新商品集名称、规则或 retailer ID |
| `ads_catalog_list_product_sets` | 列出目录商品集、获取单个商品集或包含某商品的商品集 |
| `ads_catalog_product_set_delete` | 删除商品集及其过滤规则（不删除商品本身） |

**Video creation guidance（1）**

| Tool | 功能 |
|---|---|
| `ads_catalog_list_guidance` | 返回只读目录视频指南（`video_creation_genai` / `video_creation_pvc` 的 Markdown 内容），不生成上传媒体 |

**Product feeds（6）**

| Tool | 功能 |
|---|---|
| `ads_catalog_create_product_feed` | 在目录创建商品 Feed（可选定时 URL 拉取） |
| `ads_catalog_update_product_feed` | 更新 Feed 名称、币种默认值、解析选项或计划 |
| `ads_catalog_list_product_feeds` | 列出目录 Feed 或获取单个 Feed 配置、计划与状态 |
| `ads_catalog_create_product_feed_upload_session` | 为 Feed 创建新的分片上传会话 |
| `ads_catalog_get_product_feed_upload_sessions` | 列出 Feed 上传会话（状态与错误计数） |
| `ads_catalog_product_feed_delete` | 删除 Feed 与计划（其导入商品异步移除） |

**Feed rules（3）**

| Tool | 功能 |
|---|---|
| `ads_catalog_create_feed_rule` | 创建 Feed 补充规则，映射/转换某属性 |
| `ads_catalog_get_feed_rules` | 列出 Feed 已应用的补充规则 |
| `ads_catalog_product_feed_delete_rule` | 删除 Feed 转换规则（不影响 Feed 及商品） |

**Catalog media uploads（1）**

| Tool | 功能 |
|---|---|
| `ads_create_upload_url` | 根据文件名/MIME/大小创建短时上传 URL，返回上传头与过期时间；上传后得 completion token 供 `ads_catalog_update_product` 使用（图片≤30MiB，视频≤500MiB，无需广告账户） |

**Event sources（6）**

| Tool | 功能 |
|---|---|
| `ads_catalog_event_source_get` | 列出目录已连接的 Event Source（Pixel、App、线下转化数据集） |
| `ads_catalog_event_source_get_catalogs` | 获取某 Event Source 连接的目录 |
| `ads_catalog_event_source_get_health` | 报告目录 Event Source 匹配率与配置问题（含 28 天历史匹配率） |
| `ads_catalog_event_source_get_recommendations` | 为信号覆盖弱/缺失的目录推荐 Event Source |
| `ads_catalog_event_source_connect` | 将 Event Source 连接到目录，用于动态/Advantage+ 目录广告信号匹配 |
| `ads_catalog_event_source_disconnect` | 断开目录与 Event Source 的匹配 |

**Video templates（4，需 Commerce Manager Product Video Creator 权限）**

| Tool | 功能 |
|---|---|
| `ads_catalog_list_video_template_assets` | 列出目录媒体库或 Meta 精选库的背景/叠加层/音频素材 |
| `ads_catalog_create_video_template` | 按商品集构建视频模板（add_library_asset / add_uploaded_asset / apply_meta_template / preview / save） |
| `ads_catalog_list_video_templates` | 列出商品集已保存模板、版本、启用状态与生成进度，或查看 Meta 模板/预览 |
| `ads_catalog_delete_video_template` | 删除模板及其生成视频，或取消仍生成的模板（不可撤销） |

### Signals and datasets（13）

| Tool | 功能 |
|---|---|
| `ads_get_datasets` | 列出 Business/AdAccount 的 Dataset（Pixel 或 App） |
| `ads_get_dataset_details` | 获取 Dataset 元数据与配置（含 Conversions API 设置） |
| `ads_get_dataset_stats` | 报告 Dataset 在可配置窗口（≤28 天）内的事件量，可按设备/事件源拆分 |
| `ads_get_dataset_quality` | 报告 Event Match Quality（EMQ）、匹配键覆盖率与数据新鲜度（按 channel） |
| `ads_pixel_event_read` | 列出 Pixel 事件规则，或按 ID 获取单条 |
| `ads_pixel_event_create` | 创建 Pixel 事件规则（初始 inactive） |
| `ads_pixel_event_update` | 激活/停用已有事件规则 |
| `ads_pixel_event_delete` | 删除事件规则 |
| `ads_pixel_parameter_read` | 列出 Pixel 参数，或按 ID 获取单条 |
| `ads_pixel_parameter_create` | 创建参数提取器 |
| `ads_pixel_parameter_update` | 更新已有参数提取器 |
| `ads_pixel_parameter_delete` | 删除参数提取器 |
| `ads_get_customconversions` | 列出广告账户自定义转化 |

### Help and troubleshooting（2）

| Tool | 功能 |
|---|---|
| `ads_get_errors` | 返回 Campaign/AdSet/Ad/广告账户的投放阻断错误 |
| `ads_get_help_article` | 搜索 Meta Business Help Center 广告概念/政策/排障文章 |

### A/B tests and conversion lift studies（7）

| Tool | 功能 |
|---|---|
| `ads_experiment_list_tests` | 列出广告账户的 A/B 测试与 Lift 研究（可按实体/类型筛选） |
| `ads_experiment_check_eligibility` | 检查广告账户/实体是否具备 A/B 测试资格 |
| `ads_experiment_abtest_create_test` | 通过定义测试单元创建新 A/B 测试 |
| `ads_experiment_abtest_get_test` | 获取已有 A/B 测试详情、状态与结果 |
| `ads_experiment_abtest_update_test` | 编辑或取消已有 A/B 测试 |
| `ads_experiment_lift_create_test` | 在广告账户创建 Conversion Lift 研究 |
| `ads_experiment_lift_get_test` | 获取已有 Lift 研究详情、状态与结果 |

### Activity logs（1）

| Tool | 功能 |
|---|---|
| `ads_account_get_activity_logs` | 获取广告账户操作日志（可按对象、时间窗、事件类别、用户筛选），对应 Ads Manager 变更历史 |

## 2.2 Pipeboard Meta Ads / All Ads MCP（第三方，动态工具）

| 服务 | 工具规模 | 说明 |
|---|---|---|
| Pipeboard Meta Ads MCP | Meta 130+ 工具 | Campaign、AdSet、Ad、Creative（含动态创意测试）、图片上传、Insights、兴趣/行为/人口/地域定向、主页管理；远程托管 `https://meta-ads.mcp.pipeboard.co/` |
| Pipeboard All Ads MCP | 700+ 工具 | 一个连接覆盖 Meta、Google、TikTok、LinkedIn、Microsoft、Pinterest、Snap、Reddit、Amazon Ads、Amazon DSP、AppLovin；`https://ads.mcp.pipeboard.co/`；工具随已连接平台动态加载 |

> 非官方；完整工具清单未公开固定文档，接入时以该服务 `tools/list` 为准，并评估供应商锁定、数据合规与计费。

## 2.3 Google Ads MCP（官方，9 tools）

> `github.com/googleads/google-ads-mcp`；Python 3.11+；stdio 或 Streamable HTTP；ADC / OAuth。写操作带 Propose & Confirm。按当前公开工具清单**没有 Campaign/AdGroup/Ad 创建工具**。

| Tool（默认命名空间） | 类型 | 功能 |
|---|---|---|
| `search_search` | Read | 用 GAQL 查询 Google Ads 账户数据 |
| `metadata_get_resource_metadata` | Read | 获取 Google Ads API 资源（如 campaign）可查询/筛选/排序字段元数据 |
| `customers_list_accessible_customers` | Read | 列出当前认证用户可直接访问的客户 ID |
| `assets_create_asset` | Mutate | 创建 Google Ads 资产（TEXT/IMAGE/YOUTUBE_VIDEO/SITELINK/CALLOUT/STRUCTURED_SNIPPET 等） |
| `assets_upload_video_asset` | Mutate | 将本地视频上传到 YouTube 后台任务，供视频资产引用（本地 stdio） |
| `labels_manage_labels` | Mutate | 创建、更新、删除账户标签 |
| `labels_manage_label_associations` | Mutate | 创建/移除 CAMPAIGN/CUSTOMER/AD_GROUP/AD_GROUP_CRITERION 标签关联 |
| `criteria_manage_negative_keywords` | Mutate | 批量创建/移除否定关键词（EXACT/PHRASE/BROAD），支持冲突与 blast-radius 检查 |
| `criteria_manage_shared_negative_sets` | Mutate | 创建/重命名/删除否定关键词共享集，批量绑定/解绑 Campaign/账户级列表 |

**Resources（非工具但可被 Agent 读取）：** `resource://discovery-document`、`resource://metrics`、`resource://segments`、`resource://release-notes`。

## 2.4 TikTok for Business MCP（官方，约 400 tools）

> 端点：Progressive `https://business-api.tiktok.com/open_mcp/tt-ads-mcp-layer`；Flat `https://business-api.tiktok.com/open_mcp/tt-ads-mcp-flat`；OAuth + DCR + PKCE；授权 30 天；每个工具 6 QPS/用户。官方可用工具页约 400 个工具、持续更新；以下按官方页面可确认的类别列出现有工具（非官方完整快照）——接入时以 `tools/list` 为准。

### Ad（6）

| Tool | 功能 |
|---|---|
| `ad_audience_size_estimate` | 获取 Manual 广告预估受众规模 |
| `ad_create` | 用图片/视频/文案/CTA 创建 Manual 广告 |
| `ad_get` | 获取全部或筛选指定广告 |
| `ad_review_info_get` | 获取 Manual 广告审核信息 |
| `ad_status_update` | 启用、停用或删除一个/多个 Manual 广告 |
| `ad_update` | 更新 Manual 广告创意（CTA、名称、文案、图片、视频） |

### Ad Group（9）

| Tool | 功能 |
|---|---|
| `adgroup_appeal` | 对被拒 Manual 广告组申诉并请求复审 |
| `adgroup_budget_update` | 更新 Manual 广告组生命周期预算，或安排日预算/动态日预算变更 |
| `adgroup_get` | 获取全部或筛选广告组 |
| `adgroup_quota_get` | 获取活跃 Manual 广告组动态配额 |
| `adgroup_review_info_get` | 获取 Manual 广告组审核信息 |
| `adgroup_rf_create` | 创建 Reach & Frequency 广告组 |
| `adgroup_status_update` | 启用、停用或删除 Manual 广告组 |
| `adgroup_create` | 在现有 Manual Campaign 下创建 Manual 广告组 |
| `adgroup_update` | 更新 Manual 广告组 |

### Campaign（7）

| Tool | 功能 |
|---|---|
| `campaign_copy_task_check` | 查看异步 Manual Campaign 复制任务结果 |
| `campaign_copy_task_create` | 创建异步 Manual Campaign 复制任务 |
| `campaign_create` | 创建 Manual Campaign |
| `campaign_get` | 获取全部或筛选 Campaign |
| `campaign_quota_info_get` | 获取各广告网络 iOS 14 Dedicated Campaign 配额 |
| `campaign_status_update` | 启用、暂停或删除一个/多个 Manual Campaign |
| `campaign_update` | 更新已有 Manual Campaign |

### GMV Max（12）

| Tool | 功能 |
|---|---|
| `campaign_gmv_max_create` | 创建 GMV Max Campaign |
| `campaign_gmv_max_info_get` | 获取 GMV Max Campaign 详情 |
| `campaign_gmv_max_session_create` | 创建 Product GMV Max 的 max delivery / creative boost session |
| `campaign_gmv_max_session_delete` | 删除 Product GMV Max session |
| `campaign_gmv_max_session_get` | 获取指定 session 详情 |
| `campaign_gmv_max_session_list_get` | 列出 Product GMV Max 的活动 session |
| `campaign_gmv_max_session_update` | 更新 max delivery / creative boost session |
| `campaign_gmv_max_update` | 更新 GMV Max Campaign |
| `campaign_gmv_max_status_update` | 启用、停用或删除 GMV Max Campaign |
| `gmv_max_bid_recommend_get` | 获取 Product/LIVE GMV Max 推荐 ROI 目标与日预算 |
| `gmv_max_campaign_get` | 获取广告账户内 GMV Max Campaign |
| `gmv_max_exclusive_authorization_create` | 授权某广告账户独占使用等 |

### Upgraded Smart+（25）

| Tool | 功能 |
|---|---|
| `smart_plus_ad_appeal` | 对被拒 Upgraded Smart+ 广告申诉复审 |
| `smart_plus_ad_create` | 创建 Upgraded Smart+ 广告 |
| `smart_plus_ad_get` | 获取 Upgraded Smart+ 广告 |
| `smart_plus_ad_creative_get` | 获取 Upgraded Smart+ 广告 Creative（手动与自动添加） |
| `smart_plus_creative_auto_select_get` | 获取现有 Upgraded Smart+ AdGroup 的推荐 Creative |
| `smart_plus_ad_material_status_update` | 启用/停用 Upgraded Smart+ 广告内 Creative |
| `smart_plus_ad_preview` | 预览 Upgraded Smart+ 广告（创建前或已有） |
| `smart_plus_ad_review_info_get` | 获取 Upgraded Smart+ 广告审核信息 |
| `smart_plus_ad_status_update` | 启用、暂停或删除 Upgraded Smart+ 广告 |
| `smart_plus_ad_update` | 更新 Upgraded Smart+ 广告 |
| `smart_plus_adgroup_budget_update` | 更新 Upgraded Smart+ AdGroup 预算 |
| `smart_plus_adgroup_create` | 创建 Upgraded Smart+ AdGroup |
| `smart_plus_adgroup_get` | 获取 Upgraded Smart+ AdGroup |
| `smart_plus_adgroup_status_update` | 启用、暂停或删除 Upgraded Smart+ AdGroup |
| `smart_plus_adgroup_update` | 更新 Upgraded Smart+ AdGroup |
| `smart_plus_campaign_quota_get` | 获取 Upgraded Smart+ Campaign 活跃配额 |
| `smart_plus_campaign_create` | 创建 Upgraded Smart+ Campaign |
| `smart_plus_campaign_get` | 获取 Upgraded Smart+ Campaign |
| `smart_plus_campaign_status_update` | 启用、暂停或删除 Upgraded Smart+ Campaign |
| `smart_plus_campaign_update` | 更新 Upgraded Smart+ Campaign |
| `smart_plus_campaign_copy_task_check` | 查看 Upgraded Smart+ Campaign 异步复制任务结果 |
| `smart_plus_campaign_copy_task_create` | 创建 Upgraded Smart+ Campaign 异步复制任务 |
| `smart_plus_material_review_info_get` | 获取 Upgraded Smart+ 广告 Creative 审核结果 |
| `smart_plus_material_report_breakdown_run` | 运行 Upgraded Smart+ Creative Breakdown 报告 |
| `smart_plus_material_report_overview_run` | 运行 Upgraded Smart+ Creative Overview 报告 |

### Split test（5）

| Tool | 功能 |
|---|---|
| `split_test_create` | 创建 split test |
| `split_test_end_get` | 结束 split test |
| `split_test_promote_run` | 推广已结束的 AdGroup 级 split test 赢家 |
| `split_test_result_get` | 获取已结束 split test 结果 |
| `split_test_update` | 更新 split test 开始/结束时间 |

### Audience（22）

| Tool | 功能 |
|---|---|
| `audience_insight_info_get` | 获取广告主潜在受众洞察 |
| `audience_insight_overlap_get` | 获取 1 个基准 Custom Audience 与最多 4 个对比受众的重叠详情 |
| `dmp_custom_audience_apply` | 将 Custom Audience 应用/断开于多个 AdGroup |
| `dmp_custom_audience_apply_log_get` | 获取 Custom Audience 最近应用日志 |
| `dmp_custom_audience_create` | 用已上传受众文件数据创建 Custom Audience |
| `dmp_custom_audience_delete` | 删除受众 |
| `dmp_custom_audience_get` | 获取指定受众详情、状态与修改历史 |
| `dmp_custom_audience_list_get` | 获取广告主全部受众（含自有与共享） |
| `dmp_custom_audience_lookalike_create` | 用同账户种子受众创建 Lookalike Audience |
| `dmp_custom_audience_lookalike_update` | 手动刷新一个/多个 Lookalike Audience |
| `dmp_custom_audience_rule_create` | 用规则包含/排除条件创建 Custom Audience |
| `dmp_custom_audience_share_get` | 将受众共享给同 Business Center 的广告账户 |
| `dmp_custom_audience_share_cancel` | 停止向某广告账户共享受众 |
| `dmp_custom_audience_share_log_get` | 获取受众共享日志（广告主 ID/名称） |
| `dmp_custom_audience_update` | 更新受众名称、受众文件等 |
| `dmp_saved_audience_create` | 为广告账户创建 Saved Audience |
| `dmp_saved_audience_delete` | 删除 Saved Audience |
| `dmp_saved_audience_list_get` | 获取 Saved Audience 详情 |
| `pangle_audience_package_get` | 获取 TikTok Ad Network 可用受众包 |
| `pangle_block_list_get` | 获取 TikTok Ad Network 账户屏蔽列表 |
| `pangle_block_list_update` | 更新 TikTok Ad Network 账户屏蔽列表 |
| `audience_segment_operate` | 创建或删除受众 segment |

### Creative（16）

| Tool | 功能 |
|---|---|
| `creative_ads_preview_create` | 为 Manual 广告或 Creative 创建预览链接 |
| `creative_asset_delete` | 删除广告账户 Creative 资产 |
| `creative_asset_share_get` | 将 Creative 资产共享给其他广告账户 |
| `creative_auto_message_create` | 在广告账户创建欢迎语 |
| `creative_auto_message_get` | 获取广告账户欢迎语库 |
| `creative_cta_recommend_get` | 获取广告创建/更新推荐 CTA |
| `creative_image_edit_get` | 编辑 Creative Library 已有图片（尺寸/裁剪） |
| `creative_portfolio_create` | 在广告账户创建 Creative Portfolio（资产或 end card） |
| `creative_portfolio_delete` | 删除 Creative Portfolio/end card |
| `creative_portfolio_get` | 按 ID 获取 Creative Portfolio/end card |
| `creative_portfolio_list_get` | 获取广告账户内 Creative Portfolio/end card |
| `creative_smart_text_get` | 生成 Smart Text 广告标题推荐 |
| `video_fix_task_create` | 创建 Smart Fix 任务，自动检测/修复视频问题 |
| `video_fix_task_get` | 获取视频 Smart Fix 任务状态与结果 |
| `creative_pre_review_task_create` | 创建广告素材预审任务（按 TikTok 广告规范评估） |
| `creative_pre_review_task_get` | 获取素材预审结果 |

### Files（images / videos / music）（4+）

| Tool | 功能 |
|---|---|
| `file_image_ad_info_get` | 获取广告账户 Creative Library 图片信息 |
| `file_image_ad_search` | 搜索广告账户 Creative Library 图片 |
| `file_video_ad_info_get` | 获取 Creative Library 视频信息 |
| `file_video_ad_search` | 搜索广告账户 Creative Library 视频 |
| `file_music_get` | 获取 Creative Library 音乐（见第三方目录；以实际注册为准） |

> TikTok 官方还有身份/页面/音乐/素材上传等 `file_*`、`identity_*`、`page_*` 工具，完整清单见官方 available tools 页面；写入类需审核/白名单。

### Reporting（8）

| Tool | 功能 |
|---|---|
| `creative_report_get` | 运行 Creative 资产基础报告 |
| `report_ad_benchmark_get` | 获取广告/广告组/Campaign 基准表现 |
| `report_integrated_get` | 运行非 GMV Max 广告同步综合报告 |
| `report_task_cancel` | 取消排队/处理中的异步报告任务 |
| `report_task_check` | 检查异步报告任务状态 |
| `report_task_create` | 创建非 GMV Max 广告异步报告任务 |
| `report_task_download` | 下载已完成异步报告结果 |
| `report_video_performance_get` | 获取广告秒级表现或视频 Video Insights 数据 |

### TikTok Shop / Terms / Tools / 非 API 工具

| 类别 | Tool / 功能 |
|---|---|
| TikTok Shop | `store_list_get`（获取广告账户下可用 TikTok Shop 列表）、`store_product_get`（获取 TikTok Shop 商品） |
| Terms | `term_check`（检查协议是否已签）、`term_confirm`（签 Lead Generation Ads 协议）、`term_get`（获取协议文本） |
| 标签/诊断/搜索工具 | `campaign_label_get`、`minis_get`、`search_region_get`、`tool_bid_recommend`、`tool_diagnosis_get`、`tool_search_diagnosis_health_get`、`tool_open_url_get`、`tool_search_keyword_idea_get`、`tool_search_keyword_recommend`、`tool_timezone_get`、`tool_url_validate`、`tool_vbo_status_check`、`tool_language_get`、`tool_os_version_get`、`tool_phone_region_code_get`、`tool_region_get`、`targeting_search`、`tiktok_inventory_filters_get`、`tiktok_inventory_filters_update`、`tool_action_category_get`、`tool_brand_safety_partner_authorize_status_get`、`tool_carrier_get`、`tool_content_exclusion_get`、`tool_content_exclusion_info_get`、`tool_contextual_tag_get`、`tool_contextual_tag_info_get`、`tool_device_model_get`、`tool_hashtag_get`、`tool_hashtag_recommend_search`、`tool_interest_category_get`、`tool_interest_keyword_get`、`tool_interest_keyword_recommend_search`、`tool_targeting_info_get`、`tool_targeting_list_get`、`tool_targeting_search`、`tool_targeting_category_recommend_get`、`report_bid_protection_detail_get`、`report_bid_protection_status_get`、`tool_available_attribution_source`、`tool_attribution_window` |
| 非标准端点工具 | `tiktok_ads_diagnosis_agent`（官方广告诊断 Agent / AOS） |
| Catalog（商品目录） | 官方页面还有 Catalog 相关工具（创建/查询目录、商品集、Feed 等，名称以 `catalog_*` 为主；具体随版本/区域变化） |

> 安全要点：`campaign_status_update`、`adgroup_status_update`、`ad_status_update`、`smart_plus_*_status_update`、`*_budget_update`、`ad_update` 等写工具可能直接开启投放或改预算；生产应只暴露读取 + 创建 paused，或全部走 R2/R3 审批。官方说明 2027-01-01 起部分旧 Manual Flow create/copy 端点迁移至 Upgraded Smart+ API。

## 2.5 TikTok 社区 / 自托管 MCP

### AdsMCP TikTok Ads（本地只读，20 tools）

| Tool | 功能 |
|---|---|
| `tiktok_ads_login` | 启动 TikTok Ads OAuth |
| `tiktok_ads_complete_auth` | 用授权码完成 OAuth |
| `tiktok_ads_auth_status` | 检查当前认证状态 |
| `tiktok_ads_switch_ad_account` | 切换广告主账户 |
| `tiktok_ads_get_campaigns` | 获取广告账户 Campaign |
| `tiktok_ads_get_campaign_details` | 获取单个 Campaign 详情 |
| `tiktok_ads_get_adgroups` | 获取某 Campaign 的 AdGroup |
| `tiktok_ads_get_adgroup_details` | 获取单个 AdGroup 详情 |
| `tiktok_ads_get_ads` | 按 Campaign/AdGroup/Ad ID/状态获取广告 |
| `tiktok_ads_get_ad_details` | 获取单个广告详情 |
| `tiktok_ads_get_campaign_performance` | 获取 Campaign 级指标 |
| `tiktok_ads_get_adgroup_performance` | 获取 AdGroup 级指标 |
| `tiktok_ads_get_ad_performance` | 获取广告级指标 |
| `tiktok_ads_get_audience_breakdown` | 按受众维度拆分 Campaign/AdGroup/Ad 表现 |
| `tiktok_ads_wasted_spend_audit` | 只读审计：筛选有点击/花费但无转化信号的浪费 |
| `tiktok_ads_get_custom_audiences` | 列出 Custom Audience |
| `tiktok_ads_get_advertiser_info` | 获取账户级广告主信息（币种、时区、状态、行业、国家、创建时间） |
| `tiktok_ads_get_location_info` | 解析 TikTok 定向 location ID |
| `tiktok_ads_get_pixel_list` | 列出广告账户 Pixel |
| `tiktok_ads_get_pixel_event_stats` | 获取某日期范围 Pixel 事件活动 |

### 其他 TikTok 社区 MCP（摘要）

| 服务 | 工具规模 | 说明 |
|---|---|---|
| `get-mcp-ads/tiktok-ads-mcp-server` | 39 只读 + 43 可选写（共 82） | 覆盖 Campaign/AdGroup/Ad/Creative/Audience/Pixel/Catalog/Spark Ads/诊断；写工具默认关闭，preview 后 `confirm: true` 才生效；占位文档未逐一展开每个工具 |
| `AI-Shopping-Feeds/tiktok-ads-mcp` | 65（前缀 `tiktok_ads_`） | 读 + 写；dry-run、确认词、预算/出价保护、审计日志、只读模式、工具分组、新建 Campaign/AdGroup 默认 paused；完整清单见仓库 `docs/tools.md` |
| `AdsMCP 托管版` | 300+（245 工具中 121 只读等口径随版本） | 远程托管；写工具在 Pro 且账户 owner 开启后可用；可 join Shopify 订单与 TikTok 花费看 ROAS |

## 2.6 Google Analytics 4 MCP（官方，13 tools）

> `github.com/googleanalytics/google-analytics-mcp`；默认只读；写工具需 `--allow-write` + `analytics.edit` 权限。

| Tool | 功能 |
|---|---|
| `get_account_summaries` | 获取用户可访问的 GA 账户与 Property 摘要 |
| `get_property_details` | 获取 Property 配置详情 |
| `list_google_ads_links` | 列出 Property 关联的 Google Ads 账户 |
| `list_property_annotations` | 列出 Property 报告注释 |
| `create_property_annotation` | 创建报告注释（写工具，需 enable-write） |
| `list_key_events` | 列出 Property 关键事件（原转化） |
| `create_custom_dimension` | 创建自定义维度（写工具） |
| `create_key_event` | 将事件标记为关键事件（写工具） |
| `run_report` | 运行标准 GA4 报告 |
| `run_funnel_report` | 运行漏斗探索报告 |
| `run_conversions_report` | 运行转化报告（广告成本、转化、ROAS、归因模型） |
| `get_custom_dimensions_and_metrics` | 获取 Property 自定义维度与指标元数据 |
| `run_realtime_report` | 运行实时报告 |

## 2.7 Google Merchant Center MCP（官方 Alpha，13 tools）

> `https://merchantapi.googleapis.com/mcp`；OAuth 或 Service Account；需 Google Cloud 项目与 `X-Goog-User-Project`；共享 Merchant API 配额。

| Tool | 功能 |
|---|---|
| `get_product_by_name` | 按精确 resource name 获取商品信息与状态/问题 |
| `list_products` | 列出/搜索多个商品并返回详细状态 |
| `report_search` | 查询报表：商品表现、状态、价格洞察、竞争可见性等 |
| `list_data_sources` | 列出可用数据源 |
| `get_data_source` | 获取指定数据源详情 |
| `create_data_source` | 创建新数据源（有限写） |
| `fetch_data_source` | 拉取并处理数据源关联文件 |
| `get_file_upload` | 获取最近文件上传状态 |
| `list_accounts` | 列出用户账户 |
| `list_account_issues` | 列出账户级问题 |
| `list_programs` | 列出 Program 参与状态/区域/未满足要求 |
| `list_aggregate_product_statuses` | 聚合商品问题，监控商品数据健康 |
| `get_automatic_improvements` | 获取自动改进设置（商品/图片/运费） |

## 2.8 Meta Ad Library 第三方 MCP

### ScrapeAdLibrary MCP（5 tools）

| Tool | 功能 |
|---|---|
| `search_ads` | 按关键词/广告主/国家/状态/媒体/平台/语言/日期搜索广告（每 10 条 1 credit） |
| `get_ad` | 获取单广告完整信息（文案、媒体、卡片、广告主、payer/beneficiary、EU/UK 透明度） |
| `get_page` | 获取广告主主页档案（类别、点赞、Instagram、活跃广告估计） |
| `get_page_ads` | 获取某广告主的广告 |
| `search_pages` | 搜索投放匹配关键词的广告主 |

### facebook-ad-library-mcp-cli（9 tools，只读）

| Tool | 功能 |
|---|---|
| `search_ads` | 关键词搜索或获取某 Page 全部广告 |
| `list_advertisers` | 将品牌名解析为 Page ID（按广告数量排序） |
| `get_ad` | 获取单广告完整 Creative 与文案变体 |
| `diff_advertiser` | 对比广告主新增/停止投放的广告 |
| `get_eu_transparency` | 获取 EU/政治广告花费、触达与人口统计 |
| `transcribe_ad` | 视频广告语音转文字（需 ScrapeCreators 后端） |
| `backend_status` | 查看当前后端与是否收费 |
| `view_ad_creative` | 查看广告实际图片 |
| `ad_library_url` | 将筛选条件转为可打开的人工可读 URL |

### AdRadar MCP（4 tools）

| Tool | 功能 |
|---|---|
| `ad_radar_spy` | 按关键词/国家搜索 Meta 广告库，返回活跃广告、投放天数、Hook、Angle、受众、CTA、价格、Winning Score |
| `ad_radar_google` | 查看某域名在 Google Ads Transparency Center 的广告、首末展示时间与投放天数 |
| `ad_radar_evaluate` | 投放前评估任意广告文案 |
| `ad_radar_balance` | 查看剩余 credits |

### Proxy / facebook-ads-library-mcp（托管动态）

> 托管 `https://mcp.useproxy.dev/mcp`；覆盖 Meta/Google/LinkedIn/TikTok(EU) 广告库、TikTok/Instagram 自然内容、竞品追踪与 research playbooks。工具清单未公开固定文档，按服务当前连接动态暴露；开源版 `proxy-intell/facebook-ads-library-mcp` 仅 Meta，依赖 ScrapeCreators credits + Gemini 视频分析。

---

# 3. Shopify 与独立站交易 / 运营 / 内容

## 3.1 Shopify Dev MCP（官方，5 tools）

> `npx -y @shopify/dev-mcp@latest`；本地 stdio，无鉴权；**不访问店铺**。

| Tool | 功能 |
|---|---|
| `learn_shopify_api` | 加载指定 Shopify API 面（Admin GraphQL、Storefront、Functions、Polaris、POS UI、Liquid 等）的当前指引并返回 conversation ID，通常是调用其他工具的第一步 |
| `search_docs_chunks` | 搜索 shopify.dev 文档与代码示例（支持 API/版本过滤与 conversationId） |
| `validate` | 用内置 schema/类型定义校验 GraphQL 操作或 UI 组件代码（JSX/TSX 或 web components）；partial Liquid 模式下也接受 Liquid 代码块 |
| `validate_theme` | 对本地主题目录中创建/修改文件运行 Theme Check（full 模式）；只读取传入路径下文件 |
| `feedback` | 向 Shopify 发送本轮文档/校验工具评分（可选遥测；会对外发送数据） |

> 旧版/兼容工具名：`search_dev_docs`、`introspect_admin_schema`（早期 DeepWiki 文档口径；当前 npm 版本以 5 个工具为准）。

## 3.2 Shopify Shop MCP / UCP 系列（官方，买家侧）

> `Shop MCP` 地址：`https://mcp.shop.com/`；UCP 端点：`https://{store}/api/ucp/mcp`。面向 AI 购物助手，不是内部 ERP 管理后台。

### Shop MCP（已知工具）

| Tool | 功能 |
|---|---|
| `search_catalog` | 搜索 Shopify Catalog 商品 |
| `lookup_catalog` | 按 ID 批量查找商品/变体 |
| `get_product` | 获取商品详情、选项与价格 |
| `search_locations` | 查找商户线下门店位置 |
| `lookup_locations` | 按 ID 批量查询门店位置 |
| `create_cart` | 创建购物车 |
| `get_cart` | 获取购物车当前状态 |
| `update_cart` | 更新购物车 |
| `cancel_cart` | 取消购物车 |
| `create_checkout` | 创建结账会话 |
| `get_checkout` | 获取结账会话 |
| `update_checkout` | 更新结账会话 |
| `complete_checkout` | 完成结账（仅批准客户端/特定支付权限；买家确认后） |
| `get_account` | 获取 Shop 账户信息（需登录；保存地址/支付方式/消费权限） |
| `search_orders` | 搜索买家 Shop 订单（需登录） |
| `create_spend_request` | 在非 Shopify 商户请求单次消费卡（需登录，买家在 Shop 批准） |
| `create_spend_permission` | 创建消费权限（需登录） |

> 另有一组 spend request 相关工具随能力开放，以 `tools/list` 为准。

### UCP 细分 MCP 工具

| 服务 | 工具 |
|---|---|
| Storefront Catalog MCP | `search_catalog`（搜索单店目录，支持 query/context/分页 ≤250）、`lookup_catalog`（按 ID 批量查 ≤10）、`get_product`（商品详情与变体选择）、`search_locations`、`lookup_locations` |
| Global Catalog MCP | 跨 Shopify 商户商品发现（Catalog 能力，ecosystem 级；工具同 Catalog 面） |
| Cart MCP | `create_cart`（创建含 line_items/context/attribution/buyer 的购物车）、`get_cart`、`update_cart`（PUT 全量替换）、`cancel_cart` |
| Checkout MCP | `create_checkout`、`get_checkout`、`update_checkout`、`complete_checkout` |
| Order MCP | `get_order`（按需获取订单最新状态；配合 UCP order webhooks） |
| Customer Accounts MCP | 面向已登录买家查询账户/订单（每店发现；工具随 Shopify 文档，未公开固定清单） |
| Ask MCP | `ask_business`（商户政策/FAQ 问答） |

### Shopify AI Toolkit（非固定 MCP 工具）

- 包含 **Shopify Dev MCP**（文档/schema/校验）+ **Shopify CLI** 的 `shopify store auth --store ... --scopes ...` 与 `shopify store execute --store ... --query '...'`（读取默认只读；mutation 必须显式 `--allow-mutations`）。
- Skills/插件：`shopify` 总技能、`shopify-admin`、`shopify-admin-execution`、`ucp` 等，属于 Agent 指导而非可枚举 MCP tool。

## 3.3 Shopify MCP（官方 Early Access，动态）

> `mcp.shopify.com`；Partner access by request；通过 GraphQL Admin API 读写已有店铺；直连端口只支持创建/设置新店；一次连接一个店铺；工具名/schema 可能变化。没有公开的固定工具清单，能力以"GraphQL Admin API queries/mutations + 常见任务"形式暴露：
> - 注册 Shopify 并创建店铺
> - 主题设置/自定义
> - 商品添加与管理
> - 读取/修改价格、集合、库存、折扣码、主题、订单、客户
> - 分析问答（具体取决于连接器/权限）
> - 限制：官方连接器不支持退款、取消/捕获订单、标记已付、退货、礼品卡及计划/支付/税务/域名设置（第三方说明，以实测为准）。

## 3.4 GeLi2001/shopify-mcp（社区，31 tools）

> npm `shopify-mcp`；本地 stdio；GraphQL Admin API 2026-01；Dev Dashboard client credentials 或 legacy `shpat_` token。**含取消/退款等危险工具，仅 dev/PoC**。

| 类别 | Tool（功能） |
|---|---|
| 商品（8） | `get-products`（列出/按标题/Shopify 查询搜索商品，分页排序）、`get-product-by-id`（商品详情含 SEO/选项/媒体/变体/集合/库存）、`create-product`（创建商品）、`update-product`（更新商品）、`delete-product`（删除商品）、`manage-product-options`（创建/更新/删除商品选项）、`manage-product-variants`（批量创建/更新变体）、`delete-product-variants`（删除变体） |
| 客户（7，README 标题写 8） | `get-customers`（搜索/分页/排序客户）、`get-customer-by-id`（客户详情）、`create-customer`（创建客户）、`update-customer`（更新客户与营销同意）、`delete-customer`（删除客户）、`customer-merge`（合并两个客户）、`manage-customer-address`（创建/更新/删除地址） |
| 订单（10） | `get-orders`（查询订单）、`get-order-by-id`（按订单名/数字 ID/GID 智能查询）、`update-order`（更新标签/备注/邮箱/电话/PO/属性/地址等）、`get-customer-orders`（客户订单）、`order-cancel`（取消订单，可选退款/回库/通知，**不可逆**）、`order-close-open`（关闭/重开订单）、`order-mark-as-paid`（标记已付）、`create-fulfillment`（创建履约/发货，带 tracking）、`refund-create`（全额/部分退款）、`create-draft-order`（创建草稿订单） |
| 草稿订单（1） | `complete-draft-order`（将草稿订单转为真实订单） |
| Metafield（3） | `get-metafields`（获取任意资源 metafields）、`set-metafields`（原子创建/更新最多 25 个）、`delete-metafields`（删除 metafields） |
| 库存（1） | `inventory-set-quantities`（按 location 设置 available/on_hand 绝对库存） |
| 标签（1） | `manage-tags`（对订单/商品/客户/草稿/文章等添加或移除标签） |

## 3.5 acoderacom/shopify-admin-mcp（社区，59+ tools）

> API 2026-10；原始 GraphQL + live schema introspection；支持 `--read-only`、`--toolsets`、`--disable-raw-graphql`、主题保护（默认拒绝写 live theme、`--disable-theme-writes`、`--lock-themes`）、上传目录限制、rate-limit 自动重试；Dev Dashboard client credentials / OAuth token 文件 / legacy token。

| 工具集 | Tool（功能） |
|---|---|
| 始终可用（3） | `shopify_graphql`（执行任意 Query/Mutation；只读模式仅 Query）、`shopify_schema_search`（按关键词搜 schema 类型/Query/Mutation）、`shopify_schema_details`（查看类型字段或操作参数） |
| products（7） | `products_list`（列/搜商品）、`product_get`（商品详情）、`product_create`（创建）、`product_update`（更新）、`product_delete`（删除）、`product_variants_create`（创建变体）、`product_variants_update`（更新变体） |
| collections（5） | `collections_list`、`collection_get`、`collection_create`、`collection_update`、`collection_delete` |
| publishing（3） | `publications_list`（列出销售渠道发布）、`publish`（发布）、`unpublish`（取消发布） |
| metafields（5） | `metafields_list`、`metafields_set`（upsert）、`metafield_delete`、`metafield_definitions_list`、`metafield_definition_create` |
| metaobjects（8） | `metaobject_definitions_list`、`metaobject_definition_create`、`metaobjects_list`、`metaobject_get`、`metaobject_create`、`metaobject_update`、`metaobject_upsert`、`metaobject_delete` |
| customers（3） | `customers_list`、`customer_get`、`customer_update` |
| orders（2） | `orders_list`、`order_get` |
| inventory（2） | `inventory_get_levels`（查各 location 库存）、`inventory_adjust`（按 `changeFromQuantity` 调整库存） |
| discounts（9） | `discounts_list`、`discount_get`、`discount_amount_off_create`、`discount_free_shipping_create`、`discount_bxgy_create`、`discount_activate`、`discount_deactivate`、`discount_delete`、`discount_codes_add` |
| files（3） | `files_list`、`file_upload`（本地目录或公开 URL）、`file_delete` |
| themes（7 + 可选 pull） | `themes_list`、`theme_files_list`、`theme_files_get`、`theme_files_upsert`（写文件）、`theme_files_delete`、`theme_duplicate`、`theme_delete`、`theme_files_pull`（需配置 `--theme-dir`，从主题拉文件到本地） |
| markets（5） | `markets_list`、`market_get`、`market_create`、`market_update`、`market_delete` |

## 3.6 colbymchenry/shopify-graphql-admin-mcp（社区，29 tools）

| 类别 | Tool（功能） |
|---|---|
| Core（3） | `shopify_graphql`（任意 raw GraphQL）、`shopify_schema_search`（搜 live schema）、`shopify_schema_details`（查看类型/操作详情） |
| Products（5） | `shopify_products_list`、`shopify_product_get`、`shopify_product_create`、`shopify_product_update`、`shopify_product_delete` |
| Collections（5） | `shopify_collections_list`、`shopify_collection_get`、`shopify_collection_create`（manual/smart）、`shopify_collection_update`、`shopify_collection_delete` |
| Metaobjects（6） | `shopify_metaobject_definitions_list`、`shopify_metaobjects_list`、`shopify_metaobject_get`、`shopify_metaobject_create`、`shopify_metaobject_update`、`shopify_metaobject_delete` |
| Metafields（3） | `shopify_metafields_list`、`shopify_metafields_set`（upsert）、`shopify_metafield_delete` |
| Customers（3） | `shopify_customers_list`、`shopify_customer_get`、`shopify_customer_update` |
| Orders（2） | `shopify_orders_list`、`shopify_order_get` |
| Inventory（2） | `shopify_inventory_get_levels`、`shopify_inventory_adjust` |

## 3.7 其他 Shopify 社区 MCP（摘要）

| 服务 | 工具规模 | 覆盖/说明 |
|---|---|---|
| `untitled-developers/shopify-mcp`（Kockatoos） | 136 | Products（11）、Orders（9）等：商品 CRUD/metafield/定义、订单列表/详情/更新/关闭/取消/metafield；客户、集合、履约、折扣等；client_credentials OAuth。完整清单见仓库 README |
| `aserper/shopify-mcp` | 75 | Products（12，含变体/图片/选项）、Orders（列表/详情/取消/关闭/重开/更新物流/退款/计算退款/风险/备注/交易）、Customers、Inventory、Collections、Discounts、ShopifyQL 分析（销售/订单/库存/财务/top 商品）、Fulfillment 等；OAuth/静态 token |
| `benwmerritt/shopify-mcp` | 30+ | 商品/集合/订单/客户 CRUD、草稿订单（含 complete）、库存/location、Metafield、Metaobject、URL redirect、批量商品清理、OAuth + fail-closed 只读模式；详见仓库 README |

## 3.8 Stripe MCP（官方，16 tools + API 通用读写）

> `https://mcp.stripe.com`；OAuth 或 Agent API Key；OAuth refresh token 14 天过期；2027-01-11 起不再接受 full-access secret key/非 agent restricted key；支持 `Stripe-Account` header 操作 connected account。部分动作（退款、转账、货币转换等）需 Stripe Dashboard Human confirmation。

| Tool | 功能 |
|---|---|
| `stripe_api_search` | 按关键词搜索 Stripe API 方法 |
| `stripe_api_details` | 获取指定 Stripe API 方法的详细参数信息 |
| `stripe_api_read` | 用任意 Stripe API `GET` 方法读取数据 |
| `stripe_api_write` | 用任意 Stripe API `POST`/`PATCH`/`PUT`/`DELETE` 写入数据（退款等需人工确认） |
| `get_stripe_account_info` | 获取 Stripe 账户信息 |
| `atlas_company_formation` | 准备/继续 Stripe Atlas 公司注册申请（Delaware C Corp/LLC） |
| `stripe_analytics` | 预览版：查找指标/报表、查询订阅与计费、财务报告、自然语言生成 SQL |
| `stripe_directory_search` | 私有预览：搜索 Stripe Network 上的企业/服务商及 Agent 集成能力 |
| `get_balance_summary` | 预览版：展示 Stripe/Treasury 余额摘要 |
| `convert_currency` | Treasury 账户内货币兑换（需人工确认） |
| `send_money` | 从 Treasury 账户向收款人付款（需人工确认） |
| `setup_recipient` | 设置 Treasury 收款人 |
| `transfer_money` | 在 Stripe 余额间转账（需人工确认） |
| `search_stripe_documentation` | 搜索 Stripe 文档 |
| `stripe_implementation_planner` | 引导用户选择 Stripe 产品/集成方案 |
| `send_stripe_feedback` | 向 Stripe 提交产品反馈 |

> `stripe_api_read` / `stripe_api_write` 可覆盖大量 Stripe API 方法：客户、产品、价格、优惠券、促销码、Checkout Session、PaymentIntent、订阅、发票、退款（退款需人工确认）、争议、Webhook Endpoint、税务、Issuing、Treasury、Event Destination 等。安全上应只暴露所需权限的 agent key，并把退款/转账列入 R3 审批。

## 3.9 ComfyUI MCP（Comfy-Org 官方，44 tools）

> 本地 stdio：`comfy-mcp`（依赖 `comfy-cli>=1.14.0`，驱动本地或 `COMFYUI_URL` 远程 ComfyUI）；另有 Comfy Cloud MCP `https://cloud.comfy.org/mcp`（云端 GPU，工具不同，含 `search_templates`/`submit_workflow`/`get_output` 等）。

### 运行与监控（8）

| Tool | 功能 |
|---|---|
| `run_workflow` | 运行工作流 JSON（API/UI 格式）；`wait=False` 异步返回 `prompt_id`；含 partner 节点需 `confirm_spend=True` |
| `generate_image` | 文本提示一键生成图片（内置 `image_z_image_turbo` 模板，可重定向模板） |
| `partner_generate` | 调用托管 partner 模型（Flux/Ideogram/DALL·E/Recraft 等）；每次消耗 Comfy credits，需确认 |
| `emit_partner_workflow` | 生成驱动 partner 模型 API 节点的可运行工作流 JSON（不花费） |
| `run_template` | 获取并运行 gallery 模板，填充参数槽并执行 |
| `job` | 统一任务操作：`status`/`error`/`wait`/`watch`/`cancel`/`queue` |
| `fetch_outputs` | 将完成任务输出写入目录（可选 url_only / inline_images） |
| `preview_media` | 渲染图片缩略图、视频 contact sheet 或音频波形 PNG，供 Agent 预览 |

### 资源管理（2）

| Tool | 功能 |
|---|---|
| `system_stats` | 读取本地/目标 ComfyUI 各设备 VRAM 与系统 RAM 状态 |
| `free_memory` | 请求 ComfyUI 卸载模型并清理执行器缓存（不中断运行中任务） |

### 诊断（8）

| Tool | 功能 |
|---|---|
| `server_info` | 查询本地 ComfyUI 是否运行、位置、workspace、硬件与过时状态 |
| `auth_status` | 查看 Comfy Cloud 凭证状态（不返回密钥） |
| `auth_login` | 启动 Comfy Cloud 浏览器登录流程并返回 login URL |
| `billing_status` | 查看 Comfy Cloud 余额、订阅、并发数（只读） |
| `which` | 查看当前 comfy-cli 指向的 ComfyUI workspace/安装 |
| `project` | 查询/初始化 `project/1` 项目锚定 |
| `get_logs` | 读取后台 ComfyUI 日志尾部（可指定 port） |
| `discover` | 返回 comfy-cli 自描述 schema（可选完整命令树/错误码） |

### 工作流构建（8）

| Tool | 功能 |
|---|---|
| `validate_workflow` | 用 live `object_info`（或保存的 catalog）预检工作流，返回 valid/errors/warnings |
| `workflow_models` | 检查工作流所需但当前 ComfyUI 缺失的模型文件及下载信息 |
| `list_workflow_slots` | 列出 frontend 工作流可调整参数槽（地址+当前值；可按 node 过滤） |
| `list_workflow_notes` | 读取模板内 Note/MarkdownNote 文档（LoRA 触发词、模型链接、注意事项等） |
| `set_workflow_slot` | 设置模板槽值（prompt/seed/steps/model 等），默认 stdout 非破坏 |
| `vary_workflow` | 对槽值列表做笛卡尔积生成多个工作流变体（NDJSON 或文件） |
| `nodes` | 统一节点操作：search/get/list/upstream/downstream/path/types/categories |
| `workflow_deps` | 从工作流节点类解析所需 node pack（ComfyUI-Manager 映射） |
| `node_dependencies` | 检查 node pack 依赖与当前 venv 满足情况 |
| `search_models` | 列出/搜索磁盘模型文件（跟随远程 target） |

> 上述"工作流构建"实际 10 个；官方分组将 `workflow_deps`/`node_dependencies`/`search_models` 一并归入构建/发现。

### 发现与模板（9）

| Tool | 功能 |
|---|---|
| `search_templates` | 搜索内置工作流模板（关键词/标签/类型/模型/供应商/可运行过滤/分页） |
| `get_template` | 查看单个模板详情/schema 与本地可运行性检查 |
| `check_template` | 在 fetch 前检查当前安装是否具备模板所需模型/是否 API-required |
| `fetch_template` | 将模板的可运行工作流 JSON 写出到 `out_path` |
| `list_partner_models` | 列出 `partner_generate` 可用的托管 partner 模型 catalog |
| `partner_model_schema` | 获取某 partner 模型的参数 schema |
| `nodes` | 见上（节点搜索/图连接） |
| `workflow_deps` | 见上 |
| `node_dependencies` | 见上 |
| `search_models` | 见上 |

### 生命周期与资产（11）

| Tool | 功能 |
|---|---|
| `launch_comfyui` | 后台启动本地 ComfyUI（暴露网络的参数需用户确认） |
| `stop_comfyui` | 停止 comfy-cli 启动的 ComfyUI |
| `restart_comfyui` | 先停后启本地 ComfyUI（保留网络暴露确认与未跟踪进程确认） |
| `update_comfyui` | 更新 ComfyUI core / 全部自定义节点 / comfy-cli（`all` 需用户确认） |
| `install_comfyui` | 在无安装机器上安装 ComfyUI（需用户确认） |
| `switch_comfyui_version` | 切换本地 ComfyUI 到指定版本（nightly/latest/x.y.z；破坏性，需确认） |
| `install_node` | 安装 registry 自定义节点包（执行第三方代码，需用户确认） |
| `upload_file` | 将本地图片/蒙版等上传到目标 ComfyUI 的 input 目录（img2img/inpaint） |
| `download_model` | 按 URL 下载模型到本地 models 目录（HuggingFace/CivitAI；本地限制） |
| `download` | 统一下载任务操作：status/wait/cancel（消费 `download_model` 的 download_id） |
| `project` | 见上（项目锚定） |

> 官方 README 说明共 44 tools（beta）。生产按技术方案由 GPU Worker + 工作流注册表承接，ComfyUI MCP 可用于开发/控制面或 PoC；写入/安装/花费类工具需审批。

## 3.10 Klaviyo MCP（官方，300+ / 官方页面约 380 条）

> 远程 `https://mcp.klaviyo.com/mcp`（OAuth；可加 `?read-only=true`、`?core-tools-only=true`、`?beta=true`、`?disable-tools-with-user-generated-content=true`）；本地可 `uvx klaviyo-mcp-server`。以下按官方 Available tools 页列示全部工具（名称后括号为简写功能；工具按账号/Preview/Beta/远程可用性动态加载）。

**Accounts（2）**：`get_account_details`（账户详情）；`get_authorized_user`（获取授权用户 ID）。

**Campaigns（33）**：`get_campaigns`（列出 campaigns）；`get_campaign`（campaign 详情）；`create_campaign`（创建 campaign）；`assign_template_to_campaign_variation`（给 campaign variation 分配模板副本）；`create_campaign_message`（创建 campaign message）；`create_campaign_variation`（创建 A/B variation）；`get_campaign_send_job`（发送任务状态）；`get_campaign_recipient_estimation_job`（收件人估算任务状态）；`get_campaign_recipient_estimation`（估算收件人数）；`get_campaign_message`（message 详情）；`get_campaign_messages`（列出 messages）；`get_audience_for_campaign_message`（message 受众）；`get_tags_for_campaign_message`（message 标签）；`refresh_campaign_recipient_estimation`（刷新收件人估算）；`create_campaign_clone`（克隆 campaign）；`update_campaign`（更新 campaign）；`delete_campaign`（删除 campaign）；`update_campaign_message`（更新 message）；`delete_campaign_message`（删除 message）；`clone_campaign_message`（克隆 message）；`get_campaign_variation`（variation 详情）；`update_campaign_variation`（更新 variation）；`delete_campaign_variation`（删除 variation）；`create_campaign_audience`（创建 campaign audience）；`get_campaign_audience`（audience 详情）；`update_campaign_audience`（更新 audience）；`delete_campaign_audience`（删除 audience）；`clone_campaign_audience`（克隆 audience）；`update_image_for_campaign_message`（更新 message 图片）；`send_campaign`（向目标受众发送 campaign）；`cancel_campaign_send`（取消/回退发送）；`schedule_campaign_message`（预约发送，需确认）；`update_campaign_message_schedule`（修改预约发送，需确认）。

**Catalogs（42）**：`get_catalog_items`（列出 catalog items）；`get_catalog_item`（item 详情）；`get_catalog_variant`（variant 详情）；`get_catalog_category`（category 详情）；`get_bulk_create_catalog_items_job`（批量创建 items 任务状态）；`get_bulk_update_catalog_items_job`（批量更新 items 任务状态）；`get_bulk_delete_catalog_items_job`（批量删除 items 任务状态）；`get_bulk_create_variants_job`（批量创建 variants 任务状态）；`get_bulk_update_variants_job`（批量更新 variants 任务状态）；`get_bulk_delete_variants_job`（批量删除 variants 任务状态）；`get_catalog_variants`（列出 variants）；`get_catalog_categories`（列出 categories）；`get_bulk_create_catalog_items_jobs`（列出批量创建 items 任务）；`get_bulk_update_catalog_items_jobs`（列出批量更新 items 任务）；`get_bulk_delete_catalog_items_jobs`（列出批量删除 items 任务）；`get_bulk_create_variants_jobs`（列出批量创建 variants 任务）；`get_bulk_update_variants_jobs`（列出批量更新 variants 任务）；`get_bulk_delete_variants_jobs`（列出批量删除 variants 任务）；`create_catalog_item`（创建 item）；`update_catalog_item`（更新 item）；`delete_catalog_item`（删除 item）；`add_categories_to_catalog_item`（给 item 添加分类）；`remove_categories_from_catalog_item`（移除 item 分类）；`update_categories_for_catalog_item`（更新 item 分类）；`create_back_in_stock_subscription`（创建补货订阅）；`create_catalog_variant`（创建 variant）；`update_catalog_variant`（更新 variant）；`delete_catalog_variant`（删除 variant）；`create_catalog_category`（创建 category）；`update_catalog_category`（更新 category）；`delete_catalog_category`（删除 category）；`add_items_to_catalog_category`（添加分类商品）；`remove_items_from_catalog_category`（移除分类商品）；`update_items_for_catalog_category`（更新分类商品）；`bulk_create_catalog_items`（批量创建 items）；`bulk_update_catalog_items`（批量更新 items）；`bulk_delete_catalog_items`（批量删除 items）；`bulk_create_catalog_variants`（批量创建 variants）；`bulk_update_catalog_variants`（批量更新 variants）；`bulk_delete_catalog_variants`（批量删除 variants）。

**Events（19）**：`get_events`（列出 events）；`create_event`（为 profile 创建事件）；`get_metrics`（列出事件 metrics）；`get_metric`（metric 详情）；`query_metric_aggregates`（聚合查询 metric 事件数据）；`get_event`（事件详情）；`get_custom_metric`（自定义 metric 详情）；`get_mapped_metric`（映射 metric 详情）；`get_metric_property`（metric 属性详情）；`get_custom_metrics`（列出自定义 metrics）；`get_mapped_metrics`（列出映射 metrics）；`get_flows_triggered_by_metric`（列出由 metric 触发的 flows）；`create_custom_metric`（创建自定义 metric）；`update_custom_metric`（更新自定义 metric）；`delete_custom_metric`（删除自定义 metric）；`update_mapped_metric`（更新映射 metric）；`bulk_create_events`（批量创建事件）；`get_download_for_event_bulk_export_job`（事件批量导出下载 URL）；`get_event_bulk_export_job`（事件批量导出状态）。

**Flows（9）**：`get_flows`（列出 flows）；`get_flow`（flow 详情）；`get_flow_message`（flow message 详情）；`get_flow_action`（flow action 详情）；`create_flow`（创建 flow）；`update_flow`（更新 flow 状态）；`delete_flow`（删除 flow）；`update_flow_action`（更新 flow action）；`create_flow_action`（添加 flow action，需 `beta=true`）。

**Lists and Segments（15）**：`get_lists`（列出 lists）；`get_list`（list 详情）；`get_segments`（列出 segments）；`get_segment`（segment 详情）；`get_flows_triggered_by_list`（由 list 触发的 flows）；`get_flows_triggered_by_segment`（由 segment 触发的 flows）；`create_list`（创建 list）；`update_list`（更新 list）；`delete_list`（删除 list）；`add_profiles_to_list`（向 list 添加 profiles）；`remove_profiles_from_list`（从 list 移除 profiles）；`get_profiles_for_list`（列出 list 内 profiles）；`get_profiles_for_segment`（列出 segment 内 profiles）；`create_or_update_segment`（创建/更新 segment）；`delete_segment`（删除 segment）。

**Images（9）**：`upload_image_from_file`（本地上传图片，仅本地服务）；`upload_image_from_url`（URL 上传图片）；`create_image_from_upload`（用 `create_upload` 文件创建图片，Beta）；`create_upload`（开始文件上传，返回一次性上传 URL，Beta）；`get_upload`（上传状态）；`get_uploads`（列出上传）；`get_image`（图片详情）；`get_images`（列出图片）；`update_image`（更新图片元数据）。

**Profiles（23）**：`get_profiles`（列出 profiles）；`get_profile`（profile 详情）；`create_profile`（创建 profile）；`update_profile`（更新 profile）；`subscribe_profile_to_marketing`（按渠道/list 订阅营销）；`unsubscribe_profile_from_marketing`（退订）；`get_bulk_import_profiles_job`（批量导入状态）；`get_bulk_suppress_profiles_job`（批量抑制状态）；`get_bulk_unsuppress_profiles_job`（批量取消抑制状态）；`get_push_token`（push token 详情）；`get_bulk_import_profiles_jobs`（列出批量导入任务）；`get_bulk_suppress_profiles_jobs`（列出批量抑制任务）；`get_bulk_unsuppress_profiles_jobs`（列出批量取消抑制任务）；`get_push_tokens`（列出 push tokens）；`create_or_update_profile`（创建/更新 profile）；`create_push_token`（创建/更新 push token）；`delete_push_token`（删除 push token）；`bulk_import_profiles`（批量导入 profiles）；`bulk_suppress_profiles`（批量抑制 profiles）；`bulk_unsuppress_profiles`（批量取消抑制）；`merge_profiles`（合并两个 profiles）；`get_download_for_profile_bulk_export_job`（批量导出下载 URL，Beta）；`get_profile_bulk_export_job`（批量导出状态）。

**Reporting（8）**：`get_campaign_report`（campaign 表现报告）；`get_flow_report`（flow 表现报告）；`query_form_values`（表单表现值）；`query_form_series`（表单表现时序）；`query_segment_values`（segment 成员值）；`query_segment_series`（segment 成员时序）；`query_social_values`（社媒表现值，Beta+`beta=true`）；`query_social_series`（社媒表现时序，Beta+`beta=true`）。

**K-SQL（4，Preview）**：`ask_analytics_question`（自然语言问账户 profiles/events/metrics，返回答案+原始行+K-SQL）；`create_ksql_query`（只读 K-SQL 查询，最多 1000 行）；`get_ksql_tables`（列出可查表）；`get_ksql_table`（查看表列与关系）。

**Templates（17）**：`create_email_template`（创建 HTML 邮件模板）；`get_email_template`（模板详情）；`create_or_update_dnd_email_template`（创建/更新拖拽式邮件模板）；`list_email_templates`（列出模板）；`update_email_template`（更新 HTML 模板）；`clone_email_template`（克隆模板）；`delete_email_template`（删除模板）；`render_email_template`（按上下文渲染模板）；`get_universal_content`（通用内容块详情）；`get_all_universal_content`（列出通用内容块）；`create_or_update_universal_content`（创建/更新通用内容块）；`delete_universal_content`（删除）；`clone_universal_content`（克隆）；`create_template_preview_send_job`（发送模板预览任务）；`create_template_conversion_job`（HTML 模板转 DND，需 `beta=true`）；`get_template_conversion_job`（转换任务状态）；`get_template_conversion_jobs`（最近 7 天转换任务）。

**Translations（5）**：`get_translations`（列出翻译集合，可按渠道/资源类型/ID 过滤）；`get_translation`（按 ID 获取翻译集合）；`create_translation`（为 campaign variation/flow message/template/universal content 创建翻译集合）；`update_translation`（更新 locale/导入翻译值）；`delete_translation`（删除翻译集合及本地化值）。

**Coupons（13）**：`get_coupon`（优惠券详情）；`get_bulk_create_coupon_codes_job`（批量创建优惠码任务状态）；`get_coupons`（列出优惠券）；`get_coupon_codes`（列出优惠码）；`get_coupon_code`（优惠码详情）；`get_bulk_create_coupon_code_jobs`（列出批量创建优惠码任务）；`create_coupon`（创建优惠券）；`update_coupon`（更新优惠券）；`create_coupon_code`（创建优惠码）；`update_coupon_code`（更新优惠码）；`delete_coupon_code`（删除优惠码）；`delete_coupon`（删除优惠券）；`bulk_create_coupon_codes`（批量创建优惠码）。

**Tags（22）**：`get_tag_group`（标签组详情）；`get_tags`（列出标签）；`get_tag`（标签详情）；`get_tag_groups`（列出标签组）；`get_campaign_ids_for_tag`（标签下 campaign IDs）；`get_flow_ids_for_tag`（标签下 flow IDs）；`get_list_ids_for_tag`（标签下 list IDs）；`get_segment_ids_for_tag`（标签下 segment IDs）；`create_tag`（创建标签）；`update_tag`（更新标签）；`delete_tag`（删除标签）；`create_tag_group`（创建标签组）；`update_tag_group`（更新标签组）；`delete_tag_group`（删除标签组）；`tag_campaigns`（给 campaigns 打标签）；`tag_flows`（给 flows 打标签）；`tag_lists`（给 lists 打标签）；`tag_segments`（给 segments 打标签）；`remove_tag_from_campaigns`（移除 campaign 标签）；`remove_tag_from_flows`（移除 flow 标签）；`remove_tag_from_lists`（移除 list 标签）；`remove_tag_from_segments`（移除 segment 标签）。

**Webhooks（5）**：`get_webhook`（webhook 详情）；`get_webhook_topics`（列出 topics）；`get_webhook_topic`（topic 详情）；`get_webhooks`（列出 webhooks）；`delete_webhook`（删除 webhook）。

**Forms（7）**：`get_form`（表单详情）；`get_forms`（列出表单）；`get_form_version`（表单版本详情）；`create_or_update_form`（创建/更新表单）；`delete_form`（删除表单）；`publish_form`（发布表单，需确认）；`unpublish_form`（取消发布，需确认）。

**Reviews（3）**：`get_reviews`（列出 reviews）；`get_review`（review 详情）；`update_review`（更新 review）。

**Data Privacy（1）**：`request_profile_deletion`（请求删除 profile 数据）。

**Applications（2）**：`get_applications`（列出 OAuth 应用，Beta）；`get_application`（应用详情，Beta）。

**Activity Logs（4，Beta）**：`get_api_logs`（列出账户 API 调用）；`get_api_log`（单次 API 调用请求/响应）；`query_api_log_values`（时间窗内 API 调用计数）；`query_api_log_series`（按小时/天统计 API 调用）。

**Billing（2）**：`list_billing_usage`（列出计费用量记录）；`get_billing_usage`（计费用量详情）。

**Brands（25）**：`create_brand_button`、`create_brand_color`、`create_brand_logo`、`create_brand_social_group`、`delete_brand_button`、`delete_brand_color`、`delete_brand_logo`、`delete_brand_social_group`、`get_brand_button`、`get_brand_buttons`、`get_brand_color`、`get_brand_colors`、`get_brand_email_default`、`get_brand_email_defaults`、`get_brand_logo`、`get_brand_logos`、`get_brand_social_group`、`get_brand_social_groups`、`get_brand_voice`、`update_brand_button`、`update_brand_color`、`update_brand_email_default`、`update_brand_logo`、`update_brand_social_group`、`update_brand_voice`（分别对应品牌按钮/颜色/Logo/社交组/邮件默认/品牌声音的查询、创建、更新、删除）。

**Customer Agent（34，Beta）**：`create_agent_knowledge`、`create_agent_skill`、`create_agent_tool`、`create_customer_agent_response`、`delete_agent_knowledge`、`delete_agent_secret`（需确认）、`delete_agent_skill`、`delete_agent_tool`、`get_agent_knowledge`、`list_agent_knowledge`、`get_agent_secret`（仅元数据/掩码）、`get_agent_secrets`、`get_agent_skill`、`get_agent_skills`、`get_agent_tool`、`get_agent_tools`、`get_customer_agent`、`get_customer_agents`、`create_customer_agent`（启动免费试用，需确认）、`retrieve_customer_agent_conversation`、`list_customer_agent_conversations`、`get_agent_messages_for_customer_agent_conversation`、`get_skills_for_agent_tool`、`get_secrets_for_agent_tool`、`get_secret_ids_for_agent_tool`、`get_tools_for_agent_secret`、`get_tool_ids_for_agent_secret`、`query_customer_agent_skill_values`、`query_customer_agent_values`、`update_agent_knowledge`、`update_agent_skill`、`update_agent_tool`、`update_customer_agent`、`update_customer_agent_conversation`（覆盖 Customer Agent 知识/技能/工具/密钥/会话/响应管理）。

**Composer（6，Beta，Limited availability）**：`create_conversation`（新建 Composer 会话）；`list_conversations`（列出会话）；`read_conversation`（会话详情）；`read_conversation_messages`（列出消息，含待审批工具调用）；`send_message`（发送消息，Composer 后台处理）；`submit_tool_result`（回答待处理工具调用并恢复会话）。

**ChatGPT sidebar app（2，Built for ChatGPT）**：`open_klaviyo`（打开 ChatGPT 侧边栏 dashboard）；`dashboard_overview`（加载 campaign/flow 表现的 dashboard 数据）。

**Sending Domains（10，Beta）**：`create_sending_domain_activation_job`（创建发信域名激活任务）；`create_sending_domain`（创建发信域名）；`delete_sending_domain`（删除）；`get_sending_domain`（详情）；`get_sending_domains`（列出）；`create_sending_domain_verification_job`（创建验证任务）；`create_managed_dns_record_list_job`（列出 Klaviyo 管理的 DNS 记录，需 `beta=true`）；`get_managed_dns_record_list_job`（查询 DNS 列表任务）；`create_managed_dns_record_change_job`（修改管理 DNS 记录，需确认+`beta=true`）；`get_managed_dns_record_change_job`（查询 DNS 修改任务）。

**Text Messaging（8）**：`create_text_messaging_configuration`（创建短信配置）；`create_text_messaging_sender`（创建短信发送方）；`create_text_messaging_sender_registration`（创建发送方注册）；`get_messaging_sender_registration_id_for_text_messaging_sender`（查发送方注册 ID）；`get_text_messaging_configuration`（配置详情）；`get_text_messaging_sender`（发送方详情）；`get_text_messaging_sender_registration`（注册详情）；`get_text_messaging_senders`（列出短信发送方）。

**Locations（19，Beta）**：`get_locations`、`get_location`、`create_location`、`update_location`、`delete_location`、`get_segments_for_location`、`add_segments_to_location`、`remove_segments_from_location`、`get_location_live_events`、`get_location_live_event`、`create_location_live_event`、`update_location_live_event`、`delete_location_live_event`、`get_segments_for_location_live_event`、`add_segments_to_location_live_event`（需确认）、`remove_segments_from_location_live_event`（需确认）、`get_location_hub_setting`、`update_location_hub_setting`、`query_proximity_segment_definition`（覆盖位置 CRUD、location 关联 segments、live events 及 segment 关联、location hub 设置、附近 segment 定义）。

**Custom Objects（29）**：`get_object_types`、`get_object_type`、`create_object_type`、`delete_object_type`、`get_object_schema`、`create_object_schema`、`update_object_schema`、`create_object_schema_relationship`、`update_object_schema_relationship`、`delete_object_schema_relationship`、`create_profile_schema_relationship`、`update_profile_schema_relationship`、`delete_profile_schema_relationship`、`get_source_mapping`、`update_source_mapping`、`get_data_sources`、`get_data_source`、`create_data_source`、`delete_data_source`、`create_data_source_record`、`bulk_create_data_source_records`、`get_records_for_object_type`、`get_object_record`、`bulk_delete_object_records`、`get_ingestion_logs_for_object_type`、`get_object_types_for_profile`（Beta）、`get_object_records_for_profile`（Beta）、`get_profile_ids_for_object_record`（Beta）（覆盖自定义对象类型/schema/关系/源映射/数据源/记录/采集日志/profile 关联）。

**Feedback（1）**：`report_unsupported_task`（上报模型无法完成的任务，仅在同意分享 prompt 意图时可用）。

> Klaviyo 远程服务默认加载全量工具；可用 `?core-tools-only=true` 只加载核心集；`?read-only=true` 去写工具；`?disable-tools-with-user-generated-content=true` 关闭读取 UGC 的工具。大部分写/发送/发布/删除工具需确认或应为 R2/R3。

---

# 4. 抓取、浏览器与 SEO 扩展

## 4.1 Firecrawl MCP（41 tools 全量配置）

> 官方仓库 `firecrawl/firecrawl-mcp-server`；托管 `https://mcp.firecrawl.dev/v2/mcp`（keyless 仅 3 个：scrape/search/parse）；OAuth 或 API Key；可自托管。实际注册数量随账号/配置变化（全量约 41；self-host 无 key ~28；keyless 本地 ~26）。

| Tool | 功能 |
|---|---|
| `firecrawl_scrape` | 抓取单个 URL，输出 Markdown/其他格式（可提取品牌信息、脱敏 PII、仅主内容等） |
| `firecrawl_map` | 发现站点内已索引 URL 列表 |
| `firecrawl_search` | Web 搜索，可选同时抓取部分结果全文（按抓取计费） |
| `firecrawl_feedback` | 对 search/scrape/parse/map/Alexandria 任务提交结构化反馈（可退 1 credit） |
| `firecrawl_crawl` | 启动站点/区域爬取并轮询至终态，返回最终状态与数据 |
| `firecrawl_check_crawl_status` | 按 ID 检查已有 crawl 任务状态与结果 |
| `firecrawl_parse` | 解析本地文件或托管上传引用（PDF、Word、Excel、HTML 等）为 Markdown/JSON/文档 |
| `firecrawl_interact` | 用真实浏览器与 URL/已抓取页面交互（点击、输入、跳转、动态页面） |
| `firecrawl_interact_stop` | 结束 interact 会话（可保存浏览器 profile 状态） |
| `firecrawl_research_search_papers` | 搜索论文元数据/摘要（可按作者/分类/日期过滤） |
| `firecrawl_research_inspect_paper` | 按论文 ID（arXiv/PMC/PMID/DOI）获取规范元数据 |
| `firecrawl_research_related_papers` | 从锚点论文沿引用图扩展相关论文 |
| `firecrawl_research_read_paper` | 读取指定论文全文段落 |
| `firecrawl_research_lookup_protein` | 查询 UniProtKB/Swiss-Prot 蛋白亚细胞定位、功能、GO 条目及证据 |
| `firecrawl_monitor_create` | 创建定时页面/站点监控（goal 驱动 meaningful-change 判定，可 webhook） |
| `firecrawl_monitor_list` | 列出 monitors |
| `firecrawl_monitor_get` | 获取单个 monitor |
| `firecrawl_monitor_update` | 更新 goal、judgeEnabled、webhook、notification 等 |
| `firecrawl_monitor_run` | 立即触发一次检查 |
| `firecrawl_monitor_delete` | 删除 monitor（破坏性） |
| `firecrawl_monitor_checks` | 列出 checks（可按状态过滤） |
| `firecrawl_monitor_check` | 获取页面级结果（diff、snapshot、judgment.meaningful、meaningfulChanges） |
| `firecrawl_developer_search` | 搜索开发者索引（GitHub issues、merged PR、README、代码文档） |
| `firecrawl_gov_search` | 搜索美国政府/法律/法规一级资料 |
| `alexandria_library_search` | 探索 Firecrawl Alexandria 数据工具库（shell 风格命令，返回路径/README/契约） |
| `alexandria_library_read` | 运行 Alexandria 能力（每次最多 20 个） |
| `people_company_search` | 人员/公司搜索与富化（Enrich） |
| `people_company_enrich` | 人员/公司信息富化 |
| `jobs_search` | 职位搜索 |
| `shopping_search` | 购物搜索（Shopping） |
| `firecrawl_alexandria_save` | 创建者将产物保存为 Alexandria 草稿/发布（creator cohort） |
| `firecrawl_alexandria_status` | 查看创建者 Alexandria 空间/草稿/发布/统计（creator cohort） |
| `firecrawl_alexandria_remix` | 获取他人已发布 Alexandria item 供改编（creator cohort） |
| `firecrawl_creator_opportunities` | 查看需求主题/悬赏与匹配（creator cohort） |
| `firecrawl_credit_usage` | 查询当前/历史 Firecrawl credits 用量（可按 API Key/endpoint/天拆分） |

> 旧版/可选工具：`firecrawl_find_tools`（旧 Alexandria 浏览，已不列出但兼容调用）、`firecrawl_search_feedback`（旧 search feedback，兼容调用）、`firecrawl_save_skill`（`FIRECRAWL_MCP_LIBRARY_SKILLS=false` 时不注册）。实际 41 个按 profile 可能包含这些兼容/可选工具。

## 4.2 Apify MCP（官方，约 49 项文档工具 + 动态 Actors）

> 官方 `https://mcp.apify.com`（OAuth/Bearer）或本地 `npx @apify/actors-mcp-server`；通过 `?tools=` 选择类别/工具/Actor；每个 Actor 也可作为独立 tool 暴露（命名 `{username}--{actor-name}`）。

| 类别 | Tool（功能） |
|---|---|
| Actor discovery（6） | `search-actors`（搜索 Apify Store Actors）、`fetch-actor-details`（Actor 输入 schema/README/定价/输出 schema）、`call-actor`（运行 Actor，默认等 30–45s，返回 run 状态/存储 ID/output 链接）、`fetch-actor-mcp-tool-list`（列出 Actor 自带 MCP 工具）、`call-actor-mcp-tool`（调用 Actor MCP 工具）、`send-server-actor-request`（按 Server Actor API schema 发一次 HTTP 请求） |
| 内置 Actor | `apify/web-search`（Web 搜索并直接返回结果）、`apify/web-fetch`（抓取单 URL 全文，渲染 JS/绕过反爬）、`apify/rag-web-browser`（搜索并返回 top 结果内容，默认不启用） |
| Docs（2） | `search-apify-docs`（搜索 Apify 文档）、`fetch-apify-docs`（按 URL 获取文档全文） |
| Runs（4） | `get-actor-run`（run 详情）、`get-actor-run-list`（Actor run 列表，可按状态过滤）、`get-actor-run-log`（run 日志）、`abort-actor-run`（中止运行中的 run） |
| Storage（8） | `get-dataset`（dataset 元数据）、`get-dataset-items`（读取 dataset items，支持过滤/分页/字段选择）、`get-dataset-schema`（由 items 生成 JSON schema）、`get-key-value-store`（KVS 元数据）、`get-key-value-store-keys`（列出 KVS keys）、`get-key-value-store-record`（读取 KVS 记录）、`get-dataset-list`（列出用户可用 datasets）、`get-key-value-store-list`（列出用户 KVS） |
| Tasks（6） | `get-actor-task`（获取已保存 task）、`create-actor-task`（创建命名可复用 task）、`update-actor-task`（更新 task 输入/运行选项/展示配置）、`call-actor-task`（运行已保存 task）、`publish-actor-task`（发布到公共 landing page）、`unpublish-actor-task`（取消发布） |
| Schedules（4） | `create-schedule`（创建 cron 调度）、`get-schedule`（查看调度）、`update-schedule`（更新 cron/时区/状态/动作）、`delete-schedule`（永久删除调度） |
| Builds（4） | `get-actor-build`（构建状态）、`get-actor-build-log`（构建日志）、`get-actor-build-list`（账户/Actor 构建列表）、`build-actor`（构建 Actor 版本并等待有界时间） |
| Versions（5） | `get-actor-version`（查看 Actor 版本文件列表与指定文件内容）、`create-actor`（用文件创建私有 Actor，可选触发构建）、`update-actor-version`（一次性写入/编辑/删除版本文件）、`create-actor-version`（新增版本或复制已有版本，可选构建）、`delete-actor-version`（删除版本，构建与 tag 保留） |
| API（4） | `apify-api-search`（搜索 Apify API 参考）、`apify-api-details`（获取路径下操作参数/请求体 schema）、`apify-api-read`（发送 GET 请求，拒绝启动付费 run 的同步端点）、`apify-api-write`（发送 POST/PUT/PATCH/DELETE JSON 请求） |
| 其他（3） | `get-actor-list`（列出自有/共享 Actors，含私有）、`delete-actor`（永久删除 Actor）、`send-feedback`（向 Apify 发送 MCP 反馈，可关遥测） |

> `call-actor` 返回的是 run 状态/存储 ID，不直接返回 items；需用 `get-dataset-items` 读取。Apify 还会在加载 `call-actor` 等工具时自动附带 `get-actor-run`、`get-dataset-items`、`get-key-value-store-record`、`abort-actor-run`。

## 4.3 Playwright MCP（Microsoft 官方，约 60+ tools，按 `--caps` 开关）

> `npx @playwright/mcp@latest`；本地/远程；基于 accessibility snapshot。默认核心工具可用，`--caps=config,network,storage,devtools,vision,pdf,testing` 可开启额外能力。

### Core automation（24）

`browser_click`（点击元素/坐标参考）、`browser_close`（关闭浏览器及所有标签）、`browser_console_messages`（获取页面/Service Worker 控制台日志）、`browser_drag`（元素间拖拽）、`browser_drop`（将文件/MIME 数据拖放到元素）、`browser_emulate_media`（模拟 color-scheme/reduced-motion/forced-colors/contrast/media）、`browser_evaluate`（在页面/元素上执行 JS 表达式）、`browser_file_upload`（上传一个/多个文件）、`browser_fill_form`（批量填充表单）、`browser_find`（在 accessibility snapshot 中按文本/正则查找）、`browser_handle_dialog`（接受/拒绝对话框）、`browser_hover`（悬停元素）、`browser_navigate`（导航到 URL）、`browser_navigate_back`（后退）、`browser_network_request`（查看单条网络请求详情，可按 part 返回）、`browser_network_requests`（列出最近最多 1000 条网络请求）、`browser_press_key`（按键）、`browser_resize`（调整窗口宽高）、`browser_run_code_unsafe`（执行任意 Playwright JS 代码，**RCE 等效**）、`browser_select_option`（下拉选择）、`browser_snapshot`（捕获页面 accessibility snapshot）、`browser_take_screenshot`（页面/元素截图，支持 fullPage/scale/omitBackground）、`browser_type`（向可编辑元素输入文本）、`browser_wait_for`（等待文本出现/消失或时间）。

### Tab management（1）

`browser_tabs`（列出/新建/关闭/选择标签页；支持 isolatedContext）。

### 可选能力：Config（1，`--caps=config`）

`browser_get_config`（获取合并 CLI/环境变量/配置文件后的最终解析配置）。

### 可选能力：Network（3，`--caps=network`）

`browser_network_state_set`（设置 online/offline 网络状态）、`browser_route`（mock/abort/修改匹配 URL 的请求，支持状态码/body/headers/upstream）、`browser_route_list`（列出当前网络路由）、`browser_unroute`（移除匹配路由或全部路由）。

### 可选能力：Storage（14，`--caps=storage`）

`browser_cookie_clear`（清空所有 cookies）、`browser_cookie_delete`（删除指定 cookie）、`browser_cookie_get`（按名称获取 cookie）、`browser_cookie_list`（列出 cookies，可按 domain/path 过滤）、`browser_cookie_set`（设置 cookie，支持 domain/path/expires/httpOnly/secure/sameSite）、`browser_localstorage_clear`、`browser_localstorage_delete`、`browser_localstorage_get`、`browser_localstorage_list`、`browser_localstorage_set`（localStorage 清空/删除/读取/列出/设置）、`browser_sessionstorage_clear`、`browser_sessionstorage_delete`、`browser_sessionstorage_get`、`browser_sessionstorage_list`、`browser_sessionstorage_set`（sessionStorage 同组操作）、`browser_set_storage_state`（从文件恢复 cookies/localStorage）、`browser_storage_state`（保存 storage state 到文件）。

> 其中 storage 实际 16 个（含 storage state 两个）。

### 可选能力：DevTools（13，`--caps=devtools`）

`browser_annotate`（打开 Playwright Dashboard 标注模式，返回标注截图/ARIA/标注列表）、`browser_hide_highlight`（隐藏元素高亮）、`browser_highlight`（持久高亮元素）、`browser_resume`（从暂停恢复脚本执行）、`browser_start_recording`（开始录制用户操作）、`browser_stop_recording`（停止并返回录制的 Playwright 代码）、`browser_start_tracing`（开始 trace 录制）、`browser_stop_tracing`（停止 trace）、`browser_start_video`（开始视频录制）、`browser_stop_video`（停止视频）、`browser_video_chapter`（添加视频章节标记）、`browser_video_hide_actions`（隐藏动作叠层）、`browser_video_show_actions`（显示动作叠层/标注）。

### 可选能力：Vision（6，`--caps=vision`）

`browser_mouse_click_xy`（按坐标点击）、`browser_mouse_down`（按下鼠标）、`browser_mouse_drag_xy`（坐标拖拽）、`browser_mouse_move_xy`（移动鼠标）、`browser_mouse_up`（释放鼠标）、`browser_mouse_wheel`（滚轮滚动）。

### 可选能力：PDF（1，`--caps=pdf`）

`browser_pdf_save`（将页面保存为 PDF）。

### 可选能力：Testing（5，`--caps=testing`）

`browser_generate_locator`（为元素生成测试 locator）、`browser_verify_element_visible`（校验元素可见）、`browser_verify_list_visible`（校验列表可见）、`browser_verify_text_visible`（校验文本可见）、`browser_verify_value`（校验元素值）。

> 注：以上按 README 当前工具定义整理；不同 Playwright MCP 版本可能存在细微工具名差异（如新增 `browser_navigate_forward` 等），以实际 `tools/list` 为准。`browser_run_code_unsafe` 为 RCE 等效，禁止直接暴露给不可信 Agent。

## 4.4 SEO / 分析 MCP（动态工具清单）

| 服务 | 已知能力/模块 | 工具清单说明 |
|---|---|---|
| **DataForSEO MCP**（官方） | SERP API、AI Optimization API、DataForSEO Labs API、Backlinks API、Business Data API、Domain Analytics API、On-Page API、Content Analysis、Merchant、App Data、DataForSEO Trends 等 | 官方服务器按 DataForSEO API 端点动态生成工具（`npx dataforseo-mcp-server` 或 `https://mcp.dataforseo.com/v3/mcp`）；工具数量随版本变化，完整清单以连接后 `tools/list` 或官方仓库为准 |
| **Ahrefs MCP**（官方，付费） | 关键词研究/搜索量/流量潜力/难度、竞品自然流量、外链分析、Domain Rating、内容/SEO 机会、社媒帖子等 | 未公开固定工具名清单；按 Ahrefs 套餐/API units 限额，官方文档提供 ChatGPT/Claude/Cursor 接入指南 |
| **Semrush MCP**（官方，付费） | 全部只读 SEO API、Trends API、Projects API 只读方法；域名/关键词/竞品/流量/外链等 | `https://mcp.semrush.com/v2/mcp`；OAuth 或 `Authorization: Apikey <KEY>`；未公开固定工具名清单；按 API units 计费 |
| **Google Search Console** | 官方**没有正式文档化的 MCP**；存在未公开 `searchconsole.googleapis.com/mcp`（仅 `query`、`sites_list`，Google 表示非正式、可能下线）；可用 Search Console API 或社区 `ahonn/mcp-server-gsc` | 社区 `mcp-gsc` 一般提供站点列表、搜索分析查询、URL 检查、站点地图提交/删除、站点添加/移除等（写操作需谨慎）；生产建议直连 Search Console API |
| **Jungle Scout MCP** | Cobalt 商品/关键词/市场份额数据 | 未公开固定工具清单，需 Demo/CSM 开通，接入前以服务方文档/`tools/list` 为准 |

---

## 5. 使用建议（与管理清单）

1. **工具清单会漂移**：所有托管 MCP（Meta/TikTok/Klaviyo/Shopify Early Access/Helium10/卖家精灵/Keepa 等）都可能在版本升级/账号权限变化时改变工具集；上线前为每个服务保存一份 `tools/list` 快照，做契约测试与 diff 告警。
2. **优先只读/创建 paused**：生产 Tool Gateway 只注册 R0/R1 工具与少量 R2（如暂停态创建广告、草稿商品）；`ads_activate_entity`、TikTok 状态/预算更新、Shopify 取消/退款、Stripe `api_write` 退款/转账、Helium 10 `sync_listing_to_amazon` 等必须移除或走 R3 人工审批。
3. **工具名按实际连接校验**：本文名称以 2026-12-28 官方文档为准；部分服务（SellerSprite 28 vs 45、Helium 10 186 vs 其他页面数量、Meta 82/91/94、TikTok 约 400、Klaviyo 300+）存在文档口径差异，最终以 `tools/list` 与官方实时文档为准。
4. **参考实现**：`spec/mcp-services-research.md` 包含每个服务的接入方式、限制、PRD 映射、PoC 清单与风险治理建议。



