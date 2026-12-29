# 步骤 05 子计划：集成、兼容别名与全量验收

## 1. 目标

将 00–04 阶段交付的共享底座模块集成为可启动、可回归的完整实现：
1) 核对 `app/main.py` 中所有共享路由、内部路由、异常处理、中间件、初始化；
2) 实现文档承诺的过渡期平台旧路径别名并加废弃响应头；
3) 新增端到端验收测试覆盖主要用户旅程与跨模块组合；
4) 跑全量测试、编译、迁移升降级并记录结果；
5) 同步所有 README/spec 索引与已知限制（含未实现的生产适配器/分区等）。

## 2. 依据

- API 路径收敛：`../../README.md`「与现有文档的收敛关系」、`../../api-design.md` §7（页面映射/旧路径过渡）、`../../data-model-design.md` §7（迁移收敛）
- 阶段 00–04 的 `plan.md`/`tasks.md` 接口契约
- 仓库规程：`../../../../../AGENTS.md`（目录 README）、`../../../../../README.md`、`backend/README.md`
- 通用约定：`../../../../api-conventions.md`（信封/request_id/错误码/幂等）、`../../../../data-model-conventions.md`

## 3. 交付物与文件

| 文件 | 责任 |
|---|---|
| `backend/app/shared/api/compat.py` | `router`（`GET /stores` 旧路径别名）；`DeprecationMiddleware`（对 `/api/v1/platform/stores`、`/api/v1/platform/files/*`、`/api/v1/platform/audit-logs` 响应加 `Deprecation: true` 与 `Link: </api/v1/shared>; rel="successor-version"`） |
| `backend/app/main.py` | 挂载 `shared_files.router`/`shared_audit.router` 到 `/api/v1/platform`（`include_in_schema=False`，过渡别名）；挂载 `shared_compat.router` 到 `/api/v1/platform`（仅 GET `/stores`）；注册 `DeprecationMiddleware`；最终核对所有 shared 路由（codes/audit/stores/dictionaries/files public+internal/events/compat） |
| `backend/tests/test_shared_acceptance.py` | 端到端验收测试（§5） |
| `backend/README.md` | 更新：共享模块目录/路由、环境变量（`SHARED_DB_SCHEMA`、`SHARED_STORAGE_DIR`、`SHARED_STORAGE_BUCKET`、`SHARED_INTERNAL_TOKEN`、`SHARED_EVENT_PUBLISH_URL`）、依赖（`python-multipart`、`jsonschema`）、Celery 队列 `shared.events`、验证命令 |
| `backend/app/README.md` | 子目录增加 `shared/` 及职责；更新文件说明（`main.py` 路由） |
| `backend/app/shared/README.md` | 完整文件/子目录清单与作用（api/services/adapters/workers/models/seed/context/schemas）；实现与设计偏差/后续项 |
| `spec/domains/shared/README.md` | 增加「开发步骤」链接到 `steps/README.md`、`steps/status.md`；必要时同步“收敛/实现状态”说明（如 audit 分区、Redis 缓存未实现等以 steps 状态为准） |
| `spec/domains/shared/steps/status.md` | 全部阶段完成后更新：状态/进度/完成时间、验证记录、限制/后续项 |
| `spec/domains/shared/steps/README.md` | 如阶段实际范围/任务数与本计划有调整，回写总览表/接口表（保持与各阶段 tasks 一致） |
| `README.md`（根目录） | `spec/domains/` 文档索引补充 `shared/steps/` 的总览（可选但推荐；按项目 README 描述每个目录/文件的约定） |

## 4. 兼容别名实现（`app/shared/api/compat.py` + `main.py`）

- `DeprecationMiddleware(BaseHTTPMiddleware)`：仅当 `request.url.path` 命中以下前缀时在响应写头：
  - `"/api/v1/platform/stores"`（精确或带 `/`）
  - `"/api/v1/platform/files/"` 或 `"/api/v1/platform/files"`（精确）
  - `"/api/v1/platform/audit-logs"`
  - 写 `Deprecation: true`、`Link: </api/v1/shared>; rel="successor-version"`；其他路径不改动。保留 `RequestContextMiddleware` 的 `X-Request-Id`/`X-API-Version` 头。
