# 全域共享底座（Shared Foundation）API 设计

> 位置：`spec/domains/shared/api-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿（目标态 API；与 `platform` 旧路径的收敛与别名见 `README.md` / `./data-model-design.md` §7）
> 关联：`../../api-conventions.md`、`../../data-model-conventions.md`、`../../domain-module-design.md`、`../../agent-api-design.md`、`../platform/api-design.md`、`./data-model-design.md`
> 说明：本文定义 `/api/v1/shared` 的接口、JSON 数据格式、错误码、事件底座与内部共享契约；数据表见 `./data-model-design.md`；通用 API 约定（信封、鉴权、分页、幂等头、错误码格式等）见 `../../api-conventions.md`。除特别说明外，本文不重复通用约定。

---

## 1. 定位与范围

- `/api/v1/shared` 是**全域共享底座**的统一 API 前缀；共享底座不是业务域，不提供业务页面，也不拥有业务状态。
- 本 API 面向：
  1. 前端壳层/全局组件：启动数据（站点、字典）、全局文件上传/下载；
  2. 平台管理与运维：站点主数据维护、字典维护、操作审计查询、事件契约与 Outbox/Inbox 观测/重试；
  3. 业务域/Agent 运行时：通过**共享库/内部契约**使用编号、幂等、Outbox/Inbox、审计、文件关联（见 §8），不直连 `shared` 表，不跨 schema 写业务表。
- **不在此前缀下**：登录认证（`/api/v1/auth`，platform）、外部连接/审批/调度/迁移/Skill（`/api/v1/platform`）、Agent（`/api/v1/agent`）、各业务域接口（`/api/v1/product` 等）、工作台聚合（`/api/v1/workbench`）。
- 业务事件仍由各业务域以 `<domain>.<aggregate>.<event>` 命名并经 `shared.outbox_event` 投递；共享底座只提供承载、契约注册、Relay 与消费幂等，不重命名域事件。

---

## 2. 通用约定（shared 专用摘要）

### 2.1 基础

| 项 | 约定 |
|---|---|
| 前缀/版本 | `/api/v1/shared`；响应头 `X-API-Version: 1`；破坏性变更升 `/api/v2` |
| 认证 | 平台域 Keycloak OIDC：`Authorization: Bearer <access_token>`；共享底座不提供登录接口；内部服务接口用服务凭证（见 §8） |
| 响应信封 | 遵循 `api-conventions.md` §2.2：成功 `{code:"OK", message, data, request_id, trace_id}`；错误 `{code, message, details?, request_id, trace_id}` |
| 分页 | `page`（默认 1）、`page_size`（默认 20，最大 100）、`sort`（默认 `-created_at`）；响应 `{items, page, page_size, total, has_next}`；字典项为小集合可用 `items` 数组 + `total`（不分页；超过 100 项仍支持 `page/page_size`） |
| 过滤 | 字段名下划线；枚举多值逗号分隔（如 `status=active,disabled`）；时间用 `date_from`/`date_to`（UTC 日期边界或 RFC3339 时间） |
| 追踪 | `X-Request-Id`（可选）、响应头 `X-Request-Id`；响应体带 `request_id`/`trace_id` |
| 幂等 | 写接口支持 `Idempotency-Key`（§5）；创建/外部上传/事件类要求必带 |
| 并发 | 可变聚合带 `version`：请求 `If-Match: "<version>"` 或 body `version`；不一致 `409 VERSION_CONFLICT` |
| 站点上下文 | 站点字段统一 `store_id`；写/查站点数据必须命中用户 `site_scope`；越权 `403 SITE_SCOPE_DENIED` 并写审计 |
| 时间/金额 | 时间 `2026-11-18T10:20:00Z`（UTC ISO 8601）；日期 `2026-11-18`；金额字符串小数（本 API 基本不涉及业务金额） |
| 错误码 | shared 前缀 `SHARED_*`；通用码 `VALIDATION_ERROR`、`UNAUTHENTICATED`、`FORBIDDEN`、`SITE_SCOPE_DENIED`、`NOT_FOUND`、`VERSION_CONFLICT`、`IDEMPOTENCY_CONFLICT`、`RATE_LIMITED`、`INTERNAL_ERROR` 复用全局定义 |
| 缓存 | `GET /bootstrap`、`GET /dictionaries/{type}/items` 返回 `ETag`/`Cache-Control`；请求带 `If-None-Match` 命中返回 `304`（无响应体）；字典更新发 `shared.dictionary.updated` 事件并失效缓存 |

### 2.2 权限点

| 权限点 | 来源 | 用途 |
|---|---|---|
| 已登录（无额外权限点） | platform IAM 会话 | `GET /bootstrap`、`GET /stores`、`GET /stores/{id}`（按 `site_scope` 裁剪）、`GET /dictionaries`、`GET /dictionaries/{type}/items` |
| `platform:admin` | platform 权限点 | 站点写（新建/编辑/状态动作）、字典写、编号序列查看、事件契约管理、Outbox/Inbox 运维查询与重试 |
| `platform:file` | platform 权限点 | 文件预签名/完成/直传/删除；共享文件（`is_shared=true`）上传与读取；配合引用所属域写权限（`<domain>:write`）校验 |
| `platform:audit_read` | platform 权限点 | 审计日志查询（跨站需 `site_scope=all`）；查询/导出审计本身写审计 |
| `<domain>:read` / `<domain>:write` | 各域权限点（由业务域提供校验） | 文件业务关联的读/写：上传时若声明业务引用需对应域写权限；下载已关联文件需对关联实体具备读权限 |

- 写操作与越权拒绝均写 `shared.audit_log`；文件下载写 `shared.audit_log`（动作 `shared.file.download`）。
- 权限点定义仍在平台 IAM（`platform.role_permission`），共享底座不新建权限体系；若需独立 `shared:*` 权限点，见 §10 待确认项。

---

## 3. 关键数据结构

### 3.1 站点 `Store`

```json
{
  "id": "uuid-s01",
  "code": "S01",
  "name": "S01 美国站",
  "platform": "shopify",
  "primary_domain": "s01.example.com",
  "timezone": "America/Los_Angeles",
  "currency": "USD",
  "locale": "en-US",
  "status": "active",
  "settings": { "default_warehouse": "main" },
  "onboarded_at": "2026-10-01T00:00:00Z",
  "created_at": "2026-10-01T00:00:00Z",
  "updated_at": "2026-11-18T10:00:00Z",
  "created_by": "uuid-admin",
  "updated_by": "uuid-admin",
  "version": 2
}
```

### 3.2 字典类型 / 字典项

```json
{
  "type": { "code": "currency", "name": "币种", "is_system": true, "revision": 12 },
  "items": [
    { "id": "uuid-di-usd", "code": "USD", "label": "美元", "label_en": "US Dollar", "sort": 1, "ext": { "symbol": "$", "minor_unit": 2 }, "status": "active", "version": 1 },
    { "id": "uuid-di-eur", "code": "EUR", "label": "欧元", "label_en": "Euro", "sort": 2, "ext": { "symbol": "€", "minor_unit": 2 }, "status": "active", "version": 1 }
  ]
}
```

### 3.3 文件对象 `FileObject`

```json
{
  "id": "uuid-file-1",
  "store_id": "uuid-s01",
  "is_shared": false,
  "source_domain": "product",
  "purpose": "product_upload",
  "filename": "main.png",
  "mime_type": "image/png",
  "size_bytes": 1048576,
  "sha256": "9f2c...",
  "status": "pending_scan",
  "scan_status": "pending",
  "uploaded_by": "uuid-user",
  "expires_at": null,
  "created_at": "2026-11-18T10:20:00Z",
  "updated_at": "2026-11-18T10:20:10Z",
  "version": 2
}
```

> 不返回 `bucket`/`object_key` 给普通前端（仅元数据接口可按需返回 `bucket`/`key_prefix` 给管理端/内部服务）；下载走短时签名 URL。

### 3.4 操作审计 `AuditLog`

```json
{
  "id": 88231,
  "actor_type": "user",
  "actor_id": "uuid-user",
  "actor_name": "张三",
  "agent_run_id": null,
  "action": "product.listing.publish",
  "resource_type": "listing",
  "resource_id": "uuid-listing-1",
  "store_id": "uuid-s01",
  "result": "success",
  "reason_code": null,
  "diff": { "from": "not_published", "to": "published" },
  "ip": "10.0.0.12",
  "user_agent": "Mozilla/5.0 ...",
  "request_id": "req_01J...",
  "trace_id": "4bf92f35...",
  "created_at": "2026-11-18T10:20:00Z"
}
```

### 3.5 事件信封 `EventEnvelope`

与 `api-conventions.md` §3.1 保持一致，新增可选 `schema_version`（默认 1，与 `shared.event_contract` 对应）：

```json
{
  "event_id": "evt_01J8Z9ABCDEF...",
  "event_type": "trade.order.received",
  "schema_version": 1,
  "occurred_at": "2026-11-18T10:20:00Z",
  "producer": "trade",
  "aggregate_type": "sales_order",
  "aggregate_id": "uuid-so-8821",
  "store_id": "uuid-s01",
  "version": 1,
  "idempotency_key": "trade.order.received:uuid-so-8821:v1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "payload": { "order_id": "uuid-so-8821", "order_no": "SO-8821", "store_id": "uuid-s01" }
}
```

### 3.6 启动数据 `Bootstrap`

见 §4.1 响应示例。

---

## 4. API 接口

> 路径均在 `/api/v1/shared` 下（除非标注"内部"）。动作类接口遵循 `POST /resources/{id}/actions/{action}`；批量用 `POST /resources/actions/{action}`。

### 4.1 启动与站点

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/bootstrap` | 前端启动数据：授权站点 + 选定字典 | 已登录 | `store_id?`（校验在范围）、`dictionary_types?`（默认 `currency,country,timezone,unit,platform`） | `{server_time, stores[], selected_store_id?, dictionaries{type_code:[item]}}`；`ETag` |
| GET | `/stores` | 站点列表（按站点范围裁剪） | 已登录 | `status?, page, page_size` | 分页 `Store`；普通用户仅返回授权站点；`site_scope=all` 返回全部 |
| GET | `/stores/{id}` | 站点详情 | 已登录 + 站点范围 | — | `Store`；越权 `403 SITE_SCOPE_DENIED` |
| POST | `/stores` | 新建站点 | `platform:admin` | `{code, name, platform?, primary_domain?, timezone, currency, locale?, settings?, onboarded_at?}` | `201 Store`；`code`/`primary_domain` 重复 `409` |
| PATCH | `/stores/{id}` | 编辑站点（`code` 不可改） | `platform:admin` | `{name?, platform?, primary_domain?, timezone?, currency?, locale?, settings?, version}` | `Store`（`version+1`）；乐观锁冲突 `409 VERSION_CONFLICT` |
| POST | `/stores/{id}/actions/disable` | 停用站点（`active → disabled`） | `platform:admin` | `{reason?, version}` | `Store`（`disabled`）；已停用/归档 `422 SHARED_STORE_INVALID_STATE` |
| POST | `/stores/{id}/actions/enable` | 启用站点（`disabled → active`） | `platform:admin` | `{version}` | `Store`（`active`）；归档不可启用 |
| POST | `/stores/{id}/actions/archive` | 归档站点（`disabled → archived`，终态） | `platform:admin` | `{reason, version}` | `Store`（`archived`）；归档不改历史数据 |

