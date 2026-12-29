# 全域共享底座（Shared Foundation）数据表设计

> 位置：`spec/domains/shared/data-model-design.md`
> 版本：v1.0（2026-12-28）
> 状态：设计稿（目标态模型；与 `platform` 既有通用表的收敛与迁移见 §1.3、§7）
> 关联：`../../data-model-conventions.md`、`../../api-conventions.md`、`../../domain-module-design.md`、`../../agent-data-model-design.md`、`../platform/data-model-design.md`、`./api-design.md`
> 说明：本文定义 `shared` schema 的数据表、字段类型、索引约束、RLS、访问权限、保留策略与迁移收敛方案；API 与事件契约见 `./api-design.md`；通用数据库约定见 `../../data-model-conventions.md`。

---

## 1. 定位与边界

### 1.1 一句话定位

- `shared` 是**全域共享底座**（非业务域、无 UI 页面、无业务状态）：为 7 个业务域与 `agent` 运行时提供站点上下文、字典、编号、文件对象、幂等、Outbox/Inbox、事件契约与操作审计。
- 与 7 个业务 schema（`product`、`marketing`、`trade`、`service`、`finance`、`intelligence`、`platform`）及 `agent` schema 并列；**不是第 8 个业务域**。
- 一域一 schema 的边界仍成立：业务域不跨 schema 直接 JOIN/写业务表；对 `shared` 的访问统一经共享库/内部契约（见 `./api-design.md` §8），而非业务域自行拼 SQL。

### 1.2 拥有 / 不拥有

| 拥有（`shared` schema） | 不拥有（留在各域 / 平台） |
|---|---|
| 站点主数据 `store` | 商品、候选、尽调、SPU/SKU、内容、素材、Listing（`product`） |
| 全局字典 `dictionary_type` / `dictionary_item` | 广告、复盘、邮件（`marketing`） |
| 业务编号序列 `code_sequence` | 订单、采购、库存、履约、售后（`trade`） |
| 文件对象 `file_object` 与业务关联 `file_link` | 客户、会话、工单（`service`） |
| 幂等记录 `idempotency_record` | 站点归属快照、成本、利润、提成、对账（`finance`） |
| 事件底座 `outbox_event` / `inbox_event` / `event_contract` | 指标口径、语义层、看板、分析快照（`intelligence`） |
| 操作审计 `audit_log`（只追加） | 用户/角色/站点授权、连接/凭证、审批、调度、迁移、Skill/Tool/Prompt、导出、通知、登录审计（`platform`） |
| — | Agent 运行时 checkpointer/run/trace/tool call（`agent`） |

### 1.3 与现行文档的收敛关系

现有 `platform` 文档中 `store`、`file`、`audit_log`、`idempotency_key`、`outbox_events`/`event_inbox` 兼作通用底座；本次收敛至 `shared`（理由：避免 7 域各自复制 Outbox/Inbox/幂等/文件关联表，避免平台域承载过多非平台职责，统一 RLS、审计、事件契约与保留策略）：

| 现行表（文档位置） | 目标表（`shared`） | 处理方式 |
|---|---|---|
| `platform.store`（`../platform/data-model-design.md` §2.1） | `shared.store` | 迁表 + 保留原 UUID；`platform.user_site_scope.store_id`、`platform.connection.store_id` 改逻辑引用 |
| `platform.file`（§2.7） | `shared.file_object` + `shared.file_link` | 迁表 + 保留原 UUID；新增 `file_link` 通用关联；导出/业务附件统一引用 |
| `platform.audit_log`（§2.8） | `shared.audit_log` | 迁表（历史数据归档后迁入）；`platform.login_audit` 保留在 platform |
| `platform.idempotency_key`（§2.8） | `shared.idempotency_record` | 迁表；中间件统一使用 |
| `platform.outbox_events`、`<domain>.outbox_events` | `shared.outbox_event` | 新建统一表；过渡期双写/切流后下线旧表 |
| `platform.event_inbox`、`<domain>.event_inbox` | `shared.inbox_event` | 新建统一表，按 `(consumer, event_id)` 去重；旧表切流后下线 |
| 无（文档中事件契约散落各 `api-design.md`） | `shared.event_contract` | 新建；事件契约注册与契约测试依据 |

保留在 `platform` 的表清单、旧 API 路径收敛见 `README.md`「与现有文档的收敛关系」。

> 实现前需同步更新 `spec/data-model-conventions.md`、`spec/api-conventions.md` 的 schema/路径清单与 `../platform/` 文档；文档同步前以本目录为目标态。

---

## 2. 通用约定（`shared` schema 专用）

| 项 | 约定 |
|---|---|
| Schema | `shared`（独立于 7 域与 `agent`）；由共享内核迁移管理，域迁移不修改本 schema |
| 命名 | 表/字段小写下划线；枚举用 `varchar + CHECK`；状态值稳定英文 `snake_case` |
| 主键 | 业务/元数据表 `id uuid primary key default gen_random_uuid()`（UUIDv7 优先）；高吞吐日志/事件用 `id bigserial` + 对外业务标识（`event_id` 等） |
| 外键 | `shared` 内部必须建 FK（如 `file_link.file_id → file_object.id`、`dictionary_item.type_id → dictionary_type.id`）；跨 schema 不建 DB FK，只存 `store_id`、`uploaded_by` 等 UUID 逻辑引用 |
| 审计字段 | `created_at timestamptz not null default now()`、`created_by uuid`、`updated_at`、`updated_by`、`version integer not null default 1`；只追加表仅 `created_at`（及发布/处理时间） |
| 时间 / 金额 | 全部 UTC `timestamptz`；本 schema 不存业务金额；如扩展 `ext`/`diff` 出现金额用十进制字符串/数值字符串，不使用浮点 |
| 站点字段语义 | `store_id uuid NULL`：`NULL` 仅用于公司级/平台级共享数据并须在字段说明注明；站点化数据 `store_id NOT NULL`；不提供 `site_id` 别名，API 统一 `store_id` |
| RLS | 所有带 `store_id` 的表启用 RLS；无 `store_id` 的 infra 表按角色/函数授权（见 §6）；上下文缺失默认拒绝 |
| 只追加 | `audit_log` 不可 UPDATE/DELETE；`outbox_event` 只允许插入 + Relay 推进状态；`inbox_event` 只允许插入/状态推进；历史金额类无 |
| JSON | 仅放无固定 schema 的扩展/快照（`ext`、`payload`、`diff`、`scan_result`）；大对象（原始 HTML、图片、视频、导出文件、报告）入对象存储，表只存 `object_ref`/bucket+key 与 `sha256` |
| 删除 | 元数据以状态停用/软删为主（`status`）；物理删除仅保留策略清理作业（幂等、过期临时文件、事件/审计过期分区）并写审计 |
| 分区 | `audit_log` 按月 RANGE 分区（`created_at`）；`outbox_event`/`inbox_event` 当前不分区（保 `event_id`/`idempotency_key` 全局唯一），数据量超阈值再评估按月分区并调整唯一键；见 §5 |
| 迁移 | Alembic `shared` baseline 先于各域/平台迁移执行；seed 字典与站点数据幂等 |
| 缓存 | 字典项只读缓存（Redis `shared:dict:{type_code}:{rev}`），更新时递增版本/失效；`store` 短缓存 + 变更事件失效 |

### 2.1 本 schema 局部枚举

