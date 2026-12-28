# 数据域（Intelligence）API 设计

> 位置：`spec/domains/intelligence/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿
> 关联：`../../prd.md`（F14、F16、US-14）、`../../domain-module-design.md`（4.6）、`../../agent-design.md`（5.5 Intelligence Agent 子图、8 上下文与 RAG）、`../../ui-draft/page-designs.md`（3.7 数据域）、`../../api-conventions.md`、`./data-model-design.md`
> 前端页面：`frontend/src/pages/intelligence.tsx`
> 说明：本文定义 `/api/v1/intelligence` API 接口、JSON 数据格式、错误码、事件与页面动作映射；表结构见 `./data-model-design.md`；通用 API 约定见 `../../api-conventions.md`。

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

## 2. 关键数据结构

### 2.1 指标卡片与证据（统一）

```json
{
  "key": "roas",
  "label": "ROAS",
  "value": "1.9",
  "unit": "ratio",
  "delta": "-0.180",
  "delta_type": "pct"
}
```

```json
{
  "evidence": "语义层 v1.2 · 2026-11-11..18 · 样本 7 天",
  "caliber_version": "v1.2",
  "data_range": { "start": "2026-11-11", "end": "2026-11-18" },
  "sample_size": 7,
  "permissions_applied": { "allowed_sites": ["uuid-s01"], "hidden_dimensions": [] }
}
```

### 2.2 权限裁剪规则

- 所有看板/漏斗/语义查询必须先按 `data_permission_policy` + 用户站点范围计算 `allowed_sites`，查询只取授权站点；越权站点参数直接忽略或 `403 INTELLIGENCE_SCOPE_DENIED`（写审计）。
- 访问控制：`GET /semantic/queries` 默认仅返回当前用户记录（审计/管理员角色例外）；`GET /semantic/queries/{query_id}` 校验 `user_id` 为当前用户或具备审计权限，并校验历史结果站点集合是当前用户 `allowed_sites` 的**子集**（用户站点权限收缩后不得返回已无权限站点数据），否则 `403 INTELLIGENCE_SCOPE_DENIED` 或 `404`。报告当前不支持共享：仅创建人或管理员可见，`GET /reports/{id}` 校验创建人/管理员且 `visible_site_ids` 是当前用户 `allowed_sites` 的子集（保存报告时固化创建者站点 UUID 集合，空值不得视为无限范围），越权不返回内容。
- 返回结果中不允许出现未授权站点数据（`analytics_snapshot` 的全局快照也不得包含站点级明细，须按 `allowed_sites` 重新裁剪/聚合）；敏感维度按策略隐藏/脱敏；不返回行级原始 PII。
- 数据不足/延迟：在 `meta` 中标注 `completeness`（`complete/partial/delayed`）、`as_of`、`data_range`、`sample_size`，结论不给出过度确定判断。

---

---

## 3. API 接口（`/api/v1/intelligence`）

### 3.1 经营分析（看板/漏斗）

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/dashboards/executive` | 经营看板（KPI/趋势/站点排名/经营建议） | `intelligence:read` | `period`（如 `2026-11` 或 `7d`）、`store_id?` | KPI、gmv_trend、site_performance（含 rank）、ranking、insight（AI 建议）、meta |
| GET | `/dashboards/funnel` | 站内漏斗 | `intelligence:read` | `store_id?,date_from,date_to,channel?,compare=prev_period` | steps（count/rate/delta/previous_count）、kpi、meta（口径/归因窗口/样本量） |
| GET | `/dashboards/funnel/drill` | 漏斗下钻明细 | `intelligence:read` | 同筛选 + `step` + `dimension`（product/channel/time） | 下钻维度列表/明细（按权限裁剪） |
| GET | `/insights` | 经营洞察列表（含当前用户确认/忽略状态） | `intelligence:read` | `store_id?,period?,status?,severity?,page,page_size` | 分页洞察（标题/结论/证据/置信度/样本/口径 + `user_state`） |
| POST | `/insights/{id}/actions/acknowledge` | 确认/阅读洞察（仅当前用户状态） | `intelligence:read` | `{note?, version?}` | `insight_user_state` 置 `acknowledged` + `ack_note`，不修改全局洞察 |
| POST | `/insights/{id}/actions/dismiss` | 忽略洞察（仅当前用户状态） | `intelligence:read` | `{reason?, version?}` | `insight_user_state` 置 `dismissed` + `dismiss_reason`，不修改全局洞察 |
| POST | `/dashboards/executive/actions/export` | 导出看板 | `export:data` + `intelligence:export` | `{period,store_id?,format:"xlsx"|"pdf"}` | `202 {task_id,status:"queued",poll_url}`（任务记录 `created_by`/站点范围） |
| POST | `/dashboards/funnel/actions/export` | 导出漏斗 | `export:data` + `intelligence:export` | 同筛选 + format | `202 {task_id,status:"queued",poll_url}` |
| GET | `/tasks/{task_id}` | 数据域异步任务进度（导出等；仅任务创建人或管理员且站点范围为任务范围子集） | `intelligence:read` | — | `{task_id,status,progress,error_code?,error_message?,retryable,result?}`；越权 `403`/`404` 并审计 |