**`GET /bootstrap` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "server_time": "2026-11-18T10:20:00Z",
    "selected_store_id": "uuid-s01",
    "stores": [
      { "id": "uuid-s01", "code": "S01", "name": "S01 美国站", "timezone": "America/Los_Angeles", "currency": "USD", "status": "active" },
      { "id": "uuid-s02", "code": "S02", "name": "S02 欧洲站", "timezone": "Europe/Berlin", "currency": "EUR", "status": "active" }
    ],
    "dictionaries": {
      "currency": [
        { "code": "USD", "label": "美元", "label_en": "US Dollar", "sort": 1, "ext": { "symbol": "$", "minor_unit": 2 } },
        { "code": "EUR", "label": "欧元", "label_en": "Euro", "sort": 2, "ext": { "symbol": "€", "minor_unit": 2 } }
      ],
      "country": [
        { "code": "US", "label": "美国", "label_en": "United States", "sort": 1, "ext": { "iso3": "USA", "phone_prefix": "+1" } }
      ]
    }
  },
  "request_id": "req_01J...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

> 说明：正式实现返回 `stores`、`selected_store_id`、`dictionaries`、`server_time`。`site_scope` 中未启用的站点不返回；`selected_store_id` 缺省为用户上次选择或第一个授权站点（若请求 `store_id` 越权返回 `403 SITE_SCOPE_DENIED`）。用户身份、角色、权限仍由 `GET /api/v1/auth/me`（platform）返回，避免重复来源。

**`POST /stores` 请求/响应示例**

```json
// Request
{
  "code": "S04",
  "name": "S04 英国站",
  "platform": "shopify",
  "primary_domain": "s04.example.com",
  "timezone": "Europe/London",
  "currency": "GBP",
  "locale": "en-GB",
  "settings": { "default_warehouse": "main" }
}
// 201 Response data
{
  "id": "uuid-s04",
  "code": "S04",
  "name": "S04 英国站",
  "platform": "shopify",
  "primary_domain": "s04.example.com",
  "timezone": "Europe/London",
  "currency": "GBP",
  "locale": "en-GB",
  "status": "active",
  "settings": { "default_warehouse": "main" },
  "created_at": "2026-11-18T10:20:00Z",
  "version": 1
}
```