| 枚举 | 值 |
|---|---|
| `store.status` | `active`（正常）/ `disabled`（停用）/ `archived`（归档） |
| `dictionary_type.status` / `dictionary_item.status` | `active` / `disabled` |
| `file_object.status` | `pending_upload` / `pending_scan` / `available` / `quarantined` / `deleted` |
| `file_object.scan_status` | `pending` / `passed` / `failed` |
| `idempotency_record.status` | `in_progress` / `completed` / `failed` |
| `event_contract.status` | `draft` / `active` / `deprecated` / `retired` |
| `outbox_event.status` | `pending` / `publishing` / `published` / `failed` / `dead` |
| `inbox_event.status` | `received` / `processing` / `processed` / `failed` / `skipped` / `dead` |
| `audit_log.result` | `success` / `denied` / `failed` |
| 风险/任务/审批状态 | 沿用 `../../data-model-conventions.md` §2.1–2.3 通用枚举 |

### 2.2 实体关系概览

```text
shared.store (1) ──< shared.file_object (store_id, nullable) >── (1) shared.file_link >── 业务域实体（逻辑引用）
shared.dictionary_type (1) ──< shared.dictionary_item
shared.code_sequence (1) ──< shared.code_sequence_counter（定义 + 分段计数，按 scope_key 唯一）
shared.event_contract       （event_type, schema_version 唯一；Outbox 校验依据）
shared.outbox_event         （producer 写入；Relay 投递 RabbitMQ）
shared.inbox_event          （consumer 去重；consumer_domain + event_id 唯一）
shared.idempotency_record   （operation + actor_key + idempotency_key 唯一）
shared.audit_log            （全系统操作审计，只追加、按月分区）
```

---

## 3. 数据表（schema `shared`）

### 3.1 站点上下文

#### `shared.store`（站点/店铺注册表，唯一来源）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 站点 ID（所有 API 的 `store_id`；沿用原 `platform.store.id`） |
| code | varchar(16) NOT NULL UNIQUE | 展示短码（`S01`），不可变；前端展示 `store_code` 由此映射 |
| name | varchar(128) NOT NULL | 店铺名（如 `S01 美国站`） |
| platform | varchar(24) NOT NULL DEFAULT 'shopify' | 主销售平台；当前 `shopify`，预留 `tiktok_shop`/`amazon` 等 |
| primary_domain | varchar(256) NULL | 站点主域名（如 `s01.example.com`）；部分唯一索引 `WHERE primary_domain IS NOT NULL` |
| timezone | varchar(64) NOT NULL DEFAULT 'UTC' | IANA 时区（如 `America/Los_Angeles`），展示/日切口径用 |
| currency | char(3) NOT NULL DEFAULT 'USD' | 站点展示/结算币种，ISO 4217；须存在于字典 `currency` 或内置白名单 |
| locale | varchar(16) NULL | 默认语言/地区（如 `en-US`、`zh-CN`） |
| status | varchar(16) NOT NULL DEFAULT 'active' | `active` / `disabled` / `archived` |
| settings | jsonb NOT NULL DEFAULT '{}' | 非敏感站点默认配置（默认仓库、业务时区口径等）；**禁止存密钥/凭证/token** |
| onboarded_at | timestamptz NULL | 上线/启用时间 |
| created_by / created_at / updated_at / updated_by | uuid / timestamptz | 审计 |
| version | integer NOT NULL DEFAULT 1 | 乐观锁 |

- 约束：`CHECK (status IN ('active','disabled','archived'))`；`CHECK (char_length(currency)=3)`；`CHECK (code ~ '^[A-Z0-9][A-Z0-9_-]{1,15}$')`；`UNIQUE (primary_domain) WHERE primary_domain IS NOT NULL`；索引 `(status)`。
- 数据归属：站点主数据唯一来源在 `shared.store`；`platform.user_site_scope.store_id`、`platform.connection.store_id`、各域 `store_id`/`target_store_id` 均为逻辑引用（跨 schema 不建 FK），变更需经平台管理员并由共享底座校验站点有效性。
- RLS：站点级表；非 `site_scope=all` 时策略 `id = ANY(current_setting('app.site_scope', true)::uuid[])`；`app.site_scope='*'` 或 `site_scope=all` 可读全部。新建/停用/归档经 `/api/v1/shared/stores`（`platform:admin`），写 `shared.audit_log`；站点停用不删除，历史数据保留。
- 变更：状态变化写 `audit_log(action='shared.store.status_changed')` 并发 `shared.store.status_changed` 事件；`store_code` 不可变，`id` 永不重排。

### 3.2 字典与参考数据

#### `shared.dictionary_type`（字典类型）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| code | varchar(64) NOT NULL UNIQUE | 字典类型编码：`currency` / `country` / `timezone` / `unit` / `platform` / `carrier` / `compliance_issue` / `risk_level` 等 |
| name | varchar(128) NOT NULL | 展示名（如「币种」） |
| description | varchar(256) NULL | 用途说明 |
| is_system | boolean NOT NULL DEFAULT false | 系统内置类型（不可删除/不可改 code；`disabled` 仅平台管理员且影响范围评估后允许） |
| status | varchar(16) NOT NULL DEFAULT 'active' | `active` / `disabled` |
| created_by / created_at / updated_at / updated_by | uuid / timestamptz | 审计 |
| version | integer NOT NULL DEFAULT 1 | 乐观锁 |

- 约束：`UNIQUE (code)`；`CHECK (status IN ('active','disabled'))`。
- 系统内置类型（初始 seed）：`currency`、`country`、`timezone`、`unit`、`platform`、`carrier`。业务扩展类型由平台管理员创建（如 `compliance_issue`、`return_reason`），业务域只读引用。

#### `shared.dictionary_item`（字典项）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| type_id | uuid NOT NULL FK → dictionary_type.id | 所属字典类型 |
| code | varchar(64) NOT NULL | 项编码（如 `USD`、`US`、`America/Los_Angeles`、`kg`、`shopify`、`usps`）；类型内唯一、不可变 |
| label | varchar(128) NOT NULL | 中文/默认展示名（如「美元」「美国」） |
| label_en | varchar(128) NULL | 英文展示名 |
| sort | integer NOT NULL DEFAULT 0 | 排序（升序） |
| ext | jsonb NOT NULL DEFAULT '{}' | 类型特定扩展：币种 `{symbol:"$", minor_unit:2}`；国家 `{iso3:"USA", phone_prefix:"+1", region:"NA"}`；时区 `{utc_offset:"-08:00"}`；承运商 `{tracking_url_template:"https://.../{tracking_no}", logo_url}` |
| status | varchar(16) NOT NULL DEFAULT 'active' | `active` / `disabled`（停用项不参与新业务选择，历史数据仍可解析） |
| created_by / created_at / updated_at / updated_by | uuid / timestamptz | 审计 |
| version | integer NOT NULL DEFAULT 1 | 乐观锁 |

- 约束：`UNIQUE (type_id, code)`；索引 `(type_id, status, sort)`；`CHECK (status IN ('active','disabled'))`；同类型 `code` 大小写规范（`currency`/`country`/`timezone` 用大写/标准写法，应用层归一）。
- seed：内置常用币种（USD/EUR/GBP/CAD/AUD/JPY/CNY 等）、国家/地区、IANA 时区、单位、平台、常用承运商；由 Alembic seed 迁移幂等写入（`ON CONFLICT DO NOTHING`）。
- 缓存：读取走 Redis 缓存，key `shared:dict:{type_code}:{revision}`；后台新增/修改/停用后递增 revision（Redis INCR + 短 TTL）；API 返回 `ETag`/`Cache-Control`，缓存命中不落库。
- 权限：读取为已登录用户 + 站点上下文（字典本身公司级）；写为 `platform:admin`。业务域不可直接写字典表（避免口径漂移），需要新增字典项走 `POST /api/v1/shared/dictionaries/{type_code}/items`。

### 3.3 业务编号序列

编号采用「定义 + 计数」两表：定义表管理前缀/模板/宽度/分段策略；计数表按分段键保存下一个值，动态分段（如按日/按站点）首次取号自动建行。

