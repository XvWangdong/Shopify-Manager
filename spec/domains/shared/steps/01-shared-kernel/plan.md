# 步骤 01 子计划：共享内核（上下文/审计/幂等/编号/Outbox 写入）

## 1. 目标

实现共享底座所有业务 API 都会依赖的内核服务与最小 API：
1) 共享权限/内部服务鉴权与 RLS 事务上下文；2) 审计写入与查询；3) `Idempotency-Key` 幂等记录；4) 业务编号分配（定义 + 分段计数）；5) 只写 Outbox 的 `emit_event` 原语；6) 编号/审计的公共 API 与编号内部接口。本阶段不实现站点/字典/文件/事件契约/Relay/Inbox。

## 2. 依据

- 数据模型：`../../data-model-design.md` §3.3（`code_sequence`/`code_sequence_counter`）、§3.5（`idempotency_record`）、§3.6（`outbox_event` 写入）、§3.7（`audit_log`）、§6（角色/RLS 上下文）
- API 设计：`../../api-design.md` §2（权限点/通用约定）、§4.4（`GET /audit-logs`）、§4.5（`/codes/sequences*`）、§5（幂等/并发状态）、§6（信封，暂不实现 Relay）、§8（SDK 函数与内部接口，含 `POST /internal/audit-logs`）、§9（错误码）
- 全局约定：`../../../../api-conventions.md` §2.1/2.2/2.4/2.5/2.7/2.8
- 现有实现：`backend/app/auth.py`、`app/envelope.py`、`app/errors.py`、`app/database.py`、`app/main.py`、`app/api/*`（风格参考）

## 3. 交付物与文件

| 文件 | 责任 |
|---|---|
| `backend/app/config.py` | 增加 `shared_internal_token: str = os.getenv("SHARED_INTERNAL_TOKEN", "")` |
| `backend/app/auth.py` | `ALL_PERMISSIONS` 增加 `platform:admin`、`platform:file`、`platform:audit_read`（admin/platform_admin/operator 自动拥有；viewer/product_dev 不默认拥有；不改现有角色行为逻辑） |
| `backend/app/shared/context.py` | `apply_rls_context`、`service_actor`、`get_internal_service`、`require_shared_permission`、`ensure_shared_site_access`、`require_idempotency_key`、`actor_key` |
| `backend/app/shared/schemas.py` | 本阶段请求/响应 Pydantic 模型：`CodeReserveRequest`、`InternalAuditLogCreate`（后续阶段追加） |
| `backend/app/shared/services/README.md`、`__init__.py` | 服务层说明/包 |
| `backend/app/shared/services/audit.py` | `sanitize_diff`、`write_audit`、`write_denied_audit`、`list_audit_logs` |
| `backend/app/shared/services/idempotency.py` | `request_fingerprint`、`idempotency_begin`、`idempotency_complete`、`idempotency_fail` |
| `backend/app/shared/services/codes.py` | `CodeResult`、`resolve_scope_key`、`reserve_code` |
| `backend/app/shared/services/outbox.py` | `emit_event`（及 `outbox_to_dict` 最小序列化，阶段 04 扩展） |
| `backend/app/shared/api/README.md`、`__init__.py` | 路由层说明/包 |
| `backend/app/shared/api/codes.py` | `router`：`GET /codes/sequences`、`GET /codes/sequences/{id}/counters`；`internal_router`：`POST /internal/codes/reserve` |
| `backend/app/shared/api/audit.py` | `router`：`GET /audit-logs`；`internal_router`：`POST /internal/audit-logs` |
| `backend/app/main.py` | 引入并挂载 shared routers（prefix `/api/v1/shared`；本阶段挂 `codes.router`、`codes.internal_router`、`audit.router`、`audit.internal_router`） |
| `backend/tests/test_shared_kernel.py` | 本阶段全部单测/接口测试 |

## 4. 关键接口与行为（跨阶段契约）

### 4.1 上下文/权限（`app/shared/context.py`）