- 错误：`SHARED_STORE_CODE_DUPLICATE`（409，`code` 已存在）、`SHARED_STORE_DOMAIN_DUPLICATE`（409，`primary_domain` 已存在）、`SHARED_STORE_NOT_FOUND`（404）、`SHARED_STORE_INVALID_STATE`（422）、`SHARED_STORE_CODE_IMMUTABLE`（422，PATCH 改 `code`）。
- 站点变更写 `shared.audit_log`、`shared.store.status_changed` 事件；`code` 不可变且永不重排/复用。

### 4.2 字典与参考数据

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/dictionaries` | 字典类型列表 | 已登录 | `status?`（默认 `active`） | `{items:[{code,name,description,is_system,status,item_count,updated_at}], total}` |
| GET | `/dictionaries/{type_code}/items` | 字典项列表 | 已登录 | `status?`（默认 `active`；`platform:admin` 可 `all`）、`q?`（匹配 code/label）、`page?/page_size?`（可选） | `{type:{code,name,revision}, items:[DictionaryItem]}`；`ETag`；未知类型 `404 SHARED_DICTIONARY_NOT_FOUND` |
| POST | `/dictionaries` | 新建字典类型 | `platform:admin` | `{code, name, description?}`（`is_system` 仅迁移/seed 可置 true） | `201 type`；重复 `409 SHARED_DICTIONARY_DUPLICATE` |
| POST | `/dictionaries/{type_code}/items` | 新增字典项 | `platform:admin` | `{code, label, label_en?, sort?, ext?, status?}` | `201 item`；重复 `409 SHARED_DICTIONARY_ITEM_DUPLICATE`；`type` 停用/不存在拒绝 |
| PATCH | `/dictionaries/{type_code}/items/{item_id}` | 编辑字典项（`code` 不可改） | `platform:admin` | `{label?, label_en?, sort?, ext?, status?, version}` | `item`（`version+1`）；改 `code` 或删系统项 `422 SHARED_DICTIONARY_ITEM_IMMUTABLE` |

**`GET /dictionaries/{type_code}/items` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "type": { "code": "currency", "name": "币种", "revision": 12 },
    "items": [
      { "id": "uuid-di-usd", "code": "USD", "label": "美元", "label_en": "US Dollar", "sort": 1, "ext": { "symbol": "$", "minor_unit": 2 }, "status": "active", "version": 1 }
    ]
  },
  "request_id": "req_01J...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

- 响应头：`ETag: "shared:dict:currency:12"`；`If-None-Match` 命中返回 `304`。
- 写操作后：递增字典 revision、失效 Redis 缓存、写 `shared.audit_log(action='shared.dictionary.update')`、发 `shared.dictionary.updated`。
- 约束：`code` 大小写/归一规则按字典类型（currency/country 大写、timezone 用 IANA 标准）；`ext` 不做跨字段强校验但按类型约定结构；系统内置项允许改 `label/label_en/sort/ext/status`，禁止删除/改 `code`。

### 4.3 文件对象

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| POST | `/files/presign` | 申请预签名上传（绑定类型/大小/引用） | `platform:file` + 引用域 `<domain>:write`（声明 `ref`/`domain` 时）；`is_shared=true` 需 `platform:admin` | `{filename, mime_type, size_bytes, purpose, store_id?, is_shared?, ref?:{domain, entity_type, entity_id, role?}}`（`is_shared=false` 时 `store_id` 必填） | `{file_id, upload_url, method:"PUT", expires_in, headers:{Content-Type}, max_bytes}`；`Idempotency-Key` 必带 |
| POST | `/files/complete` | 完成上传（服务端 HEAD 校验并进入扫描） | 上传人/原调用服务 + `platform:file` | `{file_id, sha256?}`（不得改写 presign 绑定的 `store_id/is_shared/ref`） | `FileObject`（`status=pending_scan`）；校验不通过 `413/415`；状态非 `pending_upload` → `409 SHARED_FILE_STATE_INVALID` |
| POST | `/files` | 小文件 multipart 直传（≤10MB，可配置） | 同 `presign` | `multipart/form-data`：`file`、`purpose`、`store_id`/`is_shared`、`ref_*` | `201 FileObject`（`pending_scan`） |
| GET | `/files/{id}` | 文件元数据 / 获取短时下载地址 | 站点范围 + 关联实体读权限（或上传人/`platform:admin`，共享文件需 `platform:file`/`platform:admin`） | `download=false|true`（默认 `false`） | `download=false`：`FileObject`（普通用户不返回 bucket/object_key）+ 可选 `links` 摘要；`download=true`：`{file, download:{url, expires_at}}` |
| POST | `/files/{id}/actions/delete` | 软删文件 | 上传人 + `platform:file`，或引用域写权限，或 `platform:admin` | `{reason, version?, force?}`（`force` 仅 `platform:admin`；有有效 `file_link` 且未 `force` → `409 SHARED_FILE_IN_USE`） | `FileObject`（`status=deleted`、`deleted_at`）；写审计；对象按生命周期异步清理 |

**`POST /files/presign` 请求/响应示例**

```json
// Request
{
  "filename": "main.png",
  "mime_type": "image/png",
  "size_bytes": 1048576,
  "purpose": "product_upload",
  "store_id": "uuid-s01",
  "is_shared": false,
  "ref": { "domain": "product", "entity_type": "spu", "entity_id": "uuid-spu-1001", "role": "main_image" }
}
// 200 Response data
{
  "file_id": "uuid-file-1",
  "upload_url": "https://storage.example.com/upload/tmp/...?...",
  "method": "PUT",
  "expires_in": 900,
  "headers": { "Content-Type": "image/png" },
  "max_bytes": 1048576
}
```

**`POST /files/complete` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "id": "uuid-file-1",
    "store_id": "uuid-s01",
    "is_shared": false,
    "source_domain": "product",
    "purpose": "product_upload",
    "filename": "main.png",
    "mime_type": "image/png",
    "size_bytes": 1048576,
    "sha256": "9f2c...",
    "status": "pending_scan",
    "scan_status": "pending",
    "uploaded_by": "uuid-user",
    "created_at": "2026-11-18T10:20:00Z",
    "updated_at": "2026-11-18T10:20:10Z",
    "version": 2
  },
  "request_id": "req_01J...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

**`GET /files/{id}?download=true` 响应示例**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "file": {
      "id": "uuid-file-1",
      "store_id": "uuid-s01",
      "is_shared": false,
      "source_domain": "product",
      "purpose": "product_upload",
      "filename": "main.png",
      "mime_type": "image/png",
      "size_bytes": 1048576,
      "status": "available",
      "scan_status": "passed",
      "created_at": "2026-11-18T10:20:00Z",
      "updated_at": "2026-11-18T10:21:00Z",
      "version": 4
    },
    "download": {
      "url": "https://cdn.example.com/files/...?X-Amz-Signature=...",
      "expires_at": "2026-11-18T10:26:00Z"
    }
  },
  "request_id": "req_01J...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

- 状态机与错误：`pending_upload → pending_scan → available | quarantined`；`pending_upload` 过期/未完成 → 清理 `deleted`；`download=true` 仅 `available` 可签发；`pending_upload`/`pending_scan` 返回 `409 SHARED_FILE_SCAN_PENDING`，`quarantined` 返回 `409 SHARED_FILE_QUARANTINED`（并写 `denied` 审计）；`deleted` → `404 SHARED_FILE_NOT_FOUND`。
- 预签名：每次上传独立临时 key；签名固定 `Content-Type` 与最大长度；`complete` 由服务端 HEAD 校验 size/MIME/哈希，通过后服务端复制/移动到最终不可变 key（不能由客户端指定最终 key），删除临时对象；校验不通过按 `413 SHARED_FILE_TOO_LARGE` / `415 SHARED_FILE_TYPE_NOT_ALLOWED` 处理并清理对象、写审计。
- 下载授权：`file_link` 存在时由对应业务域授权（读权限 + 站点范围）；无链接的孤儿文件仅上传人或 `platform:admin`；共享文件（`is_shared=true`）需 `platform:file`/`platform:admin` 或所属域共享读权限；仅凭 `file_id` 不能跨站点/跨域下载。每次 `download=true` 写 `shared.audit_log(action='shared.file.download')`（成功/拒绝均记）。
- 上传限制（按 `purpose` 配置，默认值示例）：图片 ≤20MB、视频 ≤200MB、文档/导出 ≤100MB（导出可由平台服务内部生成，不受浏览器预签名限制）；MIME 白名单按用途配置，可在 `settings`/配置中心调整。
- 与旧接口：`/api/v1/platform/files/presign|complete|...` 过渡期保留别名转发到本组接口；旧 `platform_shared` 字段映射为 `is_shared`。

### 4.4 操作审计

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/audit-logs` | 审计日志查询（只读） | `platform:audit_read` + 站点范围；跨站需 `site_scope=all` | `actor_id?, actor_type?, action?, resource_type?, resource_id?, store_id?, result?, date_from?, date_to?, page, page_size, sort`（默认 `-created_at`；未传时间默认最近 7 天，单次跨度建议 ≤90 天；更大范围走 `/api/v1/platform/exports` 的 `audit` 报表） | 分页审计条目（脱敏；按时间倒序；查询需带可裁剪分区的时间范围） |