#### `shared.code_sequence`（编号序列定义）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| domain | varchar(32) NOT NULL | 归属域：`product` / `marketing` / `trade` / `service` / `finance` / `intelligence` / `platform` |
| code_type | varchar(32) NOT NULL | 编号类型：`candidate` / `dd` / `spu` / `listing` / `order` / `purchase_order` / `refund` / `ticket` / `recharge` / `commission` / `approval` 等 |
| prefix | varchar(16) NOT NULL | 前缀（如 `C-`、`DD-`、`SPU-`、`SO-`、`PO-`、`AP-`、`CR-`） |
| code_template | varchar(128) NOT NULL DEFAULT '{prefix}{value}' | 码模板：`{prefix}`、`{value}`（按 `width` 左补零）、`{scope_key}`；如按日编号 `CR-20261118-001` 的模板为 `{prefix}{scope_key}-{value}` |
| width | smallint NOT NULL DEFAULT 4 | `{value}` 最小宽度（`CHECK (width BETWEEN 1 AND 12)`）；超过宽度按实际位数输出 |
| step | integer NOT NULL DEFAULT 1 | 步长（`CHECK (step > 0)`），预留批量取号 |
| scope_policy | varchar(16) NOT NULL DEFAULT 'none' | 分段策略：`none`（单序列，`scope_key=''`）/ `store`（站点 ID）/ `daily`（`YYYYMMDD`）/ `monthly`（`YYYYMM`）/ `yearly`（`YYYY`）/ `custom`（调用方传 `scope_key`） |
| status | varchar(16) NOT NULL DEFAULT 'active' | `active` / `disabled`（停用后不可取号，历史编号仍有效） |
| description | varchar(256) NULL | 用途说明（如「候选商品编号」） |
| created_by / created_at / updated_at / updated_by | uuid / timestamptz | 审计 |
| version | integer NOT NULL DEFAULT 1 | 乐观锁 |

- 约束：`UNIQUE (domain, code_type)`；索引 `(status)`；`CHECK (scope_policy IN ('none','store','daily','monthly','yearly','custom'))`；`CHECK (status IN ('active','disabled'))`。
- 定义变更：`prefix`/`code_template`/`scope_policy`/`width` 修改只影响后续新取号；已生成编号不回改。定义停用/修改需平台管理员或编号所有域评审，并写审计；禁止删除已被引用的定义。
- 初始样例（seed 迁移写入，幂等）：

| domain | code_type | prefix | code_template | width | scope_policy | 示例 |
|---|---|---|---|---|---|---|
| product | candidate | `C-` | `{prefix}{value}` | 4 | `none` | `C-1001` |
| product | dd | `DD-` | `{prefix}{value}` | 4 | `none` | `DD-2001` |
| product | spu | `SPU-` | `{prefix}{value}` | 4 | `none` | `SPU-1001` |
| product | crawl_task | `CR-` | `{prefix}{scope_key}-{value}` | 3 | `daily` | `CR-20261118-001` |
| trade | order | `SO-` | `{prefix}{value}` | 4 | `none` | `SO-8821` |
| trade | purchase_order | `PO-` | `{prefix}{value}` | 3 | `none` | `PO-102` |
| platform | approval | `AP-` | `{prefix}{value}` | 2 | `none` | `AP-01` |

#### `shared.code_sequence_counter`（编号计数）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| sequence_id | uuid NOT NULL FK → code_sequence.id | 所属序列定义（域内 FK） |
| scope_key | varchar(64) NOT NULL DEFAULT '' | 分段值：`scope_policy='none'` 固定 `''`；`store` 为 `store_id`；`daily` 为 `YYYYMMDD`（按站点时区换算后写入）；`monthly`/`yearly` 同理；`custom` 由调用方传规范化字符串 |
| next_value | bigint NOT NULL DEFAULT 1 | 下一个待分配值（`CHECK (next_value > 0)`） |
| created_at / updated_at | timestamptz | 审计 |
| version | integer NOT NULL DEFAULT 1 | 乐观锁（仅内部推进） |

- 约束：`UNIQUE (sequence_id, scope_key)`；索引 `(sequence_id)`。
- 分配算法（共享函数内，同事务或独立短事务）：先按 `(sequence_id, scope_key)` `INSERT ... ON CONFLICT DO NOTHING` 建计数行（`next_value=1`），再执行原子更新 `UPDATE ... SET next_value = next_value + :count, version = version + 1 WHERE ... RETURNING next_value - :count`（或 `INSERT ... ON CONFLICT (sequence_id, scope_key) DO UPDATE SET next_value = shared.code_sequence_counter.next_value + :count RETURNING next_value - :count`）；同一 `(sequence_id, scope_key)` 行锁串行化，保证并发唯一。
- 分段规则：`scope_key` 由 `scope_policy` 决定或调用方显式传入（`custom`）；不同 `scope_key` 为独立计数、从 1 开始；`daily`/`monthly`/`yearly` 的日期边界按业务站点时区（有 `store_id` 上下文时用站点时区，否则 UTC）计算，并在请求/事件中记录实际 `scope_key` 与时间。
- 语义：**允许空洞**（事务回滚/重试/批量预留未使用不回收已提交号），**已对外使用的编号永不重排/复用**；`value` 格式化后由模板生成最终编号（`{prefix}` + `{scope_key}` + 左补零 `{value}`）；`formatted` 必须满足目标表唯一索引，如冲突应用层拒绝并告警（说明模板配置错误）。
- 权限：业务域通过共享库 `reserve_code(...)` 或内部服务接口调用（见 `./api-design.md` §8），不直接读写这两张表；`GET /api/v1/shared/codes/sequences` 仅 `platform:admin` 只读查看（含定义与计数摘要）。
- 并发与事务：推荐在业务事务内调用以保持编号与业务对象同事务；若业务需先取号再调用外部服务，使用独立短事务取号（空洞可接受）。高并发下按行锁即可，不引入 Redis 发号器（避免双写不一致）。

### 3.4 文件与对象引用

#### `shared.file_object`（文件/对象元数据）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | 文件 ID（`file_id`；沿用原 `platform.file.id`） |
| store_id | uuid NULL | 所属站点（逻辑引用 `shared.store.id`）；`is_shared=false` 时必填；公司/平台共享文件为 `NULL` |
| is_shared | boolean NOT NULL DEFAULT false | 是否公司/平台级共享对象（可被多站点/多域引用）；与 `store_id` 互斥约束 |
| source_domain | varchar(32) NOT NULL | 来源/创建方域：`product` / `marketing` / `trade` / `service` / `finance` / `intelligence` / `platform` / `shared` |
| purpose | varchar(64) NOT NULL | 用途：`product_upload` / `media_gen` / `campaign_asset` / `migration` / `export` / `logistics_label` / `email_asset` / `evidence` / `avatar` / `other` |
| storage_provider | varchar(24) NOT NULL DEFAULT 's3' | 对象存储后端：`s3` / `r2` / `minio`（配置化，记录对象所在后端） |
| bucket | varchar(128) NOT NULL | 存储桶 |
| object_key | varchar(512) NOT NULL | 最终不可变对象 key（由服务端生成，绑定 `file_id + sha256 + 规范化扩展名`）；不接收客户端指定最终 key |
| filename | varchar(256) NOT NULL | 原始文件名（展示用，下载时做安全编码） |
| mime_type | varchar(128) NOT NULL | MIME 类型（预签名绑定，完成后服务端 HEAD 校验） |
| size_bytes | bigint NOT NULL | 大小（字节，`CHECK (size_bytes >= 0)`） |
| sha256 | varchar(64) NULL | 内容 SHA-256（完成后校验/写入；`object_key` 绑定依据） |
| status | varchar(16) NOT NULL DEFAULT 'pending_upload' | `pending_upload` / `pending_scan` / `available` / `quarantined` / `deleted` |
| scan_status | varchar(16) NOT NULL DEFAULT 'pending' | 病毒/内容扫描：`pending` / `passed` / `failed` |
| scan_result | jsonb NULL | 扫描摘要（引擎、命中类型、时间；不含敏感原文） |
| quarantine_reason | text NULL | 隔离原因 |
| uploaded_by | uuid NULL | 上传人用户 ID（逻辑引用 `platform.app_user.id`；系统/服务生成为 NULL） |
| expires_at | timestamptz NULL | 临时上传/未完成对象过期时间；过期由清理任务删除对象并置 `deleted` |
| deleted_at | timestamptz NULL | 软删时间 |
| created_at / updated_at | timestamptz | 审计 |
| version | integer NOT NULL DEFAULT 1 | 乐观锁（状态流转） |