**`GET /dashboards/executive` 响应示例（节选，对应前端页面）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "period": "2026-11",
    "store_scope": ["uuid-s01", "uuid-s02", "uuid-s03"],
    "kpis": [
      { "key": "gmv", "label": "GMV", "value": "300000.00", "unit": "currency", "delta": "0.061", "delta_type": "pct" },
      { "key": "orders", "label": "订单", "value": "18420", "unit": "count", "delta": "0.050", "delta_type": "pct" },
      { "key": "ad_spend", "label": "广告花费", "value": "102000.00", "unit": "currency", "delta": "0.084", "delta_type": "pct" },
      { "key": "roas", "label": "ROAS", "value": "2.1", "unit": "ratio", "delta": "-0.2", "delta_type": "abs" },
      { "key": "net_profit", "label": "净利润", "value": "63500.00", "unit": "currency", "delta": "-0.023", "delta_type": "pct" }
    ],
    "gmv_trend": [
      { "date": "2026-11-12", "gmv": "38000.00", "prev_gmv": "35000.00" },
      { "date": "2026-11-18", "gmv": "45000.00", "prev_gmv": "44000.00" }
    ],
    "site_performance": [
      { "store_id": "uuid-s01", "store_code": "S01", "operator_name": "张三", "gmv": "120000.00", "orders": 7360, "ad_spend": "41000.00", "roas": "2.3", "net_profit": "25800.00", "rank": 1 }
    ],
    "insight": {
      "id": "uuid-insight-1",
      "title": "经营建议",
      "conclusion": "S02 ROAS 1.9 低于站点均值，建议优先复盘 Meta 素材 A 点击率；S01 净利润领先但广告费占比 34%。",
      "confidence": "0.81",
      "evidence": { "semantic_version": "v1.2", "data_range": { "start": "2026-11-01", "end": "2026-11-18" }, "sample_size": 18 },
      "source_agent": "Intelligence Agent"
    },
    "meta": {
      "semantic_version": "v1.2",
      "as_of": "2026-11-18T11:00:00Z",
      "completeness": "complete",
      "read_only": true
    }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`GET /dashboards/funnel` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "filters": { "store_id": null, "date_from": "2026-11-12", "date_to": "2026-11-18", "channel": null, "compare": "prev_period" },
    "kpis": [
      { "key": "visits", "label": "访问", "value": "120000", "delta": "0.032", "delta_type": "pct" },
      { "key": "conversion_rate", "label": "转化率", "value": "0.048000", "delta": "-0.002000", "delta_type": "abs" }
    ],
    "steps": [
      { "step": "visit", "label": "访问", "count": 120000, "rate": null, "delta": "0.032", "delta_type": "pct", "previous_count": 116280 },
      { "step": "add_to_cart", "label": "加购", "count": 18000, "rate": "0.150000", "delta": "0.018", "delta_type": "pct", "previous_count": 17682 },
      { "step": "order", "label": "下单", "count": 6200, "rate": "0.344444", "delta": "-0.021", "delta_type": "pct", "previous_count": 6333 },
      { "step": "pay", "label": "支付", "count": 5800, "rate": "0.935484", "delta": "-0.019", "delta_type": "pct", "previous_count": 5912 }
    ],
    "meta": { "semantic_version": "v1.2", "attribution_window": "7d", "sample_size": 7, "as_of": "2026-11-18T11:00:00Z", "completeness": "complete", "read_only": true }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.2 指标口径 / 语义层

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/metrics` | 指标列表（按用户角色 `data_permission_policy.metric_visibility` include/exclude 过滤） | `intelligence:read` | `subject,status,owner,q,page,page_size` | 分页指标（指标/口径版本/owner/维度/状态/更新时间）；被 exclude 的指标不返回 |
| POST | `/metrics` | 新增指标草稿（`semver` 默认 `v0.1`；`subject IN ('profit','commission')` 需 `finance:caliber` 或财务同步凭证） | `intelligence:metric_write` + 财务指标需 `finance:caliber` | `{code, name, subject, description, owner, unit, allowed_dimensions, definition, formula?, source_model, source_caliber_version_id?, semver?, dimensions, permissions, lineage?}`（`source_model`/`dimensions`/`permissions` 必填；财务指标 `source_caliber_version_id` 必填且指向 active 财务口径） | `201 metric + metric_version(draft)`；越权 `403 INTELLIGENCE_METRIC_OWNER_FORBIDDEN` |
| GET | `/metrics/{id}` | 指标详情/口径/血缘（应用 `metric_visibility` 过滤） | `intelligence:read` | `semver`（可选，默认 `current`） | 指标 + `current_version`（含 `semver`）+ lineage 节点 + 历史版本摘要 + 权限说明；被 exclude 的指标 `403`/`404` |
| GET | `/metrics/{id}/versions` | 版本历史（应用 `metric_visibility` 过滤） | `intelligence:read` | — | 版本列表（`semver`/状态/生效区间/发布人/变更说明）；被 exclude 的指标不返回 |
| GET | `/metrics/{id}/lineage` | 血缘图（应用 `metric_visibility` 过滤） | `intelligence:read` | `version_id?` | 血缘节点/边（Steps 数据）；被 exclude 的指标 `403`/`404` |
| POST | `/metrics/{id}/versions` | 新建口径版本草稿（`subject IN ('profit','commission')` 需 `finance:caliber` 或财务同步凭证） | `intelligence:metric_write` + 财务指标需 `finance:caliber` | `{semver, definition, formula, source_model, source_caliber_version_id?, dimensions, permissions, lineage, change_note}`（财务指标 `source_caliber_version_id` 必填且 active） | `201 metric_version`（`draft`，`semver` 与 `metric_id` 唯一）；越权 `403 INTELLIGENCE_METRIC_OWNER_FORBIDDEN` |
| POST | `/metrics/{id}/versions/{version_id}/actions/publish` | 发布版本 | `intelligence:metric_publish` | `{note?, effective_from?}` | 版本 `active`、旧版本归档、更新 `metric.current_version_id` + 时间线；`subject IN ('profit','commission')` 需同时具备 `finance:caliber` 或由财务口径同步任务发起，且 `source_caliber_version_id` 对应 `finance.caliber_version` 已发布版本 |
| POST | `/metrics/{id}/versions/{version_id}/actions/archive` | 归档版本（不可归档当前 active 版本；需先激活替代版本或用新版本发布） | `intelligence:metric_publish` | `{note, version}` | 非当前 active 版本 `archived`；active 版本返回 `422 INTELLIGENCE_METRIC_INVALID_STATE`，归档后不出现 current 指向已归档版本 |
| GET | `/metrics/{id}/lineage` | 血缘图 | `intelligence:read` | `version_id?` | 血缘节点/边（Steps 数据） |
| GET | `/permission-policies` | 数据权限策略 | `intelligence:read`（管理员） | `role` | 策略列表 |
| PUT | `/permission-policies/{role}` | 维护数据权限策略 | `intelligence:policy_manage` | 策略字段 | 更新后的策略 |

**`GET /metrics` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [
      {
        "id": "uuid-metric-gmv",
        "code": "gmv",
        "name": "GMV",
        "subject": "business",
        "owner": "数据组",
        "allowed_dimensions": ["site", "period"],
        "unit": "currency",
        "current_version": { "id": "uuid-mv-gmv-12", "semver": "v1.2", "status": "active" },
        "status": "active",
        "updated_at": "2026-11-18T10:00:00Z"
      },
      {
        "id": "uuid-metric-net-profit",
        "code": "net_profit",
        "name": "净利润",
        "subject": "profit",
        "owner": "财务",
        "allowed_dimensions": ["site", "period"],
        "unit": "currency",
        "current_version": { "id": "uuid-mv-np-12", "semver": "v1.2", "status": "active" },
        "status": "active",
        "updated_at": "2026-11-18T10:00:00Z"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 4,
    "has_next": false
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

**`GET /metrics/{id}` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-metric-net-profit",
    "code": "net_profit",
    "name": "净利润",
    "subject": "profit",
    "owner": "财务",
    "unit": "currency",
    "allowed_dimensions": ["site", "period"],
    "status": "active",
    "current_version": {
      "id": "uuid-mv-np-12",
      "semver": "v1.2",
      "source_caliber_version_id": "uuid-caliber-profit-v12",
      "definition": "销售额 - 广告费 - 成本 - 物流 - 退款",
      "status": "active",
      "effective_from": "2026-11-01",
      "published_by": "uuid-finance-owner",
      "published_at": "2026-11-18T10:00:00Z"
    },
    "lineage_nodes": [
      { "sort": 0, "upstream_type": "source_table", "upstream_ref": "trade.sales_order", "description": "订单支付额" },
      { "sort": 1, "upstream_type": "source_table", "upstream_ref": "marketing.ad_metric_fact", "description": "广告花费" },
      { "sort": 2, "upstream_type": "source_table", "upstream_ref": "finance.cost_entry", "description": "成本/物流" },
      { "sort": 3, "upstream_type": "source_table", "upstream_ref": "trade.refund", "description": "退款" }
    ],
    "permissions": { "site_scope_required": true, "role_visibility": ["财务", "管理层"], "masking": [] }
  },
  "request_id": "req_...",
  "trace_id": "..."
}
```