- `apply_rls_context(db: Session, actor: ActorContext, *, domain: str | None = None) -> None`
  - 仅 `db.get_bind().dialect.name == "postgresql"` 时执行；SQLite 等直接返回（no-op）。
  - 使用 `SELECT set_config('app.user_id', :v, true)`、`app.role`（角色逗号分隔）、`app.site_scope`（`actor.site_ids is None` → `"*"`，否则逗号分隔）、`app.domain`（`domain or ""`）；每个请求事务调用一次。
  - SQLite 无操作，便于现有测试；PG 下 RLS 依赖此上下文。
- `actor_key(actor: ActorContext) -> str`：`user:<user_id>`（source=user）；`agent:<agent_run_id or user_id>`（source=agent）；`service:<user_id or 'system'>`（source=system）。
- `require_idempotency_key(idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")) -> str`：空/超过 128 字符 → `DomainError("VALIDATION_ERROR", "Idempotency-Key 必填", 400, [{field:"Idempotency-Key", reason:"required"|"too_long", message:...}])`；否则返回值。
- `require_shared_permission(permission: str)`：返回 FastAPI dependency，取 `get_actor`；缺权限时通过 `write_denied_audit` 写拒绝审计（`actor`, `action="shared.access.denied"`, `resource_type="shared_endpoint"`, `resource_id=f"{method} {path}"`, `reason_code="FORBIDDEN"`, `store_id=None`，使用独立 DB session，审计失败仅记录日志不掩盖 403），然后抛 `DomainError("FORBIDDEN", f"缺少权限 {permission}", 403)`；有权限返回 actor。
- `ensure_shared_site_access(actor: ActorContext, store_id: str | None, *, action: str = "shared.access.denied", resource_type: str = "shared_endpoint", resource_id: str = "", request=None) -> None`：当 `store_id` 非空且 `actor.site_ids is not None` 且 `store_id not in actor.site_ids` 时，写 `write_denied_audit`（`reason_code="SITE_SCOPE_DENIED"`）并抛 `DomainError("SITE_SCOPE_DENIED", "无权访问目标站点", 403)`；否则返回。
- 内部服务鉴权：
  - `get_internal_service(x_service_name: str | None = Header(default=None, alias="X-Service-Name"), x_service_token: str | None = Header(default=None, alias="X-Service-Token")) -> str`：`X-Service-Name` 缺失/空/长度>64 → `401 UNAUTHENTICATED`；若 `settings.shared_internal_token` 非空，要求 `X-Service-Token` 完全相等，否则 `403 FORBIDDEN`；若 `settings.shared_internal_token` 为空且 `settings.dev_auth=true`（默认开发/测试）允许仅凭服务名；若 token 空且 `dev_auth=false` → `503 DEPENDENCY_UNAVAILABLE` 或 `401`（实现统一为 `401 UNAUTHENTICATED`，message "内部服务令牌未配置"）；返回 `x_service_name`。
  - `service_actor(service_name: str) -> ActorContext`：`ActorContext(user_id=service_name, roles=frozenset({"service"}), permissions=frozenset(), source="system")`（审计写 `actor_type="system"`, `actor_id=None`, `actor_name=service_name`）。
- 路由层约定：共享路由模块不写 `/api/v1/shared` 前缀，`main.py` 统一 `include_router(..., prefix="/api/v1/shared")`；内部路由使用相对路径 `/internal/...`，同样挂在 `/api/v1/shared` 前缀下（最终 `/api/v1/shared/internal/...`）。

### 4.2 审计（`app/shared/services/audit.py`）

- `sanitize_diff(diff: dict | None) -> dict | None`：递归复制 dict/list；对键名小写包含 `password`、`token`、`secret`、`authorization`、`api_key`、`access_key`、`private_key` 的值替换为 `"[REDACTED]"`；保持其余字段不变；`None` 返回 `None`。
- `write_audit(db, *, actor, action, resource_type, resource_id, store_id=None, result="success", reason_code=None, diff=None, actor_name=None, request_id=None, trace_id=None, ip=None, user_agent=None, agent_run_id=None) -> AuditLog`：
  - 映射：`actor_type`: user/agent/system（取 `actor.source`，未知按 user）；`actor_id`: user/agent 为 `actor.user_id`，system 为 `None`；`actor_name` 优先入参，否则 system 用 `actor.user_id`；`agent_run_id` 入参或 `actor.agent_run_id`；`diff = sanitize_diff(diff)`；`created_at=utcnow()`；`db.add(row); db.flush(); return row`（不 commit，随调用方事务提交）。
  - 约束：不接收/不存储密码、token、密钥明文；调用方传原始 diff 也由 `sanitize_diff` 兜底。