- 约束：
  - `CHECK ((is_shared AND store_id IS NULL) OR (NOT is_shared AND store_id IS NOT NULL))`；
  - `CHECK (status IN ('pending_upload','pending_scan','available','quarantined','deleted'))`；
  - `CHECK (scan_status IN ('pending','passed','failed'))`；
  - `UNIQUE (bucket, object_key)`；索引 `(store_id, purpose, created_at desc)`、`(source_domain, created_at desc)`、`(status, created_at)`、`(sha256)`；部分索引 `(expires_at) WHERE status='pending_upload'`。
- 状态机：`pending_upload`（presign 创建，绑定 MIME/大小上限与临时 key）→（complete 校验通过）`pending_scan` →（扫描通过）`available` /（扫描失败）`quarantined`；`available → quarantined`（复扫/举报）；`pending_upload` 过期 → `deleted`；`available/quarantined → deleted`（仅软删，对象按保留策略延后物理删除）。`quarantined`/`pending_scan`/`pending_upload` 均不可下载，下载返回 `SHARED_FILE_SCAN_PENDING` / `SHARED_FILE_QUARANTINED`。
- 上传流程：`POST /files/presign` 插入 `pending_upload` 记录并返回临时 key 预签名 URL（签名固定 Content-Type 与长度上限）；客户端直传对象存储；`POST /files/complete` 由服务端 HEAD 校验 size/mime/sha256，通过后服务端复制/移动到最终不可变 key、删除临时对象，置 `pending_scan`（或扫描异步触发）；扫描结果回写 `available`/`quarantined` 并发事件。禁止仅凭 `file_id` 下载：下载需站点范围 + 业务引用读权限（见 `file_link` 与 `./api-design.md` §4.3）。
- 与平台导出：`platform.export_job.file_id` 逻辑引用本表；导出完成由平台服务以 `source_domain='platform'`、`purpose='export'` 创建/关联本表并写 `file_link`（`domain='platform', entity_type='export_job'`）。
- 与 `platform.file` 收敛：原数据整表迁移并保留 `id`；原 `purpose`/`ref_type`/`ref_id` 迁移为 `source_domain` + 新 `file_link`；`is_platform_shared` 映射为 `is_shared`。

#### `shared.file_link`（文件—业务对象关联）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| file_id | uuid NOT NULL FK → file_object.id | 文件 |
| store_id | uuid NULL | 关联实体所属站点（冗余用于 RLS；共享实体可空） |
| domain | varchar(32) NOT NULL | 业务对象归属域：`product` / `marketing` / `trade` / `service` / `finance` / `intelligence` / `platform` |
| entity_type | varchar(64) NOT NULL | 业务对象类型（如 `spu`、`sku`、`content_draft`、`asset`、`media_gen_draft`、`listing`、`campaign`、`customer`、`ticket`、`export_job`、`approval_request`、`purchase_order`、`refund`） |
| entity_id | varchar(64) NOT NULL | 业务对象 ID（UUID 或业务编码字符串，统一按域内主键/`code` 约定） |
| role | varchar(32) NOT NULL DEFAULT 'attachment' | 关联角色：`attachment` / `main_image` / `thumbnail` / `evidence` / `export` / `receipt` / `reference` / `avatar` / `evaluation` |
| created_by | uuid NULL | 关联创建人（服务调用可空） |
| created_at | timestamptz | 创建时间 |

- 约束：`UNIQUE (file_id, domain, entity_type, entity_id, role)`；索引 `(domain, entity_type, entity_id)`、`(store_id)`、`(file_id)`。
- 写入方：仅允许对象所属业务域（通过共享库在业务事务内写）或平台内部服务（导出/迁移）；共享底座不校验业务实体是否存在（跨 schema），由调用方域内校验并负责撤销；不得跨域给他人实体挂链接。
- 读取/下载授权：调用方需具备 `domain` 域读权限 + 站点范围，并由业务域确认对该 `entity_type/entity_id` 的读权限（共享库回调/业务域授权接口）；共享文件（`is_shared=true`）需 `platform:file` 或 `platform:admin`，或所属域共享读权限（如素材库）。无链接的孤儿文件仅上传人本人或 `platform:admin` 可读。
- 删除：`file_link` 可按域清理/撤销；撤销全部链接后 `file_object` 不立即物理删除，由清理任务按 `purpose` 保留策略与引用检查（无链接 + 超期）软删；`service`/`finance` 等敏感附件保留策略按隐私要求另行确认。
- 说明：业务域可继续在自身表存 `file_id`/`object_ref`（如商品 `asset.file_id`、`crawl_artifact.object_ref`）；`file_link` 是统一关联与下载授权索引，不复制业务数据。

### 3.5 幂等记录

#### `shared.idempotency_record`（写接口幂等记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| operation | varchar(160) NOT NULL | 操作标识：`<domain>:<METHOD>:<route>`（如 `product:POST:/api/v1/product/crawl-tasks`、`shared:POST:/api/v1/shared/files/presign`） |
| actor_key | varchar(128) NOT NULL | 调用者隔离键：`user:<user_id>` / `agent:<agent_run_id>` / `service:<service_name>`（同一操作不同调用者互不共享响应） |
| idempotency_key | varchar(128) NOT NULL | 调用方 `Idempotency-Key`（ULID/UUID/自定义，建议 ≤128） |
| request_hash | varchar(64) NOT NULL | 规范化请求哈希（method + path + 关键 body + store_id；SHA-256），用于检测同键不同请求 |
| status | varchar(16) NOT NULL DEFAULT 'in_progress' | `in_progress` / `completed` / `failed` |
| response_status | integer NULL | 首次响应 HTTP 状态码 |
| response_body | jsonb NULL | 首次响应 `data`/错误体摘要（≤32KB；大响应写 `response_ref`） |
| response_ref | text NULL | 大响应对象存储引用（bucket/key，用于重放较大结果） |
| resource_type | varchar(64) NULL | 首次创建/变更的资源类型（便于追踪） |
| resource_id | varchar(64) NULL | 资源 ID |
| locked_until | timestamptz NULL | `in_progress` 并发保护租约（超时可重入/回收） |
| created_at | timestamptz NOT NULL DEFAULT now() | 创建时间 |
| completed_at | timestamptz NULL | 完成/失败时间 |
| expires_at | timestamptz NOT NULL | 过期时间（按动作 TTL：写创建类 24h、外部调用类 7d，默认 24h） |

- 约束：`UNIQUE (operation, actor_key, idempotency_key)`；索引 `(expires_at)`（清理）、`(resource_type, resource_id)`。
- 语义：
  1. 首次请求 `INSERT ... status='in_progress'`（`ON CONFLICT` 检查）；同键同 `request_hash` 且 `completed`：直接返回保存的 `response_status` + `response_body`（大响应从 `response_ref` 读），响应头 `Idempotent-Replayed: true`。
  2. 同键不同 `request_hash` → `409 IDEMPOTENCY_CONFLICT`（不执行）。
  3. 同键仍 `in_progress` 且租约未过期 → `409 IDEMPOTENCY_IN_PROGRESS`（或按操作约定等待后重读）；租约过期可接管（更新 `locked_until`，旧执行结果丢弃/校验）。
  4. 成功响应（含确定性 4xx 业务拒绝）写 `completed` + `response_status/body`；5xx 非确定性错误写 `failed`（不缓存错误内容），允许同键重试重新执行并覆盖为 `in_progress`（或删除失败记录）。
  5. 跨域/跨调用者不复用；未带 `Idempotency-Key` 的写接口按 `api-conventions` 处理（要求幂等的必须拒绝 `400 VALIDATION_ERROR`）。
