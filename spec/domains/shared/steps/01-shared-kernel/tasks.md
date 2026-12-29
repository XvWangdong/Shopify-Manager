# 步骤 01 子任务：T1-SHARED-KERNEL

> 子计划：`./plan.md`；上级：`../README.md`；状态：`../status.md`
> 文件所有权：仅创建/修改本任务列出的共享内核文件与 `main.py` 路由挂载；不实现站点/字典/文件/事件契约/Relay/Inbox。

## 任务清单

- [ ] **T1.1 权限扩展与共享上下文/RLS 辅助**
  - 文件：`backend/app/config.py`（加 `shared_internal_token`）、`backend/app/auth.py`、`backend/app/shared/context.py`（新建）
  - 按 `plan.md` §4.1 实现 `apply_rls_context`、`actor_key`、`require_idempotency_key`、`require_shared_permission`、`ensure_shared_site_access`、`get_internal_service`、`service_actor`；`ALL_PERMISSIONS` 增加 `platform:admin`、`platform:file`、`platform:audit_read`；对 `write_denied_audit` 使用函数内延迟 import（避免与 T1.2 循环依赖，T1.2 完成后联调）。
  - 验证：导入成功；`admin` 默认含 `platform:admin`，viewer 不含；`apply_rls_context` 在 SQLite 为 no-op；`get_internal_service` 缺服务名 401（可在 T1.6 接口测试中验证）。

- [ ] **T1.2 审计服务**
  - 文件：`backend/app/shared/services/__init__.py`、`backend/app/shared/services/README.md`、`backend/app/shared/services/audit.py`
  - 按 `plan.md` §4.2 实现 `sanitize_diff`、`write_audit`、`write_denied_audit`、`list_audit_logs`、`audit_to_dict`；字段/时间/站点裁剪/默认 7 天/分页规则一致；`write_audit` 不 commit、`write_denied_audit` 独立 session commit 且异常不抛出。
  - 验证：手工/单测验证脱敏、写入、独立拒绝审计、查询过滤与站点越权 403。

- [ ] **T1.3 幂等服务**
  - 文件：`backend/app/shared/services/idempotency.py`
  - 按 `plan.md` §4.3 实现 `request_fingerprint`、`idempotency_begin`、`idempotency_complete`、`idempotency_fail`；含重放缓存 dict 形状 `{"response_status": int, "data": ...}`、hash 冲突 409 `IDEMPOTENCY_CONFLICT`、进行中 409 `SHARED_IDEMPOTENCY_IN_PROGRESS`、租约过期/失败可重试、ttl 计算；并发 IntegrityError 用 savepoint/重查兜底。
  - 验证：单测覆盖首次/重放/冲突/进行中/过期接管/失败重试。

- [ ] **T1.4 Outbox 写入原语**
  - 文件：`backend/app/shared/services/outbox.py`
  - 按 `plan.md` §4.5 实现 `emit_event` 与 `outbox_to_dict`；校验 event_type/producer/aggregate_id/payload 类型与 256KB 上限；默认幂等键 `<event_type>:<aggregate_id>:v<version>`；重复键返回已有行不新增；不 commit；不校验事件契约（阶段 04 接入）。
  - 验证：单测覆盖默认值、幂等、超限/非法类型错误、序列化含/不含 payload。

- [ ] **T1.5 编号序列服务**
  - 文件：`backend/app/shared/services/codes.py`
  - 按 `plan.md` §4.4 实现 `CodeResult`、`resolve_scope_key`、`reserve_code`；覆盖 `none/store/daily/monthly/yearly/custom`、站点时区（Store.timezone，回退 UTC）、step/count、模板占位符 `{prefix}/{scope_key}/{value}/{value:0Nd}`、未知/停用/非法 scope/count 错误、PG `with_for_update()` 行锁与计数器 unique 约束；不 commit。
  - 验证：单测覆盖 SPU 连续、CR 按日重置、store/custom 策略、count=2、错误码。