### 3.3 语义问答与报告

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| POST | `/semantic/queries` | 提交语义问答（只读，经语义层） | `intelligence:query` | `{question, site_ids?, period?/date_range?, context?}` | `{query_id, status, metrics[], answer, evidence{...}, confidence, drill_links[], agent_run_id?, model_version, prompt_version}`；写入 `semantic_query_audit` |
| GET | `/semantic/queries` | 当前用户查询历史/记录 | `intelligence:read` | `page,page_size,status` | 分页历史（仅当前用户；管理员/审计角色可查全部）；问题/时间/状态/证据摘要 |
| GET | `/semantic/queries/{query_id}` | 查询结果详情（可复现/下钻） | `intelligence:read` | — | 问题、指标卡、结论、依据、权限裁剪说明、下钻链接；仅本人/审计角色，且校验站点范围 |
| POST | `/semantic/queries/{query_id}/actions/save-report` | 保存为报告（复用查询详情访问校验：仅本人/审计角色，且查询结果站点集合为当前 `allowed_sites` 子集） | `intelligence:report_save` | `{title}` | `201 report`；`visible_site_ids` 固化为来源查询实际结果站点集合（与保存时 `allowed_sites` 交集，空数组视为无权） |
| GET | `/reports` | 报告列表（仅本人/管理员） | `intelligence:read` | `page,page_size` | 分页报告（仅创建人或管理员可见） |
| GET | `/reports/{id}` | 报告详情 | `intelligence:read` | — | 报告内容（含依据/口径版本）；校验创建人或管理员与 `visible_site_ids` 站点范围 |
| DELETE | `/reports/{id}` | 归档报告 | `intelligence:report_save` | — | 204（软归档；仅创建人/管理员） |