- 路由复用（不加 `/api/v1/shared` 前缀的共享路由已按阶段 01–04 规范）：
  - `main.py`：`app.include_router(shared_files.router, prefix="/api/v1/platform", include_in_schema=False)` 提供 `/api/v1/platform/files/presign|complete|...`、`GET /files/{id}`、`POST /files/{id}/actions/delete` 别名；`app.include_router(shared_audit.router, prefix="/api/v1/platform", include_in_schema=False)` 提供旧 `/audit-logs`；**不**把 `internal_router` 挂到 platform 前缀。
  - `compat.router` 定义 `GET /stores`（相对路径）：`get_actor`、`apply_rls_context`、query `status/page/page_size`，调用 `services/stores.list_stores` + `store_to_dict`，返回 `ok(request, page_result(...))`；不提供旧路径写接口（`/api/v1/platform/stores` 仅 GET，与平台域文档一致）。
  - 旧文件路由复用共享路由函数时，因为文件路由内部通过 `request.url.path` 生成幂等操作标识，旧/新路径的 `Idempotency-Key` 命名空间不同（可接受；如需共享幂等结果后续再评估）。
  - 别名不加 `require_shared_permission("platform:admin")` 之外的额外权限；与共享接口同权限/站点范围/审计/幂等/错误码。
- 检查 `dev_platform` 现有 `/api/v1/platform/approvals` 不冲突；`main.py` 保留原路由与异常处理器；`/healthz` 保持可用。

## 5. 端到端验收测试（`tests/test_shared_acceptance.py`）

使用现有 `client`/`reset_state` fixtures（每个测试 reset DB + seed），并借助 `get_storage().put_bytes` 模拟直传。至少覆盖：

1. **主旅程**：
   - 用 `Idempotency-Key` 调 `POST /api/v1/shared/stores` 创建 `S01`（admin）→ 201；重放同键返回同 id 且 `Idempotent-Replayed: true`。
   - `GET /api/v1/shared/bootstrap` 返回 S01 与默认字典（currency 含 USD）→ 200。
   - `POST /api/v1/shared/dictionaries/currency/items` 新增 `SGD`（admin，带幂等键）→ 201；`GET .../items` 含 SGD，ETag 变化；旧 ETag `If-None-Match` 不再 304。
   - `POST /api/v1/shared/files/presign`（admin，`purpose=product_upload`，带 `store_id`、`ref={domain:"product",entity_type:"spu",entity_id:"uuid-spu-test",role:"main_image"}`、`Idempotency-Key`）→ 200 得 file_id/temp key；`get_storage().put_bytes(temp_key, b"...", mime_type="image/png")`；`POST /files/complete`（同幂等键或新键）→ `pending_scan`；`POST /api/v1/shared/internal/files/{id}/scan-result`（`X-Service-Name: product`）`passed` → `available`；`GET /files/{id}?download=true` → download.url；`GET /api/v1/shared/audit-logs`（`platform:audit_read`）能查到 `shared.store.create`、`shared.file.download` 等动作。
   - `POST /api/v1/shared/internal/codes/reserve`（`X-Service-Name: product`，`{"domain":"product","code_type":"spu"}`）→ `items[0].formatted == "SPU-1001"`（DB reset 后计数从 1；若测试中其他操作已取号则只断言格式 `SPU-\d+` 与增量；本测试控制先调用）。
   - 站点 `POST /stores/{id}/actions/disable`（带 version、幂等键）→ disabled；outbox 表中存在 `shared.store.status_changed` 等事件（pending）。用 `relay_pending_outbox(publisher=fake, session_factory=SessionLocal)` 触发后状态 published；随后 `GET /api/v1/shared/events/outbox?status=published` 能查到；publisher 收到含 `event_id/event_type/...` 的 envelope。
   - 事件契约 + Inbox 路径：`POST /api/v1/shared/events/contracts` 创建自定义 `custom.demo.flow_succeeded` draft → `activate`；调用共享库 `emit_event` 写入合法 payload 的成功事件（或直接用已有事件）；
     `consume_once(db, consumer_domain="platform", consumer="platform.demo", envelope=..., handler=...)` 首次 processed、重复 duplicate（handler 只一次），并在 `GET /events/inbox` 可见。