- 清理：定时任务删除 `expires_at < now()` 的记录（按主键分批）；清理不影响业务表。
- 与现行 `platform.idempotency_key` 收敛：改列映射 `scope → operation + actor_key`（若旧值不可拆分则迁移为 `operation=<scope>`、`actor_key='legacy'` 并自然过期），保留 `response_status/response_body_ref → response_ref` 语义。

### 3.6 事件底座（Outbox / Inbox / 契约）

#### `shared.event_contract`（事件契约注册表）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | uuid PK | |
| event_type | varchar(96) NOT NULL | 路由键/事件名：`<domain>.<aggregate>.<event>`（如 `trade.order.received`、`shared.file.ready`） |
| schema_version | smallint NOT NULL DEFAULT 1 | 事件 payload schema 版本（非破坏性变更可保持；破坏性变更递增并与旧版本并存过渡） |
| producer | varchar(32) NOT NULL | 生产域（`product` / `marketing` / `trade` / `service` / `finance` / `intelligence` / `platform` / `shared`） |
| aggregate_type | varchar(48) NOT NULL | 聚合类型（如 `sales_order`、`file`、`candidate`） |
| payload_schema | jsonb NOT NULL | JSON Schema（draft 2020-12），校验 `payload`；禁止 `$ref` 外部 URL |
| sample_payload | jsonb NULL | 合规示例（脱敏、不含密钥/PII 全量） |
| owner | varchar(64) NOT NULL | 事件 owner（域/团队，如 `Trade`） |
| description | text NULL | 用途、触发时机、投递语义 |
| status | varchar(16) NOT NULL DEFAULT 'draft' | `draft` / `active` / `deprecated` / `retired` |
| created_by / created_at / updated_at / updated_by | uuid / timestamptz | 审计 |
| version | integer NOT NULL DEFAULT 1 | 乐观锁 |

- 约束：`UNIQUE (event_type, schema_version)`；索引 `(producer, status)`、`(status)`；`CHECK (event_type ~ '^[a-z_]+(\.[a-z_]+){2,}$')`。
- 规则：仅事件 owner 可注册/更新自己域的事件契约（平台管理员治理）；`active` 至少一个版本；破坏性变更必须新增 `schema_version` 并把旧版本标 `deprecated`（说明下线时间）；Relay/应用在写入/发送前可按 active 契约校验（严格模式可配置）。`shared.*` 事件由共享底座注册；各业务域事件在实现阶段补充注册（与 `api-conventions.md` §3.2 事件清单对齐）。
- 治理：契约变更走代码评审 + 契约测试（Schemathesis/Pact）；不提供 Agent 自动修改能力。

#### `shared.outbox_event`（统一 Outbox）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | 内部顺序号（Relay 游标/排序） |
| event_id | varchar(64) NOT NULL UNIQUE | 对外事件 ID（`evt_` + ULID/UUID，时间有序优先） |
| event_type | varchar(96) NOT NULL | 事件类型/路由键（与 `event_contract.event_type` 一致） |
| schema_version | smallint NOT NULL DEFAULT 1 | payload schema 版本 |
| occurred_at | timestamptz NOT NULL DEFAULT now() | 业务事件发生时间（UTC） |
| producer | varchar(32) NOT NULL | 生产域（`product`/…/`platform`/`agent` 等） |
| aggregate_type | varchar(48) NOT NULL | 聚合类型 |
| aggregate_id | varchar(64) NOT NULL | 聚合 ID（业务对象 ID） |
| store_id | uuid NULL | 站点（公司级事件可空） |
| version | integer NOT NULL DEFAULT 1 | **事件信封的聚合版本**（非本表乐观锁；本表不提供业务更新） |
| idempotency_key | varchar(160) NOT NULL UNIQUE | 生产幂等键（建议 `<event_type>:<aggregate_id>:<version>` 或业务自然键） |
| trace_id | varchar(64) NULL | 链路追踪 ID（W3C traceparent/应用生成） |
| payload | jsonb NOT NULL DEFAULT '{}' | 事件载荷：ID + 必要摘要；禁止密钥/token/完整 PII |
| status | varchar(16) NOT NULL DEFAULT 'pending' | `pending` / `publishing` / `published` / `failed` / `dead` |
| attempts | integer NOT NULL DEFAULT 0 | Relay 已尝试次数 |
| locked_until | timestamptz NULL | `publishing` 租约到期时间（超时可回收重投） |
| locked_by | varchar(64) NULL | 领取该事件的 Relay 实例/Worker ID（观测与排障） |
| next_attempt_at | timestamptz NOT NULL DEFAULT now() | 下次可投递时间（指数退避） |
| last_error | varchar(512) NULL | 最近失败原因（脱敏） |
| published_at | timestamptz NULL | 投递成功时间 |
| created_at | timestamptz NOT NULL DEFAULT now() | 入队时间 |

- 约束：`CHECK (status IN ('pending','publishing','published','failed','dead'))`；索引 `(status, next_attempt_at, id)`（Relay 扫描，建议部分索引 `WHERE status IN ('pending','failed')`）、`(producer, occurred_at desc)`、`(aggregate_type, aggregate_id, occurred_at desc)`、`(event_type, created_at desc)`。
- 写入：业务域在**同一事务**内通过共享库 `emit_event` 插入（业务表 + Outbox 原子提交）；不直接执行外部 I/O；`producer` 由服务端从域上下文填充，不可伪造。业务域只能读/写自己 `producer` 的行（RLS/权限，见 §6）。
- Relay（独立 Worker/调度，`shared_worker` 角色）：
  1. 批量领取：`SELECT ... WHERE (status IN ('pending','failed') AND next_attempt_at <= now()) OR (status='publishing' AND locked_until < now()) ORDER BY id LIMIT :n FOR UPDATE SKIP LOCKED`；更新 `status='publishing'`、`attempts=attempts+1`、`locked_until=now()+lease`、`locked_by=:instance` 并提交（或同事务发布后更新，按实现二选一，需防重复发布；至少一次投递允许）。
  2. 投递 RabbitMQ（topic exchange，routing key=`event_type`，持久化消息 + publisher confirm）；成功后 `status='published'`、`published_at=now()`、`last_error=NULL`、清空 `locked_until/locked_by`。
  3. 失败：`attempts` 达上限前 `status='failed'`、`next_attempt_at = now() + backoff(attempts)`（如 5s/30s/2m/10m/1h，带抖动，上限 24h）、清空租约；超上限（默认 10 次）`status='dead'` 并触发告警/审计，不再自动重试，可经运维接口重试。
  4. 租约超时：`publishing` 且 `locked_until < now()` 视为 Worker 失联，可被其他 Relay 回收重新投递（`SKIP LOCKED` 保证同一时刻一个 Worker 领取）。