- `write_denied_audit(*, actor, action, resource_type, resource_id, store_id=None, reason_code=None, diff=None, request_id=None, trace_id=None, ip=None, user_agent=None) -> AuditLog | None`：内部使用 `SessionLocal()` 新会话写入并 `commit()`；异常捕获 `logger.exception` 后返回 `None`（不抛出，避免审计失败改变拒绝响应）；关闭会话。
- `list_audit_logs(db, actor, *, actor_id=None, actor_type=None, action=None, resource_type=None, resource_id=None, store_id=None, result=None, date_from=None, date_to=None, page=1, page_size=20) -> tuple[list[AuditLog], int]`：
  - 权限由路由层保证 `platform:audit_read`；服务层站点裁剪：若 `actor.site_ids is not None`：`store_id` 指定且不在范围 → 抛 `DomainError("SITE_SCOPE_DENIED", ..., 403)`；查询强制 `AuditLog.store_id.in_(sorted(actor.site_ids))`（不含 `store_id IS NULL` 公司级日志；`site_ids is None` 即全部时不过滤）。若 `site_ids` 为空集合，返回空结果。
  - 默认时间范围：`date_from`/`date_to` 均未传时 `created_at >= now - 7 days` 且 `<= now`；`date_to` 为日期（`YYYY-MM-DD`）时按当日 23:59:59 UTC 包含（或次日 00:00 exclusive 实现）；非法日期 → `400 VALIDATION_ERROR`；支持 ISO datetime（带 `Z`）。
  - 过滤字段精确匹配；`page` 最小 1；`page_size` 1–100（默认 20）；排序 `created_at desc, id desc`；返回 `(rows, total)`。
- 路由 `GET /api/v1/shared/audit-logs`：permission `platform:audit_read`，query 参数与上对应，`data=page_result([audit_to_dict(row) for row in rows], page, page_size, total)`；响应字段按 `../../api-design.md` §3.4/§4.4（包含 `id, actor_type, actor_id, actor_name, agent_run_id, action, resource_type, resource_id, store_id, result, reason_code, diff, ip, user_agent, request_id, trace_id, created_at`；`created_at` 用 `dt_str`）。`audit_to_dict` 可放 `audit.py`。
- 内部审计路由 `POST /api/v1/shared/internal/audit-logs`（API 设计 §8.2）：`service_name = Depends(get_internal_service)`；body `InternalAuditLogCreate{actor_type?="system", actor_id?, actor_name?, action, resource_type, resource_id, store_id?, result="success", reason_code?, diff?, request_id?, trace_id?, ip?, user_agent?}`；校验 `actor_type ∈ user/agent/system`、`result ∈ success/denied/failed`、`action/resource_type/resource_id` 非空；构造审计 actor：`ActorContext(user_id=(actor_id or service_name), roles=frozenset({"service"}), permissions=frozenset(), source=actor_type)`（system 时 `user_id` 可为 service_name），调用 `write_audit(..., actor_name=传入 actor_name 或 service_name)`，`db.commit()`，返回 201 `{"id": row.id, "created_at": dt_str(row.created_at)}`；不提供查询/修改/删除给服务账号（查询仍走用户权限接口）；`diff` 仍经 `sanitize_diff`。不要求幂等键。
- 说明：路由本身调用 `apply_rls_context`（PG）；查询审计不写审计（按 API §4.4 说明默认不写，敏感导出/下载写）。

### 4.3 幂等（`app/shared/services/idempotency.py`）