**`GET /audit-logs` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [
      {
        "id": 88231,
        "actor_type": "user",
        "actor_id": "uuid-user",
        "actor_name": "张三",
        "agent_run_id": null,
        "action": "product.listing.publish",
        "resource_type": "listing",
        "resource_id": "uuid-listing-1",
        "store_id": "uuid-s01",
        "result": "success",
        "reason_code": null,
        "diff": { "from": "not_published", "to": "published" },
        "request_id": "req_01J...",
        "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
        "created_at": "2026-11-18T10:20:00Z"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 1240,
    "has_next": true
  },
  "request_id": "req_01J...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

- 说明：审计只追加，**不提供创建/修改/删除接口给普通调用方**（写入由共享库/内部审计接口完成，见 §8）；`diff` 已按白名单脱敏，不返回密码/token/密钥/超范围 PII；查询本身是否再写审计按采样/合规策略配置：为防日志风暴默认不写，敏感导出/下载必写（见 §10 待确认项）。
- 越权/未授权的审计查询返回 `403`；不允许删除单条日志。审计导出走平台导出任务（`report_type='audit'`，敏感需审批），导出动作写审计。
- `GET /api/v1/platform/audit-logs` 过渡期别名转发到此接口。

### 4.5 编号序列（管理只读）

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/codes/sequences` | 编号序列定义列表 | `platform:admin` | `domain?, code_type?, status?, page, page_size` | 分页定义 + `counter_count`（不展开全部计数） |
| GET | `/codes/sequences/{id}/counters` | 某序列的分段计数 | `platform:admin` | `scope_key?, page, page_size` | 分页 `{scope_key, next_value, updated_at, version}` |

- 取号不暴露为用户 API：业务域通过共享库 `reserve_code(...)` 或内部接口（§8）取号；普通前端不直接取号。
- 说明：`next_value` 为下一个待分配值（非最后已用值）；允许空洞。

### 4.6 事件契约与 Outbox / Inbox 运维

| 方法 | 路径 | 用途 | 权限 | 请求要点 | 响应要点 |
|---|---|---|---|---|---|
| GET | `/events/contracts` | 事件契约列表 | `platform:admin` | `producer?, status?, event_type?, page, page_size` | 分页契约（event_type/schema_version/producer/aggregate_type/status/owner/updated_at） |
| POST | `/events/contracts` | 注册事件契约（新类型或新 `schema_version`） | `platform:admin`（事件 owner 经平台管理员操作） | `{event_type, schema_version?, producer, aggregate_type, payload_schema, sample_payload?, owner, description?, status?}`（`status` 默认 `draft`；不允许直接创建 `retired`） | `201 contract`；重复 `(event_type, schema_version)` → `409 SHARED_EVENT_CONTRACT_DUPLICATE`；schema 非法 → `422 SHARED_EVENT_CONTRACT_INVALID_SCHEMA` |
| POST | `/events/contracts/{id}/actions/activate` | 启用契约（`draft → active`；同 `event_type` 旧版本保持 active 可由运维标注 deprecated） | `platform:admin` | `{version}` | `contract`（`active`）；状态不符 `422 SHARED_EVENT_CONTRACT_INVALID_STATE` |
| POST | `/events/contracts/{id}/actions/deprecate` | 标记弃用（`active → deprecated`） | `platform:admin` | `{note?, version}` | `contract`（`deprecated`）；事件仍可解析历史 payload |
| POST | `/events/contracts/{id}/actions/retire` | 退役（`deprecated → retired`） | `platform:admin` | `{note, version}` | `contract`（`retired`）；不可再用于新事件写入 |
| GET | `/events/outbox` | Outbox 事件查询（运维排障） | `platform:admin` | `producer?, event_type?, status?, store_id?, aggregate_type?, aggregate_id?, date_from?, date_to?, include_payload?, page, page_size`（默认不含 payload） | 分页事件摘要（见下例） |
| GET | `/events/outbox/{event_id}` | Outbox 事件详情（含 payload） | `platform:admin` | — | 事件详情 + `payload` + `attempts/locked_until/last_error/published_at` |
| POST | `/events/outbox/{event_id}/actions/retry` | 重试失败/死信事件（重新入队：`failed|dead → pending`，清空租约、`attempts=0`、`next_attempt_at=now`、`last_error=null`） | `platform:admin` | `{note?}` | 更新后事件；非 `failed`/`dead` → `422 SHARED_OUTBOX_INVALID_STATE`；写审计 |
| GET | `/events/inbox` | Inbox 消费记录查询（运维排障） | `platform:admin` | `consumer_domain?, consumer?, event_type?, status?, store_id?, date_from?, date_to?, page, page_size` | 分页消费记录 |
| GET | `/events/inbox/{id}` | Inbox 消费记录详情 | `platform:admin` | — | 记录详情（`status/attempts/last_error/received_at/processed_at`） |

**`GET /events/outbox` 响应示例（节选）**

```json
{
  "code": "OK",
  "message": "success",
  "data": {
    "items": [
      {
        "id": 900123,
        "event_id": "evt_01J8Z9ABCDEF...",
        "event_type": "trade.order.received",
        "schema_version": 1,
        "occurred_at": "2026-11-18T10:20:00Z",
        "producer": "trade",
        "aggregate_type": "sales_order",
        "aggregate_id": "uuid-so-8821",
        "store_id": "uuid-s01",
        "version": 1,
        "idempotency_key": "trade.order.received:uuid-so-8821:v1",
        "status": "failed",
        "attempts": 3,
        "next_attempt_at": "2026-11-18T10:25:00Z",
        "last_error": "amqp timeout",
        "published_at": null,
        "created_at": "2026-11-18T10:20:00Z"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 1,
    "has_next": false
  },
  "request_id": "req_01J...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

**`POST /events/contracts` 请求示例**

```json
{
  "event_type": "shared.file.ready",
  "schema_version": 1,
  "producer": "shared",
  "aggregate_type": "file",
  "payload_schema": {
    "type": "object",
    "required": ["file_id", "source_domain", "purpose"],
    "properties": {
      "file_id": { "type": "string", "format": "uuid" },
      "store_id": { "type": ["string", "null"] },
      "source_domain": { "type": "string" },
      "purpose": { "type": "string" },
      "mime_type": { "type": "string" },
      "size_bytes": { "type": "integer" }
    }
  },
  "owner": "Shared",
  "description": "文件扫描通过并可下载后产生；供导出任务与业务域引用"
}
```

- Outbox 查询默认不返回 `payload`（体积/敏感），`include_payload=true` 或详情接口返回；payload 本身不得含密钥/完整 PII，管理端查询动作（尤其详情）写审计。
- Outbox/Inbox 均**不提供浏览器侧写接口**；Relay 由 `shared_worker` 执行；Inbox 只读用于排障，重放通过 Outbox 重试或 RabbitMQ DLQ 运维流程（见 §6）。
- 旧 `platform.outbox`/`inbox` 路径（若有）不单独保留；平台管理页/运维脚本改调本组接口。

---

## 5. 幂等、并发与状态机要点

### 5.1 幂等

- 统一使用 `shared.idempotency_record`（`operation + actor_key + idempotency_key` 唯一）。`operation = "<domain>:<METHOD>:<route>"`；浏览器/用户调用 `actor_key=<user_id>`，Agent 调用 `<agent_run_id>`，内部服务调用 `<service_name>`；**不同调用者/不同用户绝不共享响应**。
- 建议必带 `Idempotency-Key` 的 shared 写接口：`POST /files/presign`、`POST /files/complete`、`POST /files`（multipart 可用表单 `idempotency_key`）、`POST /stores`、`PATCH /stores/{id}`、站点状态动作、`POST /dictionaries*`、`POST /events/contracts`、`POST /events/outbox/{event_id}/actions/retry`；未带键时对易重复/外部调用类接口返回 `400 VALIDATION_ERROR`（`details` 指明 `Idempotency-Key` required），其余按 `api-conventions.md` §2.4。
- 行为：完成的首次响应按 `request_hash` 重放（响应头 `Idempotent-Replayed: true`）；同键不同请求 `409 IDEMPOTENCY_CONFLICT`；进行中且租约未过期 `409 SHARED_IDEMPOTENCY_IN_PROGRESS`（可按操作配置短期等待）；5xx 失败标记 `failed` 允许同键重试；4xx 确定性业务拒绝可缓存重放；TTL 24h（创建类）/7d（外部调用类），按域/接口可配。
- 外部调用二层幂等（对象存储预签名/complete、事件重试等）由业务自然键/资源状态机兜底，不能仅依赖幂等表。

### 5.2 并发控制

- `Store`、`DictionaryItem`、`DictionaryType`、`EventContract` 可变聚合使用 `version` 乐观锁；请求用 `If-Match: "<n>"` 或 body `version`，不匹配 `409 VERSION_CONFLICT`。
- `FileObject` 状态推进使用 `version + 条件更新`（`WHERE id=? AND status=? AND version=?`）；并发 complete/delete 只有一方成功，另一方 `409 SHARED_FILE_STATE_INVALID` 或 `VERSION_CONFLICT`。
- `Outbox` 重试动作幂等：仅 `failed/dead` 允许；重复调用首次成功后返回 `422 SHARED_OUTBOX_INVALID_STATE`（或按幂等键返回首次结果，若调用方带键）；Relay 领取用 `FOR UPDATE SKIP LOCKED` + 租约。
- `CodeSequenceCounter` 原子 `UPDATE ... RETURNING` / UPSERT，行锁串行化；允许空洞、不允许重号/重排（见数据模型 §3.3）。

### 5.3 关键状态机

```text
FileObject: pending_upload → pending_scan → available | quarantined
            pending_upload(过期) → deleted
            available ⇄ quarantined（复扫/举报）
            available | quarantined → deleted（软删）
Store:      active ⇄ disabled → archived（终态）
Dictionary: active ⇄ disabled（系统类型/项不可物理删除）
Contract:   draft → active → deprecated → retired
Outbox:     pending → publishing → published
                         ↘ failed（指数退避后回到 pending 重试）→ dead
                         （publishing 租约超时 → 可被其他 Relay 重新领取）
Inbox:      received → processing → processed | skipped
                                 ↘ failed（可由重投重新进入）→ dead
```

---

## 6. 事件底座与跨域集成

### 6.1 信封与消息拓扑

- 信封：`api-conventions.md` §3.1 + 可选 `schema_version`（默认 1）；`event_id` 用 `evt_` + ULID/UUID；`event_type` 即路由键 `<domain>.<aggregate>.<event>`（`shared.*` 归共享底座）。
- RabbitMQ：topic exchange（建议名 `erp.events`，环境前缀可配）；每个消费者一个持久化队列（`<consumer_domain>.<consumer>`），按所需事件 `event_type` 绑定；消息持久化 + publisher confirm；消费手动 ACK（消费者业务事务提交后 ACK）；DLX 指向死信交换/队列（`<queue>.dlq`，含重试队列可选，TTL + 退避）；队列/交换机/绑定由共享基础设施初始化脚本声明，域不各自建交换机。
- 事务边界：生产方在**同一数据库事务**内写业务表 + `shared.outbox_event`（共享库 `emit_event`）；Relay 独立进程读取未投递 Outbox 发送到 RabbitMQ；消费方在**同一数据库事务**内写 `shared.inbox_event` + 业务表，提交后 ACK。禁止在数据库事务内做网络调用。
- 语义：**至少一次投递（at-least-once）**，消费端幂等；不保证全局顺序；不保证跨重试严格顺序；同一聚合可带 `version`（聚合版本）供消费端做旧事件丢弃。
- 重试：Relay 发送失败按指数退避（默认 5s/30s/2m/10m/1h，抖动，上限 24h；最大 10 次）→ `dead` 并告警；可经 §4.6 接口重试；消费失败由队列重投/DLQ 处理；poison message 记录 Inbox `dead` 后人工处置。
- 载荷：只放 ID 与必要摘要；不携带密钥/token/完整 PII；大内容用 `file_id`/对象引用；单条建议 ≤256KB；超过拒绝并告警。

### 6.2 生产 / 消费契约

**生产方（业务域）**
1. 先在 `shared.event_contract` 注册 `(event_type, schema_version)` 并在 CI 做契约测试；R3/敏感业务事件仍须满足 `agent-design.md`/`api-conventions.md` 的审批与风险约束。
2. 使用共享库 `emit_event(...)` 在业务事务内写 Outbox（`producer` 由域上下文填充，不可伪造）；`idempotency_key` 确定且业务唯一（建议 `<event_type>:<aggregate_id>:<version>` 或自然键）。
3. 事件仅在事务提交后由 Relay 投递；不要在提交前调用外部系统。
4. 事件命名与字段遵守 `api-conventions.md` §3.2 清单；不在 shared 中重命名域事件。

**消费方（业务域/平台/数据域）**
1. 使用共享库 `consume_once(...)`/Inbox：以 `(consumer, event_id)` 去重；`consumer` 为具体处理器/projection（同域多消费者独立去重）。
2. 业务写入与 Inbox 处理状态同事务提交；ACK 在提交后；重复投递对 `processed`/`skipped` 直接忽略。
3. 消费端按业务自然键二次幂等（如订单 `(store_id, platform_order_id)`、退款单号）防止事件重复/重放导致重复副作用。
4. 旧事件/乱序事件：用 `version`/状态机/`occurred_at` 防护，不回退状态；失败记录可观测（Inbox `failed/dead`）。
5. 不跨 schema 写其他域业务表；需要跨域数据时调用域只读 API/读模型（数据域 `intelligence` 只读副本/语义层）。

### 6.3 共享底座产生的事件

| 事件 | 触发 | payload 关键字段 | 主要消费者 |
|---|---|---|---|
| `shared.store.status_changed` | 站点状态动作（disable/enable/archive） | `store_id, code, from, to, changed_by, changed_at` | platform（IAM 站点范围缓存/连接校验）、工作台/前端缓存、各域站点缓存 |
| `shared.dictionary.updated` | 字典类型/项增改/启停 | `type_code, revision, action(created/updated/status_changed), item_id?, updated_at` | 各域/前端字典缓存失效 |
| `shared.file.ready` | 文件扫描通过置 `available` | `file_id, store_id?, source_domain, purpose, mime_type, size_bytes, sha256` | platform 导出任务、业务域素材/附件、工作台通知 |
| `shared.file.quarantined` | 扫描失败/复扫隔离 | `file_id, store_id?, source_domain, purpose, reason?` | 业务域（标记素材不可用）、平台告警/审计 |
| `shared.file.deleted` | 软删/过期清理 | `file_id, store_id?, source_domain, reason?, deleted_by?` | 业务域引用清理、平台导出缓存 |

- 幂等键示例：`shared.file.ready:{file_id}`、`shared.file.quarantined:{file_id}:{version}`、`shared.dictionary.updated:{type_code}:{revision}`、`shared.store.status_changed:{store_id}:{version}`。
- 过渡说明：原 `platform.file.ready` 收敛为 `shared.file.ready`；上线切换前可短暂双发或由平台适配消费者，切换后以 `shared.file.ready` 为准（`platform.file.ready` 标 deprecated）。
- 业务域事件（`product.*`、`marketing.*`、`trade.*`、`service.*`、`finance.*`、`intelligence.*`、`platform.*`）不在此重复列清单，以 `api-conventions.md` §3.2 与各域 `api-design.md` 为准；它们统一经 `shared.outbox_event` 承载与投递。

### 6.4 Outbox / Inbox 运维流程

- **积压**：监控 `status='pending' AND next_attempt_at <= now()` 数量/最老事件年龄；`dead` 数量告警；`publishing` 且租约过期自动回收。
- **重试**：`POST /events/outbox/{event_id}/actions/retry` 仅对 `failed/dead`；重置 `pending`、`attempts=0`、`next_attempt_at=now()`、清空 `last_error/locked_*`；写 `shared.audit_log(action='shared.outbox.retry')`。
- **死信/重放（Inbox）**：Inbox 为幂等账本，默认只读；DLQ 消息经 RabbitMQ 管理/运维脚本重投到原队列，消费端按 `(consumer, event_id)` 幂等重放；若需强制重放已 `processed` 的事件，由 owner 域提供显式重放命令并新建 `consumer` 名称/新版本 projection（避免绕过 Inbox）；不直接改 Inbox 状态绕过审计。
- **清理**：`published` 事件与过期 Inbox 的记录由 `shared_worker` 按保留策略清理，清理动作写审计（`shared.retention.cleanup`）；`dead` 保留 ≥90 天。

---

## 7. 页面 / 调用方 ↔ API 映射

| 调用方 / 页面 | 动作 | API |
|---|---|---|
| 前端应用启动（App 壳层） | 加载授权站点 + 默认字典 | `GET /api/v1/shared/bootstrap`（用户身份/权限仍 `GET /api/v1/auth/me`） |
| 顶栏站点切换 | 校验站点权限、取站点详情 | `GET /api/v1/shared/stores/{id}`（或使用 bootstrap 的 `stores`） |
| 全局上传组件（商品图/素材/证据/附件） | 上传前预签名 → 直传 → 完成登记 | `POST /api/v1/shared/files/presign` → PUT 对象存储 → `POST /api/v1/shared/files/complete` |
| 业务页面（素材/附件/导出文件） | 预览/下载 | `GET /api/v1/shared/files/{id}?download=true`（按关联实体权限） |
| 平台-连接/站点配置（管理） | 新建/编辑/停用/归档站点 | `POST /api/v1/shared/stores`、`PATCH /stores/{id}`、`POST /stores/{id}/actions/{disable|enable|archive}` |
| 平台-字典配置（管理，暂无独立页面） | 维护币种/国家/时区/单位等 | `POST /api/v1/shared/dictionaries*`、`PATCH .../items/{item_id}` |
| 平台-审计（管理） | 查询操作审计 | `GET /api/v1/shared/audit-logs`；大范围导出走 `/api/v1/platform/exports`（`report_type=audit`） |
| 平台-运维/排障 | 查看事件契约、Outbox 积压、Inbox 失败、重试 Outbox | `GET/POST /api/v1/shared/events/contracts*`、`GET /events/outbox`、`POST /events/outbox/{event_id}/actions/retry`、`GET /events/inbox` |
| 业务域服务/Worker | 取号、幂等校验、事件生产/消费、审计、文件关联 | 共享库（§8）；必要时内部 HTTP（`/internal/codes/reserve`、`/internal/files/{id}/links`、`/internal/files/{id}/scan-result`、`/internal/audit-logs`） |
| Agent 运行时 | 无直接 shared 写接口；经 Tool Gateway 调域工具；运行时事件/审计/文件经共享库 | 不直接调用 `/api/v1/shared` 的业务写接口；内部库调用受 Tool Gateway/审批约束 |
| 旧平台调用方（过渡期） | 旧路径兼容 | `/api/v1/platform/stores`、`/platform/files/*`、`/platform/audit-logs` 别名转发至本组接口，下一版本下线 |

---

## 8. 内部共享契约（SDK / 内部服务接口）

> 原则：**同进程业务域/Worker 优先使用共享库函数（同一数据库事务）**；内部 HTTP 接口仅用于非 Python/独立部署服务或外部 Worker（扫描/迁移等），使用服务认证（与平台内部 API 一致的 mTLS/服务签名凭证），**不复用外部用户 token 的 `platform:admin`**，且仍需校验调用服务身份与作用域。

### 8.1 共享库（Python，建议 `backend/app/shared/`）

| 函数（建议签名） | 职责 | 事务/幂等要求 |
|---|---|---|
| `emit_event(db, event, *, validate_contract=True) -> OutboxEvent` | 校验信封/schema/载荷大小与 `producer`，写 `shared.outbox_event`；同事务 | 与业务写同事务；`idempotency_key` 唯一冲突不重复插入 |
| `consume_once(db, consumer_domain, consumer, event, handler) -> ConsumeResult` | 写 `shared.inbox_event` 去重、调用 `handler(db, event)`、同事务置 `processed`；命中已处理返回 `duplicate` | 与业务写同事务；唯一 `(consumer, event_id)` |
| `idempotency_guard(ctx, operation, key, request_hash, handler)` | 中间件/装饰器：检查/占用/重放/过期清理；返回缓存的首响应 | 同事务写记录；执行期租约；响应摘要/对象引用 |
| `reserve_code(db, domain, code_type, scope_key=None, count=1) -> list[Code]` | 解析定义与分段策略、原子推进计数、按模板格式化 | 建议业务事务内；原子行锁；允许空洞 |
| `write_audit(db, entry) -> AuditLog` / `audit_denied(db, entry)` | 追加操作审计；脱敏/白名单；拒绝类用独立事务 | 只追加；不更新/删除 |
| `create_presign(...) -> PresignResult` / `complete_upload(...) -> FileObject` | 文件预签名/完成/状态推进/对象移动；绑定引用 | `pending_upload → pending_scan`；`Idempotency-Key` 配合 |
| `link_file(db, file_id, ref, actor=None)` / `unlink_file(db, link_id, actor=None)` | 写/删 `shared.file_link`；校验域归属；供域内业务事务调用 | 调用方域内校验实体并授权；唯一约束防重 |
| `authorize_download(actor, file_id) -> DownloadDecision` | 校验站点范围、文件状态、`file_link` 所属域授权（回调/域授权服务）；返回签名 URL | 越权/隔离写 denied 审计 |
| `get_actor_context(request) -> ActorContext` | 从平台 IAM 会话构造通用上下文（`user_id, roles, permissions, site_scope, source, request_id, trace_id, agent_run_id`）；共享底座不签发 token | 无 DB 写；RLS 事务设置由中间件统一完成 |

- 共享库统一处理 `SET LOCAL app.user_id/app.role/app.site_scope/app.domain`（事务级）与连接归还前 `RESET`/`DISCARD ALL`；RLS 兜底见数据模型 §6。
- 共享库版本与 `shared` schema 同版本发布；各域通过 `shared` 包引用，禁止直接 import 其他域内部模块。

### 8.2 内部 HTTP 接口（服务认证）

| 方法 | 路径 | 用途 | 请求要点 | 响应要点 |
|---|---|---|---|---|
| POST | `/api/v1/shared/internal/codes/reserve` | 取业务编号（供非 Python/独立服务） | `{domain, code_type, scope_key?, count?:1}`；`scope_key` 空时按 `scope_policy` 自动解析（`store`/`daily` 等需上下文或显式传） | `{items:[{domain, code_type, scope_key, value, formatted}]}`；未知类型 `422 SHARED_CODE_TYPE_UNKNOWN`；停用 `422 SHARED_CODE_SEQUENCE_DISABLED`；`scope_key` 非法 `400 SHARED_CODE_SCOPE_INVALID` |
| POST | `/api/v1/shared/internal/files/{file_id}/links` | 关联文件到业务实体（服务侧） | `{domain, entity_type, entity_id, role?, store_id?}`；校验服务身份允许的 domain；重复关联幂等返回既有 | `201 {link_id, file_id, domain, entity_type, entity_id, role, store_id}`；重复不改写返回 `200`（或 201 幂等） |
| DELETE | `/api/v1/shared/internal/files/{file_id}/links/{link_id}` | 取消关联（服务侧） | 校验 `link.domain` 与调用服务一致 | `204`；不存在 `404 SHARED_FILE_LINK_NOT_FOUND` |
| POST | `/api/v1/shared/internal/files/{file_id}/scan-result` | 安全扫描 Worker 回写结果 | `{scan_status:"passed"|"failed", scan_result?, scanner}`；服务认证；仅 `pending_scan` 可回写 | `FileObject`（`available` 或 `quarantined`）；发 `shared.file.ready` / `shared.file.quarantined`；写审计 |
| POST | `/api/v1/shared/internal/audit-logs` | 外部/独立 Worker 追加审计（服务侧） | 审计字段（脱敏后）；`action/resource_type/resource_id/result/actor_*` 必填项校验 | `201 {id, created_at}`；只追加，不提供查询/修改/删除给服务账号（查询走用户权限接口） |

**`POST /internal/codes/reserve` 请求/响应示例**

```json
// Request
{ "domain": "product", "code_type": "spu" }
// Response data
{
  "items": [
    { "domain": "product", "code_type": "spu", "scope_key": "", "value": 1002, "formatted": "SPU-1002" }
  ]
}
```

- 说明：内部接口不写入 `shared.outbox_event`（Outbox 必须与业务写同事务，由共享库完成）；幂等/Inbox 同理优先共享库；独立服务通过调用域 API 间接完成业务事务，不直接写 Outbox。
- 内部接口需带 `X-Service-Name`/服务签名（或 mTLS 证书），并带 `X-Request-Id`/`trace_id`；请求/响应仍用统一信封；所有服务调用写审计（`actor_type='system'`，`actor_id` 记录服务身份）。

---

## 9. 错误码（shared 域内）

| 错误码 | HTTP | 含义 |
|---|---|---|
| `SHARED_STORE_NOT_FOUND` | 404 | 站点不存在 |
| `SHARED_STORE_CODE_DUPLICATE` | 409 | 站点短码已存在（`code` 唯一） |
| `SHARED_STORE_DOMAIN_DUPLICATE` | 409 | 站点主域名已存在 |
| `SHARED_STORE_CODE_IMMUTABLE` | 422 | 站点 `code` 不可修改 |
| `SHARED_STORE_INVALID_STATE` | 422 | 站点状态不允许该操作（如启用已归档站点） |
| `SHARED_DICTIONARY_NOT_FOUND` | 404 | 字典类型不存在或已停用 |
| `SHARED_DICTIONARY_DUPLICATE` | 409 | 字典类型 `code` 重复 |
| `SHARED_DICTIONARY_ITEM_NOT_FOUND` | 404 | 字典项不存在 |
| `SHARED_DICTIONARY_ITEM_DUPLICATE` | 409 | 同一字典内 `code` 重复 |
| `SHARED_DICTIONARY_ITEM_IMMUTABLE` | 422 | 系统字典项不可删除/改 `code`，或类型不允许该操作 |
| `SHARED_CODE_SEQUENCE_NOT_FOUND` | 404 | 编号序列定义不存在 |
| `SHARED_CODE_TYPE_UNKNOWN` | 422 | `(domain, code_type)` 未定义 |
| `SHARED_CODE_SEQUENCE_DISABLED` | 422 | 编号序列已停用 |
| `SHARED_CODE_SCOPE_INVALID` | 400 | `scope_key` 缺失/格式不符合 `scope_policy` |
| `SHARED_FILE_NOT_FOUND` | 404 | 文件不存在/已删除/无权知晓（不泄露存在性时按 404） |
| `SHARED_FILE_TOO_LARGE` | 413 | 文件超过 `purpose` 大小上限或声明 `size_bytes` 不符 |
| `SHARED_FILE_TYPE_NOT_ALLOWED` | 415 | MIME 类型不在用途白名单内 |
| `SHARED_FILE_STATE_INVALID` | 409 | 当前文件状态不允许该操作（如非 `pending_upload` 调 `complete`） |
| `SHARED_FILE_SCAN_PENDING` | 409 | 文件扫描中/未就绪，不可下载或引用 |
| `SHARED_FILE_QUARANTINED` | 409 | 文件被隔离，禁止下载/使用 |
| `SHARED_FILE_IN_USE` | 409 | 文件仍被业务实体引用，未 `force` 不可删除 |
| `SHARED_FILE_LINK_DUPLICATE` | 409 | 重复建立同一文件—实体关联（幂等场景返回既有） |
| `SHARED_FILE_LINK_NOT_FOUND` | 404 | 文件关联不存在 |
| `SHARED_FILE_DOWNLOAD_DENIED` | 403 | 下载未授权（无关联实体读权限、孤儿文件非上传人） |
| `SHARED_IDEMPOTENCY_IN_PROGRESS` | 409 | 同幂等键请求正在处理中（`in_progress` 且租约有效） |
| `SHARED_EVENT_CONTRACT_NOT_FOUND` | 404 | 事件契约不存在 |
| `SHARED_EVENT_CONTRACT_DUPLICATE` | 409 | `(event_type, schema_version)` 已存在 |
| `SHARED_EVENT_CONTRACT_INVALID_SCHEMA` | 422 | payload schema 非法（非 JSON Schema/引用外部 `$ref` 等） |
| `SHARED_EVENT_CONTRACT_INVALID_STATE` | 422 | 契约状态不允许该动作（如 draft 直接 retire） |
| `SHARED_EVENT_PAYLOAD_INVALID` | 422 | 事件 payload 不符合 active 契约或必填字段缺失 |
| `SHARED_EVENT_PAYLOAD_TOO_LARGE` | 422 | 事件载荷超过大小上限 |
| `SHARED_OUTBOX_EVENT_NOT_FOUND` | 404 | Outbox 事件不存在 |
| `SHARED_OUTBOX_INVALID_STATE` | 422 | Outbox 事件状态不允许操作（如非 failed/dead 重试） |
| `SHARED_INBOX_ENTRY_NOT_FOUND` | 404 | Inbox 记录不存在 |
| `IDEMPOTENCY_CONFLICT` | 409 | 同 `Idempotency-Key` 不同请求内容（通用码，复用全局约定） |
| `VERSION_CONFLICT` | 409 | 乐观锁版本不一致（通用码） |
| `SITE_SCOPE_DENIED` | 403 | 站点越权（通用码） |

- 所有错误响应遵循统一信封；`details` 校验错误固定 `[{field, reason, message}]`；业务规则错误可用 `{current_status, allowed_statuses}` 等对象；不在错误消息中泄露账号/站点敏感数据/密钥。

---

## 10. 待确认项（API 与集成）

1. **旧路径兼容期**：`/api/v1/platform/stores`、`/platform/files/*`、`/platform/audit-logs` 的别名保留时长（建议 1 个版本周期，如 3 个月）与是否 301 还是服务端代理；旧调用方清单需在切换前盘点。
2. **Bootstrap 范围**：是否把 `stores`/字典全量放入 `/bootstrap`，还是只返回 `store_id` 列表由页面按需调 `/dictionaries`；当前默认同时返回常用字典，减少首屏请求，需前端确认缓存策略（`ETag`/`localStorage` 过期）。
3. **文件下载授权回调**：`file_link` 的"关联实体读权限"如何统一判定（共享库调用各域授权函数 vs 集中授权服务 vs 角色权限点粗粒度）；安全扫描同步/异步与 `available` 前是否允许引用/展示缩略图（当前严格 `available` 才可下载）。
4. **内部服务认证方案**：`/internal/*` 的服务签名/mTLS 凭证签发与轮换是否与平台内部 API（审批/迁移回执）统一；服务身份到可操作 `domain` 的白名单维护方式。
5. **事件运维权限与 UI**：Outbox/Inbox 查询与重试是否只给 `platform:admin`，还是新增 `platform:events`/`platform:scheduler` 权限；是否需要平台管理页（当前仅 API/CLI 设计，无页面）。
6. **字典缓存与更新通知**：`shared.dictionary.updated` 是否作为唯一失效信号（消费失败时靠 TTL 兜底）；字典项多语言/展示 fallback 规则；业务域申请新增字典项是否需要审批或自助流程。
7. **审计查询/导出细节**：查询审计是否也写审计（当前仅敏感导出/下载写，防日志风暴）；审计保留期与分区归档策略需合规确认；`resource_id` 允许空串的约定需与平台审计查询实现对齐。
8. **`schema_version` 扩展**：是否正式把它写入 `api-conventions.md` 的事件信封（当前本文加为可选字段、默认 1）；若不加入，`event_contract` 只能按 `event_type` 对应唯一 schema，破坏性变更需改用新事件名。
9. **错误码统一**：`SHARED_*` 前缀是否需同步加入 `api-conventions.md` §2.2 的领域错误码清单；`platform.file` 旧错误码（`PLATFORM_FILE_*`）收敛到 `SHARED_FILE_*` 的过渡映射。
10. **批量化**：站点/字典/文件/契约等是否需要批量接口（如 `POST /files/actions/batch-delete`、`POST /events/outbox/actions/batch-retry`）；当前按单资源设计，量大时再补（遵循 `api-conventions.md` §2.3 批量形状）。