- 投递语义：**至少一次（at-least-once）**；不保证全局顺序；同一聚合按 `aggregate_id` 路由到同一队列时尽力保序，消费端需校验 `version`/状态防旧事件覆盖新状态。消费幂等由 `inbox_event` + 业务自然键共同保证。
- 载荷大小：建议 ≤ 256KB（超限拒绝并报 `SHARED_EVENT_PAYLOAD_TOO_LARGE`）；大内容存对象存储，payload 仅放引用/ID。
- 保留：`published` 保留 7–30 天（按域可配）后归档/删除；`dead` 保留至少 90 天或人工处置后删除；清理任务写审计。分区：当前单表，数据量超阈值（如 5,000 万行/月）后按 `created_at` 月分区，唯一键调整为 `(idempotency_key, created_at)` 并配合应用幂等（迁移时评估）；`event_id` 由时间有序 ULID 降低冲突。
- 与现行收敛：原 `platform.outbox_events` 与各域 `outbox_events` 的 `published_at IS NULL` 数据迁移为 `status='pending'`（`published_at` 非空迁为 `published`）；旧 Relay 在切换窗口内停用，禁用双写后旧表归档。

#### `shared.inbox_event`（消费幂等 Inbox）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial PK | 内部序号 |
| consumer_domain | varchar(32) NOT NULL | 消费域（`product`/…/`platform`） |
| consumer | varchar(96) NOT NULL | 消费者名称/处理器（如 `finance.profit_projection`、`service.order_read_model`），同域多消费者各自去重 |
| event_id | varchar(64) NOT NULL | 事件 ID（来自信封） |
| event_type | varchar(96) NOT NULL | 事件类型 |
| idempotency_key | varchar(160) NULL | 事件幂等键（辅助排查；去重以 `consumer + event_id` 为准） |
| store_id | uuid NULL | 站点（来自信封，便于按站点排查/清理） |
| status | varchar(16) NOT NULL DEFAULT 'received' | `received` / `processing` / `processed` / `failed` / `skipped` / `dead` |
| attempts | integer NOT NULL DEFAULT 1 | 已处理尝试次数 |
| last_error | text NULL | 最近失败摘要（脱敏） |
| received_at | timestamptz NOT NULL DEFAULT now() | 首次收到时间 |
| processed_at | timestamptz NULL | 处理完成/跳过时间 |
| expires_at | timestamptz NULL | 可选清理时间（或按保留任务按 `received_at` 清理） |

- 约束：`UNIQUE (consumer, event_id)`；索引 `(consumer_domain, status, received_at desc)`、`(event_type, received_at desc)`、`(received_at)`（清理/归档）。
- 处理协议（与业务写入同事务）：
  1. 消费开始：在消费者事务中 `INSERT INTO shared.inbox_event (consumer_domain, consumer, event_id, event_type, idempotency_key, store_id, status='processing') ON CONFLICT (consumer, event_id) DO NOTHING RETURNING id`。
  2. 插入成功 → 执行业务写入/状态更新 → 同事务更新本行 `status='processed', processed_at=now()` → 提交 → ACK。
  3. 插入冲突（已存在）：查询状态；`processed`/`skipped` → 直接 ACK（重复投递忽略）；`processing` → 可能并发/上次未完成，按消费者串行化或跳过，避免重复副作用；`failed` 可按重试策略重新处理（`attempts+1`）；`dead` 不自动处理，需运维处置。
  4. 处理异常 → 回滚事务（Inbox 插入/业务写入一起回滚），由队列投递重试重新进入；若需要记录失败，使用独立事务更新 `attempts`/`status='failed'`/`last_error`（注意避免与回滚竞争；推荐“至少一次 + 业务幂等”兜底）。
  5. 不关心/未订阅事件可 `status='skipped'`（同样占唯一键，防重复）；坏消息/超过最大重试由消费者标记 `dead` 并转 DLQ。
- 多个消费者（同域不同 projection）以 `consumer` 区分各自独立处理；不同域自然 `consumer_domain` 不同。
- 保留：默认 30–90 天（按域配置；财务、审计相关事件可延长）后清理；`dead` 至少保留 90 天并告警；清理任务只删过期行并写审计。
- 与现行收敛：原 `<domain>.event_inbox` 的 `event_id` 唯一迁移为 `consumer_domain=<domain>` + `consumer='<domain>.legacy'`（新消费者上线后各自新建记录），或切换窗口后旧表归档；确保切换期间不重复处理（按业务自然键 + 旧表记录）。

### 3.7 操作审计

#### `shared.audit_log`（操作审计，只追加/按月分区）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | bigserial NOT NULL | 分区内自增序号；主键 `(created_at, id)` |
| actor_type | varchar(16) NOT NULL | `user` / `agent` / `system` |
| actor_id | uuid NULL | 用户 ID / Agent 运行 ID（系统动作为空） |
| actor_name | varchar(128) NULL | 展示名快照（账号改名不回溯） |
| agent_run_id | uuid NULL | 逻辑引用 `agent.run.id`（Agent 发起时） |
| action | varchar(64) NOT NULL | 动作：`<domain>.<object>.<verb>`（如 `product.listing.publish`、`approval.approve`、`auth.login`、`shared.file.download`、`shared.store.status_changed`） |
| resource_type | varchar(64) NOT NULL | 资源类型（如 `listing`、`candidate`、`approval_request`、`store`、`file_object`、`export_job`） |
| resource_id | varchar(64) NOT NULL | 资源 ID（无具体资源用父对象/批次 ID；无对象如登录用 `-`/空串须文档约定，建议 `''` 允许） |
| store_id | uuid NULL | 站点（公司级/平台级可空） |
| result | varchar(16) NOT NULL | `success` / `denied` / `failed` |
| reason_code | varchar(64) NULL | 失败/拒绝原因码（如 `SITE_SCOPE_DENIED`、`FORBIDDEN`、`IDEMPOTENCY_CONFLICT`） |
| diff | jsonb NULL | 变更前后摘要（脱敏、白名单字段；大对象不放审计，仅放 object ref/摘要） |
| ip | inet NULL | 来源 IP（服务/系统可空） |
| user_agent | varchar(512) NULL | 来源 UA |
| request_id | varchar(64) NULL | 请求 ID |
| trace_id | varchar(64) NULL | 链路追踪 ID |
| created_at | timestamptz NOT NULL DEFAULT now() | 发生时间（分区键） |

- 主键/分区：`PRIMARY KEY (created_at, id)`，`PARTITION BY RANGE (created_at)` 按月分区（如 `audit_log_2026_12`），默认分区兜底并在告警时创建下月分区；`id` 全局序列 `bigserial` 仅用于表内排序，查询必须带时间范围以裁剪分区。
- 索引：`(resource_type, resource_id, created_at desc)`、`(actor_id, created_at desc)`、`(action, created_at desc)`、`(store_id, created_at desc)`；可按 `(result, created_at)` 过滤失败/拒绝。
- 写入规则：
  - 成功写动作：在业务事务/请求处理链中写审计（`success`）；若审计写失败不应静默（至少日志/告警）；关键领域（财务、审批、外部发布、权限变更）审计与业务同事务或可靠异步（Outbox）保证不丢。
  - 拒绝/失败：`denied`（权限/站点越权、审批自批等）在独立事务写，避免被业务回滚吞掉；`failed` 按失败位置在回滚后独立事务写。
  - 只追加：数据库权限禁止应用 `UPDATE/DELETE`；不存明文密码/token/密钥/完整信用卡等；`diff` 按字段白名单 + 脱敏函数生成（`created_by/updated_by` 等 ID 可留，PII 超范围禁止）；导出/查看审计的访问本身也写审计（`shared.audit_log` 查询动作可由 API 层额外写，注意日志风暴与采样规则）。
  - `platform.login_audit` 保留为认证专用安全日志（登录失败原因、IP/UA、账号哈希等）；通用审计可同时记录 `action='auth.login'` 摘要，或由平台服务按需写入，避免与 `login_audit` 重复存储明细（推荐：`login_audit` 存明细，`shared.audit_log` 仅在需要统一审计视图时写摘要）。