- `request_fingerprint(method: str, path: str, body: object, store_id: str | None = None) -> str`：`hashlib.sha256` over canonical JSON `{"method": method.upper(), "path": path, "store_id": store_id, "body": body}`（`json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)`）。
- `idempotency_begin(db, *, operation: str, actor_key: str, key: str, request_hash: str, ttl_hours: int = 24, now: datetime | None = None) -> tuple[IdempotencyRecord, dict | None]`：
  - `now = now or utcnow()`；租约 `LOCK_SECONDS = 300`；查 `(operation, actor_key, key)`：
    - 不存在：创建 `IdempotencyRecord(status="in_progress", request_hash=..., locked_until=now+300s, expires_at=now+ttl_hours)`，`flush()`，返回 `(record, None)`。
    - 已存在且 `request_hash` 不同 → `DomainError("IDEMPOTENCY_CONFLICT", "同一 Idempotency-Key 的请求内容不一致", 409)`。
    - 已存在且 `status == "completed"` → 返回 `(record, {"response_status": record.response_status, "data": record.response_body})`；若 `record.response_ref` 非空且 `response_body` 为空，按 `SHARED_IDEMPOTENCY_IN_PROGRESS`? 本实现大响应不使用 `response_ref`；直接返回 data（可为 None）。
    - 已存在且 `status == "in_progress"` 且 `locked_until or now` > `now` → `DomainError("SHARED_IDEMPOTENCY_IN_PROGRESS", "相同幂等键请求正在处理中", 409)`。
    - 已存在且（`status == "failed"` 或 `in_progress` 租约已过期）→ 重置 `status="in_progress"`、`locked_until=now+300s`、`completed_at=None`、`expires_at=now+ttl_hours`、`response_status=None`、`response_body=None`、`response_ref=None`，`flush()`，返回 `(record, None)`。
  - 注：并发唯一约束冲突（PG 并发插入）由实现用 savepoint/捕获 `IntegrityError` 后重查处理，返回与上一致的结果；SQLite 单测不并发；实现需保证不会因重复键抛出未处理异常。
- 时间比较注意：SQLite 读取 `DateTime(timezone=True)` 可能返回 naive datetime，`locked_until`/`expires_at`/`next_attempt_at` 与 `now` 比较前需统一 `replace(tzinfo=timezone.utc)`（若无 tzinfo）以避免 `TypeError: can't compare offset-naive and offset-aware datetimes`；建议提供 `ensure_utc(dt)` 辅助（各服务通用）。
- `idempotency_complete(db, record: IdempotencyRecord, *, response_status: int, data: object, resource_type: str | None = None, resource_id: str | None = None) -> None`：`status="completed"`、`response_status=response_status`、`response_body=data`、`resource_type`/`resource_id`、`completed_at=utcnow()`、`locked_until=None`、`flush()`。
- `idempotency_fail(db, record: IdempotencyRecord) -> None`：`status="failed"`、`completed_at=utcnow()`、`locked_until=None`、`flush()`。
- 路由使用模式（阶段 02/03/04 按此复用）：
  1. 生成 `operation = f"{domain}:{request.method.upper()}:{request.url.path}"`（内部路径用实际 path；测试不依赖具体字符串，只要求同一路由稳定）；`fingerprint = request_fingerprint(method, path, body_dict, store_id)`；`record, cached = idempotency_begin(...)`；若 `cached`：返回 `JSONResponse(status_code=cached["response_status"], content=ok(request, cached["data"]), headers={"Idempotent-Replayed": "true"})`（需保留 request_id/trace_id 为当前请求；实现可按中间件生成）。
  2. 执行服务；成功 `idempotency_complete(db, record, response_status=201/200, data=...)` 并与业务同事务提交；返回正常 `201/200`。
  3. 失败：如事务仍可回滚，先 `idempotency_fail`（独立提交或按实现）再返回错误；确保 5xx 失败允许同键重试。请求错误（422/409 业务冲突）可按幂等记录保留 `failed` 或删除；至少满足「同键同请求重试在 5xx 后可重新执行」。
- 辅助：`replay_response(record)` 可选，不需要单独实现。