- [ ] **T1.6 编号/审计 API 与内部服务鉴权**
  - 文件：`backend/app/shared/schemas.py`（新建，`CodeReserveRequest`、`InternalAuditLogCreate`）、`backend/app/shared/api/README.md`、`__init__.py`、`backend/app/shared/api/codes.py`、`backend/app/shared/api/audit.py`、`backend/app/main.py`
  - 按 `plan.md` §4.4/§4.2 实现：
    - `codes.router`：`GET /codes/sequences`、`GET /codes/sequences/{id}/counters`（`platform:admin`，分页，计数器 404）；
    - `codes.internal_router`：`POST /internal/codes/reserve`（`Depends(get_internal_service)`，`CodeReserveRequest`，返回 items）；
    - `audit.router`：`GET /audit-logs`（`platform:audit_read`，query 参数、分页、audit_to_dict）；
    - `audit.internal_router`：`POST /internal/audit-logs`（`Depends(get_internal_service)`，`InternalAuditLogCreate`，写审计并 commit，201 返回 `id/created_at`，按 `plan.md` §4.2）；
    - 路由模块不带 `/api/v1/shared` 前缀；`main.py` 用 `prefix="/api/v1/shared"` 挂载四个 router；端点内 `apply_rls_context`（PG）和权限拒绝审计按 `plan.md`；保留现有路由/处理器。
  - 验证：用 TestClient 调接口：admin 正常；受限 `X-Permissions` 403；内部接口缺 `X-Service-Name` 401、带服务名成功（code reserve 与 audit append 均验证）。

- [ ] **T1.7 内核测试**
  - 文件：`backend/tests/test_shared_kernel.py`
  - 按 `plan.md` §5 编写 5 组测试（权限/上下文、审计含内部追加接口、幂等、编号、Outbox）及接口测试；使用现有 `conftest.py` 的 `client`/`reset_state`；避免依赖测试顺序。
  - 验证：`cd backend && uv run pytest -q tests/test_shared_kernel.py -q` 全绿；随后跑全量 `uv run pytest -q` 无回归。

- [ ] **T1.8 文档与编译验证**
  - 文件：`backend/app/shared/README.md`（补充 services/api 目录职责）、`backend/app/shared/services/README.md`、`backend/app/shared/api/README.md`、`backend/README.md`（补充 `SHARED_INTERNAL_TOKEN`、`SHARED_DB_SCHEMA` 环境变量说明；若阶段 00 未改则在本次补上）
  - 验证：`cd backend && uv run python -m compileall -q app tests alembic` 通过；`cd backend && uv run pytest -q` 全绿；README 目录/文件作用说明完整。

## 接口契约（阶段 02+ 依赖）

- `get_actor`/`ActorContext`（原有）；`apply_rls_context(db, actor, domain=None)`；`require_shared_permission(permission)`；`ensure_shared_site_access(actor, store_id, ...)`；`get_internal_service`；`service_actor(name)`；`require_idempotency_key`；`actor_key(actor)`。
- `write_audit` / `write_denied_audit` / `list_audit_logs` / `sanitize_diff` / `audit_to_dict`。
- `request_fingerprint` / `idempotency_begin` / `idempotency_complete` / `idempotency_fail`；缓存返回 `{"response_status", "data"}`。
- `reserve_code` / `resolve_scope_key` / `CodeResult`。
- `emit_event` / `outbox_to_dict`；`OutboxEvent` 默认幂等键 `<event_type>:<aggregate_id>:v<version>`。
- API 路径：`GET /api/v1/shared/codes/sequences`、`GET /api/v1/shared/codes/sequences/{id}/counters`、`POST /api/v1/shared/internal/codes/reserve`、`GET /api/v1/shared/audit-logs`、`POST /api/v1/shared/internal/audit-logs`。

## 完成定义

- 8 个任务全部勾选；
- `cd backend && uv run pytest -q` 全绿（含商品域原测试）、`compileall app tests alembic` 通过；
- `backend/app/shared/services/README.md`、`backend/app/shared/api/README.md` 已创建并说明文件；
- 更新 `../status.md`（T1.1–T1.8 状态、测试结果）。