- 保留/合规：保留年限按合规（建议 ≥ 3 年，财务/审批 ≥ 7 年可配置）；到期仅允许按分区归档/删除，须审计与审批（`platform:admin` 审批流程）；星号/PII 清理请求按隐私留存策略执行并记录 `audit_log`。不提供 API 物理删除。
- 查询：`GET /api/v1/shared/audit-logs`（`platform:audit_read` + 站点范围；跨站需 `site_scope=all`）；返回脱敏结果，不返回 `diff` 中的敏感字段（按角色二次脱敏）。
- 与现行 `platform.audit_log` 收敛：整表迁移（历史数据可保留原 `id` 但不保证跨分区连续）、字段 `meta → diff` 兼容处理；平台 `/audit-logs` 改为代理/别名至 `/api/v1/shared/audit-logs`。

---

## 4. 表清单与职责

| 表 | 主键 | 站点字段 | 可变性 | 主要写入方 | 主要读取方 |
|---|---|---|---|---|---|
| `shared.store` | uuid | 表本身为站点主数据（RLS 按 site_scope 裁剪） | 可变（乐观锁 `version`） | `/api/v1/shared/stores`（`platform:admin`）/迁移 seed | 全部域、前端、平台 IAM/连接 |
| `shared.dictionary_type` | uuid | 无（公司级） | 可变（乐观锁） | 平台管理员 | 全部域、前端 |
| `shared.dictionary_item` | uuid | 无（公司级） | 可变（乐观锁） | 平台管理员 | 全部域、前端 |
| `shared.code_sequence` | uuid | 无 | 定义可变（乐观锁） | 平台管理员/迁移 seed | 取号服务、平台管理员 |
| `shared.code_sequence_counter` | uuid | 无（`scope_key` 可含站点） | 内部递增 | 共享库/内部取号服务 | 各域服务 |
| `shared.file_object` | uuid | `store_id` NULL=共享 | 状态推进 + 软删 | 文件服务、业务域上传、平台导出 | 业务域、前端、平台 |
| `shared.file_link` | uuid | `store_id` NULL=共享 | 可增删 | 所属业务域/平台服务（共享库） | 下载授权、清理 |
| `shared.idempotency_record` | uuid | 无（`actor_key` 隔离） | 状态推进/过期清理 | 共享幂等中间件 | 幂等中间件、运维 |
| `shared.event_contract` | uuid | 无 | 可变（版本化） | 事件 owner/平台管理员 | 开发/CI 契约测试、Relay、运维 |
| `shared.outbox_event` | bigserial | `store_id` 可空 | 插入 + Relay 状态推进 | 各域（共享库，同事务） | Relay、运维 |
| `shared.inbox_event` | bigserial | `store_id` 可空 | 插入 + 消费状态推进 | 各域消费者（共享库，同事务） | 消费者、运维 |
| `shared.audit_log` | `(created_at, id)` | `store_id` 可空 | 只追加/只读 | 全部域/中间件（共享审计库） | 平台审计查询（`platform:audit_read`） |

---

## 5. 保留、分区与归档策略

| 对象 | 保留 | 分区 | 清理/归档动作 |
|---|---|---|---|
| `store` / `dictionary_*` / `code_sequence` / `code_sequence_counter` | 长期 | 无 | 状态停用/归档，不物理删除；字典项历史保留供解析；计数表永久保留防重号 |
| `file_object` 元数据 | 业务留存期（隐私/财务按域要求） | 无 | 无引用 + 超期软删；对象存储按生命周期规则清理；物理删除前检查引用 |
| `file_link` | 随业务对象 | 无 | 业务对象删除/解除引用时清理；孤儿链接巡检 |
| `idempotency_record` | 过期即删（TTL 24h–7d） | 无 | 分批删除 `expires_at < now()`（大表按时间索引） |
| `event_contract` | 长期（retired 保留） | 无 | retired 版本的 payload 说明保留，便于历史事件解析 |
| `outbox_event` | `published` 7–30 天；`dead` ≥90 天 | 当前不分区；超 5,000 万行/月评估按月分区 | 归档/删除已 published；dead 人工重试或归档，清理写审计 |
| `inbox_event` | 30–90 天（财务/审计可延长） | 同上 | 按 `received_at` 分批删除；dead 保留 ≥90 天 |
| `audit_log` | ≥3 年（财务/审批 ≥7 年，按合规配置） | 按月 RANGE 分区；`PK (created_at, id)` | 到期按分区归档/删除（审批 + 审计）；不可 UPDATE/DELETE 行 |

- 所有清理/归档任务由 `shared_worker` 执行并记录 `audit_log(action='shared.retention.cleanup' / 'shared.audit.archive')`；清理失败告警。
- 大表巡检：`outbox_event` 待投递积压、`dead` 数量、`inbox_event` dead 数量、`idempotency_record` 行数、分区大小；阈值告警。

---

## 6. 权限、RLS 与数据库角色

### 6.1 角色与授权

| 角色 | 用途 | 表级权限（摘要） |
|---|---|---|
| `shared_migrator`（迁移/DDL） | Alembic/迁移独占 | 建表/索引/分区/seed；不用于运行时 |
| `app_domain`（运行时，所有域共用或按域区分） | API/Worker 业务处理 | `store`、`dictionary_*`、`event_contract`：SELECT；`file_object`/`file_link`：经共享库 INSERT/SELECT/按状态 UPDATE（仅本域 source_domain/link）；`outbox_event`：INSERT + SELECT 仅 `producer = app.domain`；`inbox_event`：INSERT/SELECT/UPDATE 仅 `consumer_domain = app.domain`；`idempotency_record`：经中间件读写；`code_sequence`：EXECUTE 函数；`audit_log`：INSERT（仅 append 函数） |
| `shared_worker`（Relay/扫描/清理） | 后台 Worker | `outbox_event` 全状态推进/读取；`inbox_event` 只读/清理；`file_object` 扫描状态更新/过期清理；`idempotency_record` 过期清理；`audit_log` 只读（清理/归档任务）；不访问业务 schema |
| `analytics_ro`（数据域只读副本） | 分析/语义层 | SELECT `store`、`dictionary_*`、`event_contract`、`file_object` 元数据（按副本策略）；不读业务敏感 payload/审计明细（另按审计权限） |
| `platform_admin_app` | 平台管理 API | 经 `app_domain` + 权限点执行；不设绕行 BypassRLS 的应用账号（管理写也走站点/权限校验与审计） |

- DB 权限实现：各域模块共用一个应用数据库角色或按域细分（推荐按域角色 `app_product`、`app_trade`… 以便 `producer/consumer_domain` 会话变量与授权更强隔离：`app_product` 仅能写 `producer='product'` 的 Outbox、`consumer_domain='product'` 的 Inbox；运行时用 `SET LOCAL app.domain='product'`）。`SET LOCAL app.user_id/app.role/app.site_scope/app.domain` 每请求事务设置，事务结束自动失效；连接池归还前 `RESET`/`DISCARD ALL`；上下文缺失时 RLS 拒绝。
- 内部函数以 `SECURITY DEFINER`（固定 `search_path=shared,pg_catalog`）提供最小写入面：`shared.emit_event(...)`、`shared.reserve_code(...)`、`shared.write_audit(...)`、`shared.begin_idempotency(...)` 等；函数内校验参数与调用角色，不开放全表任意 SQL。

### 6.2 RLS 策略（关键表）