**`POST /semantic/queries` 请求/响应示例**

```json
// Request
{
  "question": "S01 最近 7 天 ROAS 下降的原因是什么？",
  "site_ids": ["uuid-s01"],
  "date_range": { "from": "2026-11-11", "to": "2026-11-18" }
}
// Response data
{
  "query_id": "uuid-query-1",
  "status": "success",
  "metrics": [
    { "key": "roas", "label": "ROAS", "value": "1.9", "delta": "-0.180", "delta_type": "pct" },
    { "key": "ad_spend", "label": "花费", "value": "12400.00", "currency": "USD", "delta": "0.120", "delta_type": "pct" },
    { "key": "conversions", "label": "转化", "value": "182", "delta": "-0.090", "delta_type": "pct" }
  ],
  "answer": "素材 A 点击率下降；Meta 账户 B 花费上升；客单价持平。",
  "evidence": {
    "semantic_version": "v1.2",
    "data_range": { "start": "2026-11-11", "end": "2026-11-18" },
    "sample_size": 7,
    "permissions_applied": { "allowed_sites": ["uuid-s01"], "hidden_dimensions": [] },
    "metrics_versions": { "roas": "v1.1", "ad_spend": "v1.1", "conversions": "v1.0" }
  },
  "confidence": "0.86",
  "drill_links": [
    { "label": "下钻素材", "type": "ad_review", "href": "/marketing-review?spu_id=..." },
    { "label": "查看订单", "type": "orders", "href": "/trade-orders?store_id=..." }
  ],
  "agent_run_id": "uuid-run-semantic-1",
  "model_version": "gpt-x-2026-11",
  "prompt_version": "semantic_qa@1.2.0"
}
```