### 4.4 编号（`app/shared/services/codes.py`）

- `@dataclass(frozen=True) class CodeResult: domain: str; code_type: str; scope_key: str; value: int; formatted: str`
- `resolve_scope_key(definition: CodeSequence, *, store_id: str | None = None, scope_key: str | None = None, now: datetime | None = None, timezone: str = "UTC") -> str`：
  - `now = now or utcnow()`；`policy = definition.scope_policy`；
  - `none`：返回 `""`；若传入非空 `scope_key` 抛 `SHARED_CODE_SCOPE_INVALID`(400)；
  - `store`：返回 `store_id`（必须非空；否则 `SHARED_CODE_SCOPE_INVALID` 400）；
  - `daily`/`monthly`/`yearly`：`now` 转到 `timezone`（`zoneinfo.ZoneInfo`，非法时区回退 UTC），格式分别 `%Y%m%d`/`%Y%m`/`%Y`；
  - `custom`：要求 `scope_key` 非空、长度≤64；否则 `SHARED_CODE_SCOPE_INVALID` 400；返回 `scope_key`。
- `reserve_code(db, domain: str, code_type: str, *, store_id: str | None = None, scope_key: str | None = None, count: int = 1, now: datetime | None = None) -> list[CodeResult]`：
  - `count` 非 int/`<1`/`>100` → `400 VALIDATION_ERROR`；查 `CodeSequence` by `(domain, code_type)`：不存在 → `422 SHARED_CODE_TYPE_UNKNOWN`；`status != 'active'` → `422 SHARED_CODE_SEQUENCE_DISABLED`。
  - 若 `store_id` 提供，查询 `Store` 取 `timezone`（找不到不阻断：按 UTC；越权由路由/调用方前置校验）。
  - 解析 `scope = resolve_scope_key(...)`；查计数行 `(sequence_id, scope_key)`：不存在则创建 `next_value = 1 + count * step`，本次起始值 `start = 1`；存在则（PG 用 `with_for_update()` 行锁；SQLite 普通查询）`start = counter.next_value`，`counter.next_value = start + count * step`，`counter.version += 1`；`flush()`。
  - 值序列：`[start + i * definition.step for i in range(count)]`；模板格式化：替换 `{prefix}`、`{scope_key}`、`{value}`/`{value:0Nd}`（N 取组，未指定 N 用 `definition.width`；超过宽度不截断，零填充 `str(v).zfill(width)`）；可实现 `re.sub(r"\{value(?::0?(\d+)d)?\}", ...)` 后再替换 `{prefix}`/`{scope_key}`；返回 `CodeResult` 列表。
  - 事务：不自行 commit；唯一约束 `(sequence_id, scope_key)` 防止重复行；顺序空洞允许。
- API：
  - `GET /api/v1/shared/codes/sequences`（permission `platform:admin`）：query `domain?`, `code_type?`, `status?`, `page`, `page_size`；返回分页定义（字段：`id, domain, code_type, prefix, code_template, width, step, scope_policy, status, description, version, created_at, updated_at, counter_count`；`counter_count` 用 count 查询；`created_at/updated_at` 用 `dt_str`）；helper `_sequence_to_dict` 放 api 或服务层均可（由实现固定在 `api/codes.py` 中，后续无人复用）。
  - `GET /api/v1/shared/codes/sequences/{id}/counters`（permission `platform:admin`）：query `scope_key?`, `page`, `page_size`；不存在序列 → `404 SHARED_CODE_SEQUENCE_NOT_FOUND`；返回分页计数（`id, sequence_id, scope_key, next_value, version, created_at, updated_at`）。
  - `POST /api/v1/shared/internal/codes/reserve`（`Depends(get_internal_service)`）：body `CodeReserveRequest{domain, code_type, scope_key?, store_id?, count=1}`；调用 `reserve_code`；返回 `{"items":[{"domain","code_type","scope_key","value","formatted"}]}`；未带服务名按依赖错误；写操作不要求用户权限；不写业务审计（避免高频刷审计）；不要求幂等键。