2. **权限与站点隔离**：受限权限头 `X-Permissions: product:read` 调 `POST /stores`/`POST /dictionaries`/`GET /audit-logs`/`GET /events/outbox` 均 403；站点受限用户（`X-Site-Ids: uuid-other`）访问他站 store/file 得 403（`SITE_SCOPE_DENIED` / `SHARED_FILE_DOWNLOAD_DENIED` 按接口）；内部接口缺 `X-Service-Name` 401。
3. **过渡别名**：`GET /api/v1/platform/stores` 返回分页站点且响应头 `Deprecation: true`、`Link` 含 `/api/v1/shared`；`GET /api/v1/platform/audit-logs`（`platform:audit_read`）可用且带 Deprecation 头；`POST /api/v1/platform/files/presign`（带幂等键）可用且带 Deprecation 头；别名不在 OpenAPI schema（`/openapi.json` 不含这些 alias path）或至少 `include_in_schema=False` 生效（测试可断言 openapi 无 `/api/v1/platform/files/presign`）；原 `/healthz` 返回 200。
4. **信封与错误**：主旅程成功响应均带 `code:"OK"`, `request_id`, `trace_id`；错误响应（如非法 purpose、重复 store code）带统一信封和错误码；`X-Request-Id` 若传入原样返回（由中间件既有行为保证，可轻断言）。
5. **全量验证命令记录**：T5.4 运行 `cd backend && uv run pytest -q`（记录通过数）、`uv run python -m compileall -q app tests alembic`、`uv run pytest -q tests/test_infra.py -q`（含 SQLite Alembic upgrade/downgrade head=0005），结果写入 `../status.md`。

## 6. 文档同步与限制记录

- 在 `spec/domains/shared/steps/status.md` 记录最终验证输出摘要与以下已知限制/后续项：
  1. 真实 PostgreSQL RLS 未实跑（仅迁移 SQL 源检查与 SQLite 兼容测试）；生产需 PG 集成测试；数据库角色/GRANT（`app_domain`/`shared_worker`/`analytics_ro`、BYPASSRLS）未包含在 Alembic 迁移中，需部署脚本/DBA 配置。
  2. `shared.audit_log` 初始普通表（未做月分区）；保留/归档任务未实现。
  3. 字典缓存未使用 Redis（确定性 revision/ETag + 304）；事件已发供外部缓存失效。
  4. 文件存储仅 `LocalStorageBackend`（`local://`），真实 S3/R2/MinIO、CDN、病毒扫描器未接；`shared.file.*` 事件已接入 Outbox。
  5. Relay 默认 publisher 为本地 no-op/`SHARED_EVENT_PUBLISH_URL` HTTP 适配，非真实 RabbitMQ；真实 broker 适配、DLQ 管理、并发 PG Relay 未做。
  6. 内部服务鉴权为开发环境 `X-Service-Name` + 可选共享 token（`SHARED_INTERNAL_TOKEN`），非 mTLS/签名。
  7. 下载授权按"域读权限 + 站点范围"粗粒度，未做域实体级授权回调；`is_shared=true` 文件仅 `platform:file`/`platform:admin` 可下载。
  8. 未改造商品域/其他业务域使用 shared Outbox/审计/编号/文件；旧别名保留一个版本周期后下线（后续任务）。
  9. 审计查询本身不写审计；Outbox 详情查询写审计；审计/Outbox/Inbox 保留清理任务未实现。
- 更新 `backend/README.md` 与 `backend/app/README.md`，列出新增目录、路由、环境变量、依赖命令、测试命令。
- 更新 `spec/domains/shared/README.md` 的开发步骤链接；必要时在 `data-model-design.md` / `api-design.md` 待确认项补充实施决策（如 audit 初始普通表、Redis 缓存延后、存储/Relay 适配器延后），避免文档与实现冲突。
- 更新根 `README.md` 的 `spec/domains/` 表格，加入 `shared/steps/` 行/说明（与仓库 README 逐文件说明约定一致）。

## 7. 验收标准

- `cd backend && uv run pytest -q` 全绿（记录具体通过数；商品域原测试 + 阶段 00–05 新增测试）；
- `cd backend && uv run python -m compileall -q app tests alembic` 通过；
- Alembic SQLite `upgrade head`（`0005_shared_event_contracts_seed`）/`downgrade base` 通过（`test_infra.py`）；
- `tests/test_shared_acceptance.py` 全部通过；
- 所有新建目录有 README；README/spec 索引/状态同步；已知限制已记录。

## 8. 风险与后续

| 风险 | 处置 |
|---|---|
| 旧/新路径复用同一路由函数，幂等命名空间按 path 区分 | 测试仅验证别名可用+Deprecation 头；如需共享幂等结果后续统一 operation 计算 |
| 兼容别名与未来平台域真实实现路径冲突 | 明确为过渡别名（`include_in_schema=False`）；平台域落地时移除本阶段别名并更新文档 |
| 验收测试依赖当前日期/seed 顺序 | 编号断言用格式/增量；字典 seed 断言用已知 seed 键；测试间 reset DB 保证独立 |
| 真实集成环境（PG/S3/RabbitMQ/Keycloak）无本地环境 | 阶段 05 明确限制并列为后续独立计划；不伪造通过结果 |
| 文档与实现偏差累积 | T5.5 集中同步 README/设计文档待确认项/steps 状态；不一致处记录为已知限制而非隐藏 |