- 错误：权限不足/越权站点 `403 INTELLIGENCE_SCOPE_DENIED`（仍写审计 `status=denied`）；问题无法解析 `422 INTELLIGENCE_QUESTION_UNSUPPORTED`；语义层/模型不可用 `503 INTELLIGENCE_DEPENDENCY_UNAVAILABLE`；数据不足时正常返回并在 `evidence`/`completeness` 标注 `partial`/样本量，不给过度结论。

---

---

## 4. 错误码（域内）

| 错误码 | HTTP | 含义 |
|---|---|---|
| `INTELLIGENCE_SCOPE_DENIED` | 403 | 站点/角色权限不足，越权查询（审计） |
| `INTELLIGENCE_METRIC_NOT_FOUND` | 404 | 指标不存在 |
| `INTELLIGENCE_METRIC_DUPLICATE` | 409 | 指标编码重复 |
| `INTELLIGENCE_METRIC_VERSION_NOT_FOUND` | 404 | 指标版本不存在 |
| `INTELLIGENCE_METRIC_VERSION_DUPLICATE` | 409 | 版本号重复 |
| `INTELLIGENCE_METRIC_INVALID_STATE` | 422 | 版本状态不允许发布/归档 |
| `INTELLIGENCE_METRIC_OWNER_FORBIDDEN` | 403 | 非财务口径 owner 尝试创建/发布 `profit`/`commission` 指标 |
| `INTELLIGENCE_QUERY_NOT_FOUND` | 404 | 语义查询记录不存在 |
| `INTELLIGENCE_QUESTION_UNSUPPORTED` | 422 | 问题无法解析/超出语义层范围 |
| `INTELLIGENCE_REPORT_NOT_FOUND` | 404 | 报告不存在 |
| `INTELLIGENCE_INSIGHT_NOT_FOUND` | 404 | 洞察不存在 |
| `INTELLIGENCE_DEPENDENCY_UNAVAILABLE` | 503 | 语义层/模型/只读副本暂不可用 |
| `INTELLIGENCE_DATA_INCOMPLETE` | 422（可选） | 数据未就绪（看板通常降级标注而非报错） |