### 4.5 Outbox 写入原语（`app/shared/services/outbox.py`）

- `emit_event(db, *, event_type: str, producer: str, aggregate_type: str, aggregate_id: str, payload: dict | None = None, store_id: str | None = None, version: int = 1, schema_version: int = 1, idempotency_key: str | None = None, trace_id: str | None = None) -> OutboxEvent`：
  - 校验：`event_type` 匹配 `^[a-z_]+(\.[a-z_]+){2,}$` 且长度≤96，否则 `400 VALIDATION_ERROR`；`producer` 属于允许集合 `{"product","marketing","trade","service","finance","intelligence","platform","shared","agent"}` 或非空≤32（实现校验允许集合外的非空值也可，但≥1 且≤32；为安全用允许集合，未知 → `400 VALIDATION_ERROR`）；`aggregate_id` 非空≤64；`payload = payload or {}` 必须是 dict；JSON 序列化后 UTF-8 字节数 > 262144 → `DomainError("SHARED_EVENT_PAYLOAD_TOO_LARGE", ..., 422)`。
  - `idempotency_key = idempotency_key or f"{event_type}:{aggregate_id}:v{version}"`；若已有同 `idempotency_key` 行 → 直接返回已存在行（幂等，不新增）；否则构造 `OutboxEvent(event_id="evt_"+uuid4().hex, event_type, schema_version, occurred_at=now, producer, aggregate_type, aggregate_id, store_id, version, idempotency_key, trace_id, payload, status="pending", attempts=0, next_attempt_at=now, created_at=now)`；`db.add; db.flush(); return`（不 commit）。
  - 本阶段不校验事件契约（阶段 04 在 `emit_event` 中接入 `validate_event_payload`）。
- `outbox_to_dict(event: OutboxEvent, *, include_payload: bool = False) -> dict`：最小序列化（字段按 `../../api-design.md` §4.6 示例，含 `id, event_id, event_type, schema_version, occurred_at, producer, aggregate_type, aggregate_id, store_id, version, idempotency_key, status, attempts, next_attempt_at, last_error, published_at, created_at`；`include_payload` 时加 `payload`；日期用 `dt_str`）；阶段 04 可扩展但字段名不变。

### 4.6 路由挂载（`app/main.py`）

- 新增 import `from app.shared.api import audit as shared_audit, codes as shared_codes`；`app.include_router(shared_codes.router, prefix="/api/v1/shared")`、`app.include_router(shared_codes.internal_router, prefix="/api/v1/shared")`、`app.include_router(shared_audit.router, prefix="/api/v1/shared")`、`app.include_router(shared_audit.internal_router, prefix="/api/v1/shared")`；保留所有现有路由与异常处理器；`init_db()` 调用不变（步骤 00 已含 shared）。
- 共享路由每个端点使用 `db: Session = Depends(get_db)`，在需要 RLS 的端点开头调用 `apply_rls_context(db, actor)`（PG 才生效）；`get_actor` 来源仍为 `app.auth.get_actor`。
- 审计写入/拒绝审计在失败路径按 §4.1/§4.2 处理；`write_denied_audit` 使用独立 session 避免被回滚。

## 5. 测试要求（`backend/tests/test_shared_kernel.py`）

