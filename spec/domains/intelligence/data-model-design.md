# 数据域（Intelligence）数据表设计

> 位置：`spec/domains/intelligence/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F14、F16、US-14）、`../../domain-module-design.md`（4.6）、`../../agent-design.md`（5.5 Intelligence Agent 子图、8 上下文与 RAG）、`../../ui-draft/page-designs.md`（3.7 数据域）、`../../data-model-conventions.md`、`./api-design.md`
> 前端页面：`frontend/src/pages/intelligence.tsx`
> 说明：本文定义 intelligence 域 `intelligence` schema 的数据表、字段类型、索引约束与数据归属；API 接口、JSON 请求/响应格式、错误码与事件见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。

---

## 1. 域边界与页面映射

- schema：`intelligence`
- 子模块：经营分析（`analytics`：经营看板、站内漏斗）、语义层（`semantic`：语义问答、指标口径/语义层）。
- 数据来源：Postgres 只读副本 + 物化视图/dbt 模型（由各域只读副本/事件归集）；不直连业务域写入；跨域通过只读模型/事件；指标口径由 Finance 等 owner 定义并在此版本化映射。
- 只读引用：交易/营销/客服/财务/商品只读模型；平台域用户角色/站点范围（权限裁剪）；平台文件（导出）。
- 不负责：业务数据写入、财务口径定义（财务域拥有，数据域仅消费/映射）、Skill 管理（平台治理）。
- 权限点建议：`intelligence:read`、`intelligence:query`、`intelligence:metric_write`、`intelligence:metric_publish`、`intelligence:report_save`、`intelligence:export`、`intelligence:policy_manage`。

| 页面路由 | 页面 | 对应 API 资源 |
|---|---|---|
| `/data-dashboard` | 经营看板 | `/dashboards/executive` |
| `/data-funnel` | 站内漏斗 | `/dashboards/funnel` |
| `/data-semantic` | 语义问答 | `/semantic/queries`、`/reports` |
| `/data-semantic-layer` | 指标口径 / 语义层 | `/metrics`、`/metrics/{id}/versions` |

---

---

## 2. 数据表（schema `intelligence`）

### 2.1 `intelligence.semantic_object`（业务对象/语义模型）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| name | varchar(64) UNIQUE | 业务对象名，如 `order`、`ad_metric`、`product`、`site` |
| display_name | varchar(128) | 展示名 |
| source_domain | varchar(24) | 主数据域（`trade` / `marketing` / `product` / `finance` / `service` 等） |
| description | text NULL | 说明 |
| fields | jsonb | 字段定义 `[{name, type, description, pii?}]` |
| join_hints | jsonb NULL | 可关联维度/键说明 |
| owner | varchar(64) | 语义对象 owner |
| status | varchar(16) | `active` / `archived` |
| created_at / updated_at | | |
| version | integer | 乐观锁 |

- 说明：映射业务对象到只读模型/语义层；AI 只能经语义层访问这些对象，不直连业务表。

### 2.2 `intelligence.metric`（指标定义）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(64) UNIQUE | 指标编码，如 `gmv`、`net_profit`、`roas`、`commission` |
| name | varchar(128) | 指标名称（如 `GMV`、`净利润`） |
| subject | varchar(32) | 主题：`business`（经营）/ `profit`（利润）/ `marketing`（营销）/ `commission`（提成）等 |
| description | text NULL | 指标说明 |
| owner | varchar(64) | 指标 owner（如 `数据组` / `财务` / `营销`） |
| unit | varchar(16) | 单位：`currency` / `percent` / `ratio` / `count` |
| allowed_dimensions | text[] | 可用维度，如 `site`, `period`, `platform` |
| current_version_id | uuid NULL FK → metric_version.id | 当前生效版本 |
| status | varchar(16) | `active` / `draft` / `archived`（由当前版本派生/同步） |
| created_by / created_at / updated_at | | |
| version | integer | 乐观锁 |

- 索引：`(subject, status)`、`(owner)`；前端指标列表展示当前版本/owner/维度/状态/更新时间。

### 2.3 `intelligence.metric_version`（指标口径版本）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| metric_id | uuid FK → metric.id | |
| semver | varchar(16) | 口径业务版本号，如 `v1.2`；与 `metric_id` 唯一（不复用乐观锁 `version`） |
| definition | text | 口径定义文本（如「销售额 - 广告费 - 成本 - 物流 - 退款」） |
| formula | jsonb NULL | 机器可读定义/公式（dbt model ref、表达式、参数） |
| source_model | varchar(128) | dbt/物化视图模型名，如 `int_site_profit_v12` |
| source_caliber_version_id | uuid NULL | 逻辑引用 `finance.caliber_version.id`（`subject IN ('profit','commission')` 的财务指标必填，口径须镜像财务版本） |
| dimensions | text[] | 维度 |
| permissions | jsonb | 数据权限/脱敏策略 `{site_scope_required:true, role_visibility:[...], masking:[]}` |
| lineage | jsonb | 血缘摘要 `[{type:"table"|"metric"|"event", ref, field?, note?}]`（明细见 `metric_version_lineage`） |
| status | varchar(16) | `draft`（草稿）/ `active`（生效）/ `archived`（归档） |
| effective_from / effective_to | date NULL | 生效区间 |
| published_by / published_at | uuid / timestamptz NULL | 发布留痕 |
| change_note | text NULL | 变更说明 |
| created_by / created_at / updated_at | uuid / timestamptz | 审计 |
| version | integer | 乐观锁（每次更新 +1，与业务版本 `semver` 区分） |

- 唯一索引：`(metric_id, semver)`；部分唯一 `(metric_id) WHERE status='active'`；索引 `(status)`。
- 发布新版本：旧 `active` 版本置 `archived`，新版本 `active`，更新 `metric.current_version_id`；历史指标结果/报告保留当时引用的 `metric_version_id`，不覆盖历史。
- 财务口径门禁：`subject IN ('profit','commission')` 的指标只能映射财务域已发布的 `caliber_version`（`source_caliber_version_id` 必填，且 `definition`/`formula` 与财务口径一致）；创建/发布需同时具备 `finance:caliber` 或由财务口径同步任务写入，数据域不得独立改写财务口径。

### 2.4 `intelligence.metric_version_lineage`（指标版本血缘节点）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| metric_version_id | uuid FK | 指标版本 |
| sort | integer | 顺序（前端血缘 Steps） |
| upstream_type | varchar(24) | `source_table` / `source_event` / `metric` / `model` |
| upstream_ref | varchar(256) | 如 `trade.sales_order`、`marketing.ad_metric_fact`、`净利润` |
| description | varchar(256) NULL | 说明（如「源业务域只读引用 · 语义层加工」） |
| created_at | timestamptz | |

- 说明：前端「查看血缘」抽屉按 `sort` 展示。

### 2.5 `intelligence.data_permission_policy`（数据权限映射）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| role | varchar(64) | 角色（如 `运营` / `管理层` / `财务`）或 `*` |
| site_scope_mode | varchar(16) | `own_sites`（按用户站点范围）/ `all_sites` / `none` |
| metric_visibility | jsonb | 可见指标/主题，如 `{include:["*"], exclude:["salary"]}` 或明细 |
| dimension_masks | jsonb | 维度脱敏/隐藏规则 `[{dimension:"customer_email", policy:"hide"|"mask"}]` |
| row_filter | jsonb NULL | 附加过滤（如只读本站点数据） |
| enabled | boolean | |
| updated_by / created_at / updated_at | | |
| version | integer | 乐观锁 |

- 唯一索引：`(role)`；查询时与用户站点范围一起裁剪；越权返回 `403 INTELLIGENCE_SCOPE_DENIED` 或字段隐藏/脱敏（不返回越权数据）。

### 2.6 `intelligence.dashboard_config`（看板配置）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(64) UNIQUE | `executive`（经营看板）/ `funnel`（站内漏斗）等 |
| name | varchar(128) | 名称 |
| default_filters | jsonb | 默认筛选（period/site/date/channel） |
| widgets | jsonb | 卡片/图表布局与指标引用 |
| owner | varchar(64) | owner |
| status | varchar(16) | `active` / `draft` |
| created_at / updated_at | | |
| version | integer | 乐观锁 |

### 2.7 `intelligence.analytics_snapshot`（分析快照/读模型缓存）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| snapshot_type | varchar(32) | `site_performance` / `gmv_trend` / `funnel` / `ad_performance` / `profit_summary` |
| store_id | uuid NULL | 站点（站点级快照如 `site_performance` 必填；仅公司级汇总可空，且不得包含站点级明细） |
| period | varchar(16) NULL | 期间/窗口标识（如 `2026-11`、`7d`） |
| as_of | timestamptz | 数据截止时间 |
| data_range | jsonb | `{start, end}` |
| sample_size | integer NULL | 样本量（天数/记录数） |
| caliber_version | varchar(32) NULL | 口径/语义层版本 |
| completeness | varchar(16) | `complete` / `partial` / `delayed` |
| payload | jsonb | 预聚合结果（KPI/趋势/漏斗/排名） |
| refreshed_at | timestamptz | |
| created_at | timestamptz | |

- 索引：`(snapshot_type, store_id, period, as_of desc)`；用于看板读模型缓存；真实来源为只读副本物化视图/语义查询，本表可按 TTL 重建。
- 站点隔离：站点级快照（`site_performance`/`gmv_trend`/`funnel`/`ad_performance`/`profit_summary`）强制 `store_id NOT NULL` 并按 `store_id` 做 RLS/权限裁剪；用户/授权站点范围结果由 API 按 `allowed_sites` 对站点级快照求和控制，不使用全局汇总快照做子集重算；全局汇总快照仅允许 `site_scope=all` 用户访问且不含站点级明细；物化视图与快照禁止绕过 API 直接暴露。

### 2.8 `intelligence.semantic_query_audit`（语义查询审计）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 查询 ID（对外 `query_id`） |
| user_id | uuid | 查询人 |
| role | varchar(64) | 角色 |
| site_scope | jsonb | 查询时的站点范围（UUID 列表/`all`） |
| question | text | 用户原问题 |
| normalized_question | text NULL | 规范化问题 |
| intent | varchar(64) NULL | 解析意图（如 `metric_compare` / `attribution` / `semantic_qa`） |
| metric_codes | text[] | 涉及指标 |
| metric_version_ids | uuid[] | 使用的指标版本 |
| filters | jsonb | 站点/期间/维度筛选 |
| permission_result | jsonb | 权限裁剪结果 `{allowed_sites, hidden_dimensions, masked_fields}` |
| result_summary | jsonb | 返回指标卡/结果摘要 |
| answer | text NULL | AI 结论/建议 |
| evidence | text NULL | 依据（语义层版本、时间范围、样本量） |
| confidence | numeric(9,6) NULL | 置信度（0–1，API 字符串小数） |
| model_version / prompt_version | varchar(64) NULL | |
| agent_run_id | uuid NULL | 逻辑引用 Agent 运行 |
| status | varchar(16) | `success` / `denied` / `failed` |
| error_code | varchar(64) NULL | |
| latency_ms | integer NULL | 查询耗时 |
| cost_usd | numeric(12,6) NULL | 模型/查询成本（如有） |
| created_at | timestamptz | |

- 索引：`(user_id, created_at desc)`、`(status)`；**每次语义问答必须写审计**（包括权限拒绝）；问题/结果涉及 PII 按规范脱敏。

### 2.9 `intelligence.report`（保存的报告）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| title | varchar(256) | 报告标题 |
| question | text | 原问题 |
| query_audit_id | uuid NULL FK → semantic_query_audit.id | 来源查询 |
| metric_cards | jsonb | 指标卡结果快照（variance/delta 等） |
| answer | text | AI 结论/建议 |
| evidence | text | 依据与口径版本 |
| confidence | numeric(9,6) NULL | 置信度 |
| visible_site_ids | uuid[] NOT NULL DEFAULT '{}' | 可见站点集合：保存时固化来源查询实际结果站点集合与创建者 `allowed_sites` 的交集（无站点则空数组，不允许 NULL/空数组视为无限范围） |
| created_by / updated_by | uuid | 审计 |
| created_at / updated_at | timestamptz | 审计 |
| status | varchar(16) | `active` / `archived` |
| version | integer | 乐观锁 |

- 索引：`(created_by, created_at desc)`；当前不支持共享：仅创建人或管理员可见；保存时必须复用查询详情访问校验并固化来源查询实际结果站点与当前 `allowed_sites` 的交集为 `visible_site_ids`；读取时校验该集合是当前用户 `allowed_sites` 的子集，否则 `403 INTELLIGENCE_SCOPE_DENIED`（不泄露存在性时返回 `404`）。

### 2.10 `intelligence.insight`（经营洞察/异常建议）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| store_id | uuid NULL | 站点（全局可空） |
| period | varchar(16) NULL | 期间/窗口 |
| metric_codes | text[] | 关联指标 |
| severity | varchar(16) | `info` / `warning` / `critical` |
| title | varchar(256) | 标题 |
| conclusion | text | 结论/建议（只读） |
| evidence | jsonb | 依据：`{semantic_version, data_range, sample_size, refs[]}` |
| confidence | numeric(9,6) NULL | 置信度 |
| data_range | jsonb | `{start,end}` |
| sample_size | integer NULL | |
| caliber_version | varchar(32) NULL | 口径版本 |
| source | varchar(16) | `agent` / `rule` |
| agent_run_id | uuid NULL | |
| status | varchar(16) | `active` / `archived`（系统生命周期，全局） |
| created_at / updated_at | timestamptz | 审计 |

- 索引：`(store_id, created_at desc)`、`(status)`；只读建议，不自动执行任何动作。用户级确认/忽略状态见 `insight_user_state`，不写全局 `insight` 行。

### 2.12 `intelligence.insight_user_state`（洞察用户状态）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| insight_id | uuid FK → insight.id | 洞察 |
| user_id | uuid | 用户（逻辑引用 platform.user） |
| status | varchar(16) | `active`（未读）/ `acknowledged`（已确认/已读）/ `dismissed`（已忽略） |
| acknowledged_at / ack_note | timestamptz / text NULL | 确认留痕 |
| dismissed_at / dismiss_reason | timestamptz / text NULL | 忽略留痕 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer | 乐观锁 |

- 唯一索引：`(insight_id, user_id)`；用户只能读写自己的状态，管理员只读汇总；`insight.status` 为系统归档状态，不受用户确认/忽略影响。

### 2.11 只读模型 / 物化视图（由 dbt/视图维护，非业务表）

| 读模型 | 说明 | 主要字段 |
|---|---|---|
| `intelligence.mv_site_performance` | 站点经营表现（看板/排名） | `store_id, store_code, operator_id, operator_name, period/date, gmv, orders, ad_spend, roas, net_profit, rank` |
| `intelligence.mv_gmv_daily` | GMV 日趋势（含上期） | `store_id, stat_date, gmv, prev_gmv, orders` |
| `intelligence.mv_funnel_daily` | 站内漏斗 | `store_id, stat_date, channel, step(visit/add_to_cart/order/pay), count, rate, prev_count` |
| `intelligence.mv_ad_performance` | 广告表现（复盘/看板/归因） | 来自 `marketing.ad_metric_fact` 聚合：`store_id, platform, ad_account_id, stat_date, granularity, stat_hour, attribution_window, region_code, campaign_id, campaign_name, adset_id, adset_name, ad_id, ad_name, creative_asset_id, creative_name, spu_id, spend_amount, impressions, clicks, conversions, roas, currency, currency_usd_rate`；聚合前必须按统一 `granularity` 过滤并按口径折算 USD |
| `intelligence.mv_profit_summary` | 财务利润只读汇总（口径版本化） | `store_id, period, sales, ad_spend, cost, logistics, refund, net_profit, caliber_version` |

- 说明：以上为只读模型，不存回源业务域；可由 Postgres 只读副本 + 物化视图实现，运维刷新由 dbt/调度任务；F16 语义问答通过这些模型/查询 API 取数。

### 2.13 `intelligence.outbox_events` / `intelligence.event_inbox`

Outbox/Inbox 表结构按 `../../data-model-conventions.md` 通用约定建表；生产事件清单见 `./api-design.md`。消费方以 `intelligence.event_inbox(event_id 唯一)` 去重后刷新只读模型/快照（通过数据管道，不回写业务域）。

---

---

## 3. 待确认项

1. 首批指标范围与 owner（OQ-11）：本文已给 GMV/净利润/广告费/提成等示例，需数据组/财务确认指标清单与版本发布流程。
2. 看板读模型是基于只读副本物化视图还是预聚合快照表：本文保留 `analytics_snapshot` 作为缓存/降级，生产实现由 dbt 物化视图 + 查询 API 决定。
3. 漏斗数据来源（站内埋点/Shopify 流量/广告渠道回传）与归因窗口（当前示例 7 天）需数据/产品确认。
4. 语义问答是否同步返回还是走 Agent 异步流式：MVP 可同步（限时）；长/复杂问题走 Agent `POST /api/v1/agent/conversations/{id}/messages` 并流式回传。
5. 数据权限策略与 Keycloak 角色映射、站点范围的优先级需平台/安全确认；默认从严（按站点 + 角色双重裁剪）。
6. 数据域是否直接读取营销 `ad_metric_fact` 作为归因事实（当前仅只读副本/物化视图聚合）；跨域读副本的同步延迟与 SLA 待定义。