| 表 | 策略（示意） |
|---|---|
| `store` | `ENABLE ROW LEVEL SECURITY`；`USING (current_setting('app.site_scope', true) = '*' OR id = ANY(string_to_array(current_setting('app.site_scope', true), ',')::uuid[]))`；无上下文 → 拒绝。管理角色沿用同一策略（`site_scope=all` 设 `*`） |
| `file_object` | `store_id IS NULL` 公司共享：仅当 `is_shared=true` 且调用具 `platform:file`/`platform:admin` 或经业务共享读授权（应用层二次校验）；站点文件：`store_id = ANY(scope)`；Worker 角色可 BYPASS 仅用于扫描/清理（单独角色） |
| `file_link` | `store_id IS NULL OR store_id = ANY(scope)`；写入在业务事务内（域角色仅能写 `domain=app.domain` 的链接） |
| `outbox_event` | 域运行时角色：`USING (producer = current_setting('app.domain', true)) WITH CHECK (producer = current_setting('app.domain', true))`；Relay 角色可读写全部（专用角色） |
| `inbox_event` | 域运行时角色：`consumer_domain = current_setting('app.domain', true)`；Worker 只读/清理专用角色 |
| `audit_log` | `store_id IS NULL OR store_id = ANY(scope)`；仅经查询 API + `platform:audit_read` 访问；应用直接查询被 API 层权限+脱敏；`app_domain` 仅 INSERT（append 函数） |
| `idempotency_record` | 仅共享函数/中间件读写；应用角色不直接 SELECT 全表（防止跨调用者读取响应）；运维只读角色按需授予 |
| `dictionary_*`、`event_contract` | 公司级基础表：`app_domain` SELECT；写仅 `platform_admin_app`（经 API 权限 `platform:admin`）；RLS 可选按角色（仅 SELECT policy） |
| `code_sequence` / `code_sequence_counter` | 应用角色无直接表权限，仅 EXECUTE `shared.reserve_code`；`platform_admin_app` 可 SELECT 定义表（只读查看）；计数表仅共享函数/运维查询 |

> 原则：RLS 兜底 + 表级 GRANT 最小化 + 应用层权限点三重防护；RLS 策略改动需专门迁移与越权回归测试（含连接池复用并发测试）。

---

## 7. 与现行 `platform` schema 的迁移与收敛方案

### 7.1 迁移步骤（分阶段、可回滚）

| 阶段 | 动作 | 判定/回滚 |
|---|---|---|
| P0 建底座 | 新建 `shared` schema 与全部 baseline 表（Alembic 前置）；seed 系统字典（currency/country/timezone/unit/platform/carrier）；创建内部函数与角色授权 | 不影响现有服务；可整 schema 回滚 |
| P1 迁主数据 | 复制 `platform.store → shared.store`（保留 UUID、code、时间字段）；复制 `platform.file → shared.file_object`（按原 `ref_type/ref_id` 生成 `file_link`，`is_platform_shared → is_shared`）；`platform.file` 与业务表中的 `file_id` 不变 | 校验行数/抽样哈希；旧表保留只读；新表为读主，**单一读路径**切换前需回归 |
| P2 切写入 | 上线共享库/中间件：新写请求写 `shared`（Store/File/Audit/Idempotency/Outbox/Inbox）；业务域与平台停止写旧表；旧表在切换窗口做一次性补迁（按 `created_at` 增量）；旧 Relay 停用，新 Relay 启动 | 对账（数量、ID 抽样、事件 pending/dead 数）；观察 24–48h；旧表不删 |
| P3 下线旧表/路径 | 旧路径 `/api/v1/platform/stores`、`/files/*`、`/audit-logs` 保留别名/转发一个版本周期后下线；旧表（`platform.store`/`file`/`audit_log`/`idempotency_key`/`outbox_events`/`event_inbox` 与各域 `outbox_events`/`event_inbox`）归档 30 天后删除 | 无调用方、无写入、无回滚需求；更新 `platform` 文档章节为历史/引用说明 |
| P4 沉淀 | 事件契约注册表补齐各域事件；清理过渡双写/别名代码；补充契约测试与保留任务 | 契约测试与压测通过 |

### 7.2 约束与注意点

1. **禁止长期双写**：同一份数据的“准则/唯一写”在任一时刻只有一个（切换前旧表、切换后 shared），过渡窗口靠只读兼容与增量补迁；避免出现审计/幂等双来源不一致。
2. **ID 保持不变**：`store.id`、`file.id`、业务表中 `store_id`/`file_id` 不重编号；旧表历史 `audit_log.id` 迁移保留不保证跨分区连续即可（审计按时间+actor+resource 查询为主）。
3. **跨 schema FK**：`platform.user_site_scope.store_id`、`platform.connection.store_id`、各业务域 `store_id` 在当前 DDL 中若存在 `FK → platform.store` 需在本迁移中先删除外键约束再切换指向（或迁移后重建逻辑约束 + 应用校验）；`shared` 不接收跨 schema FK。
4. **权限回归**：`platform` 的站点范围查询（`user_site_scope` 联表）改为查 `shared.store` / 经共享站点 API；`/api/v1/auth/me` 返回的 `site_scope` 结构不变。
5. **通知/导出**：`platform.export_job.file_id` 继续存在并引用 `shared.file_object.id`；导出完成后发 `shared.file.ready`（原 `platform.file.ready` 过渡期可双发后下线，消费者需确认迁移）。
6. **Agent 运行时**：`agent` schema 表不迁移；运行时写事件/审计/文件通过共享库（服务端身份）并受 Tool Gateway 约束；`agent.run_id` 仍为逻辑引用。
7. **测试**：迁移需含行数/抽样比对、RLS 越权（跨站点/跨域 producer/consumer 读写）、幂等重放、Outbox Relay 重试/死信、文件状态机与下载授权的回归测试；Alembic baseline 需在空库与旧库升级两条路径均通过。

---

## 8. 待确认项（数据模型）

1. **schema 清单同步**：`data-model-conventions.md` 目前只列 7 个业务 schema + `agent`；是否确认将 `shared` 写入全局约定（本文按目标态先定义；需同步约定与 `domain-module-design.md` §7.1）。
2. **站点主数据收敛**：`platform.store → shared.store` 为本文推荐方案；若平台团队坚持保留在 platform，则 `shared` 仅以逻辑引用/只读副本使用站点数据，需调整 `store` 归属与迁移章节（会影响 IAM/连接外键与 `/stores` 路径）。
3. **Outbox/Inbox 单表 vs 每域表**：本文推荐单表 + `producer`/`consumer` RLS 隔离，便于统一 Relay/重放/监控；如需强物理隔离可保留每域表 + 共享 Relay 视图（成本是迁移与监控复杂度上升）。
4. **事件分区阈值**：`outbox_event`/`inbox_event` 何时按月分区、唯一键调整策略（分区后全局唯一需应用幂等/ULID 兜底）需在压测后敲定。
5. **审计保留与合规**：审计保留年限、WORM/归档介质、敏感 `diff` 是否允许存业务字段（当前仅白名单）、跨站审计查询的授权角色与审批要求待合规确认。
6. **文件扫描与存储**：扫描引擎、隔离后处理（人工复核/删除）、对象存储桶按站点或按域划分、CDN 与私有下载签名有效期、敏感文件加密方式待平台/安全确认。
7. **文件授权回调**：`file_link` 下载时业务域读权限的统一校验方式（共享库直查域表不行；需域提供授权回调/集中授权服务），实现方案待定。
8. **字典写入边界**：业务域是否需要申请新增字典项的子流程（避免每项都找平台管理员），以及字典多语言/展示 fallback 规则。
9. **编号连续性**：业务是否要求编号连续无空洞（如财务单号）；当前设计允许空洞（并发/回滚/重试），若需连续则放弃并发发号或后置补号机制并评估风险。
10. **幂等响应保存范围**：大响应改存 `response_ref` 的阈值、TTL 按动作的最终清单、5xx 是否保留失败记录、`in_progress` 并发请求是返回 409 还是等待重放，需与各域中间件实现统一。
11. **平台文档同步**：`platform/data-model-design.md` §2.1/2.7/2.8 与 `platform/api-design.md` 的对应章节在收敛后应删除或标注为历史，避免双份规范；本次仅在文档顶部加收敛说明，待平台域负责人确认后做删改。