---

---

## 5. 事件（Outbox，生产/消费）

| 事件 | 方向 | payload 关键字段 |
|---|---|---|
| `intelligence.metric.version_published` | 生产 | `metric_id, metric_code, version_id, semver, owner, effective_from` |
| `intelligence.semantic_query.executed` | 生产 | `query_id, user_id, metric_codes, status, latency_ms, confidence, agent_run_id?`（审计摘要，不含 PII） |
| `intelligence.insight.created` | 生产 | `insight_id, store_id, severity, metric_codes, confidence, data_range, sample_size` |
| `intelligence.report.saved` | 生产 | `report_id, query_id, created_by` |
| `intelligence.dashboard.snapshot_refreshed` | 生产（可选） | `snapshot_type, store_id?, as_of, completeness` |
| `trade.order.received` / `trade.order.status_changed` / `trade.order.shipped` / `trade.refund.executed` / `marketing.ad.metrics_synced` / `finance.profit.calculated` | 消费 | 刷新只读副本/物化视图或分析快照（经数据管道，非本域直接写业务表；按 `event_id` 写入 `intelligence.event_inbox` 去重） |

- 幂等键示例：`metric.version_published:{version_id}`、`semantic_query.executed:{query_id}`、`insight.created:{insight_id}`；消费事件按 `event_id` 幂等。

---

---

## 6. 页面动作 ↔ API 映射

| 前端动作 | 页面 | API |
|---|---|---|
| 经营看板筛选/下钻/导出 | 经营看板 | `GET /dashboards/executive`、`POST /dashboards/executive/actions/export`、跳转订单/利润/漏斗 |
| 漏斗筛选/对比上期/下钻/导出 | 站内漏斗 | `GET /dashboards/funnel`、`GET /dashboards/funnel/drill`、`POST /dashboards/funnel/actions/export` |
| 提问 / 快捷提问 / 保存为报告 / 问 Agent | 语义问答 | `POST /semantic/queries`、`POST /semantic/queries/{id}/actions/save-report`、`POST /api/v1/agent/conversations`（带上下文） |
| 指标列表筛选 / 新增指标 / 发布版本 / 查看血缘 | 指标口径/语义层 | `GET /metrics`、`POST /metrics`、`POST /metrics/{id}/versions/{vid}/actions/publish`、`GET /metrics/{id}/lineage` |

---

---

## 7. 待确认项

1. 首批指标范围与 owner（OQ-11）：本文已给 GMV/净利润/广告费/提成等示例，需数据组/财务确认指标清单与版本发布流程。
2. 看板读模型是基于只读副本物化视图还是预聚合快照表：本文保留 `analytics_snapshot` 作为缓存/降级，生产实现由 dbt 物化视图 + 查询 API 决定。
3. 漏斗数据来源（站内埋点/Shopify 流量/广告渠道回传）与归因窗口（当前示例 7 天）需数据/产品确认。
4. 语义问答是否同步返回还是走 Agent 异步流式：MVP 可同步（限时）；长/复杂问题走 Agent `POST /api/v1/agent/conversations/{id}/messages` 并流式回传。
5. 数据权限策略与 Keycloak 角色映射、站点范围的优先级需平台/安全确认；默认从严（按站点 + 角色双重裁剪）。
6. 数据域是否直接读取营销 `ad_metric_fact` 作为归因事实（当前仅只读副本/物化视图聚合）；跨域读副本的同步延迟与 SLA 待定义。