1. **权限/上下文**：admin 的 permissions 包含新增 3 个 `platform:*`；受限头 `X-Permissions: product:read` 调 `GET /api/v1/shared/codes/sequences` 返回 `403 FORBIDDEN` 且在 `audit_log` 写入 `shared.access.denied`（若实现依赖 session 写入与请求事务独立可查）；`get_internal_service` 无服务名 401；token 配置为空且 dev_auth 时带 `X-Service-Name` 可通过；不模拟 PG 时 `apply_rls_context` no-op。
2. **审计**：`write_audit` 写入字段/脱敏（`{"password":"secret","token":"t","ok":1}` → 敏感值 `[REDACTED]`）；`write_denied_audit` 独立提交；`GET /api/v1/shared/audit-logs` 需要 `platform:audit_read`；过滤 action/resource/result/store；站点受限 actor 只看到自己站点日志、指定越权 store_id 返回 403；默认最近 7 天；分页字段正确；返回时间 UTC 字符串；内部接口 `POST /api/v1/shared/internal/audit-logs` 缺服务名 401、带 `X-Service-Name` 成功写入（`actor_type`/`actor_name`/`result` 正确，脱敏生效），201 返回 `id/created_at`。
3. **幂等**：`request_fingerprint` 稳定/不同 body 不同；`idempotency_begin` 首次返回 `(rec, None)`，完成后同键同 hash 返回缓存 `{response_status, data}`；同键不同 hash → 409 `IDEMPOTENCY_CONFLICT`；并发进行中（第二次 begin 租约未过期）→ 409 `SHARED_IDEMPOTENCY_IN_PROGRESS`；用 `now` 推进超过 `locked_until` 后可重新获取；`idempotency_fail` 后同键可重试；`expires_at` 按 ttl 计算。
4. **编号**：`reserve_code(db, "product", "spu")` 连续两次 → `SPU-1001`、`SPU-1002`（seed 初始 next=1）；`count=2` 返回连续值并推进；`product/crawl_task` daily 用 `now=2026-11-18` → `CR-20261118-001`，同一天第二次 `-002`，下一天 `CR-20261119-001`；`scope_policy=store` 用 store_id 分段；未知 domain/code_type → 422 `SHARED_CODE_TYPE_UNKNOWN`；把定义 `status` 改 disabled → 422 `SHARED_CODE_SEQUENCE_DISABLED`；`custom` 缺 scope_key → 400 `SHARED_CODE_SCOPE_INVALID`；`count=0` → 400；内部接口带服务名可调用并返回 `items`；两个管理员只读接口（列表/计算数）带分页/权限；不存在序列计数 404。
5. **Outbox**：`emit_event` 插入 pending，字段/默认值正确；同 `idempotency_key` 第二次返回同一行不新增；默认 key=`<event_type>:<aggregate_id>:v<version>`；payload 非 dict/过大（>256KB）→ 错误码；事件类型格式非法 → 400；`outbox_to_dict` 默认无 payload，`include_payload=True` 有 payload；不触发 Relay（仍 pending）。**测试使用未被 seed 注册的事件类型（如 `shared.test.kernel_event`）与任意小 payload**，以免阶段 04 启用 active 契约校验后该测试被误拒；阶段 04 另有合法 payload 兼容性测试。

## 6. 验收标准

- `cd backend && uv run python -m compileall -q app tests alembic` 通过；
- `cd backend && uv run pytest -q` 全绿（新增 `test_shared_kernel.py` + 现有测试 + 阶段 00 测试）；
- 新增目录 `backend/app/shared/services/`、`backend/app/shared/api/` 有 README；`backend/app/shared/README.md` 更新文件/子目录说明；
- 接口路径、错误码、字段名与 `../../api-design.md` 一致；未实现部分（事件契约/Relay/Inbox/文件/站点/字典）不伪造接口。

## 7. 风险与后续

- 内部服务鉴权在开发态允许空 token（`DEV_AUTH=true`）；生产必须配置 `SHARED_INTERNAL_TOKEN`（阶段 05 README/风险注明）。真实 mTLS/服务签名后续另立。
- `write_denied_audit` 独立 session 在 SQLite 测试并发下可能锁库；测试避免并发写；生产 PG 无此问题。
- 幂等 `in_progress` 租约过期接管可能让原请求稍后完成并覆盖响应；由业务自然键/唯一约束兜底，后续可按需加 fencing token（记录在 `../../api-design.md` 待确认项）。
- 编号并发在 PG 用 `FOR UPDATE` 行锁；SQLite 单线程测试足够；上线前 PG 并发测试。
- 审计 `actor_name`/`created_by` 等展示字段由调用方提供快照，不联表用户表（平台 IAM 尚未实现）。
- 本阶段不写共享事件契约，`emit_event` 不校验 schema；阶段 04 接入后需确保阶段 02/03 事件 payload 与契约一致。
