# backend/app/shared/api

共享底座 FastAPI 路由层。各路由模块声明**相对路径**（如 `/codes/sequences`、`/audit-logs`、`/files/presign`），由 `app/main.py` 以 `prefix="/api/v1/shared"` 统一挂载；阶段 05 复用文件/审计路由做 `/api/v1/platform` 过渡别名。

## 文件

- `README.md`：本目录说明
- `__init__.py`：包标识
- `codes.py`：`router`（编号序列定义/计数查询，`platform:admin`）、`internal_router`（`POST /internal/codes/reserve`，服务认证）
- `audit.py`：`router`（`GET /audit-logs`，`platform:audit_read`）、`internal_router`（`POST /internal/audit-logs`，服务认证）
- `common.py`（阶段 02）：`start_idempotency`/`complete_idempotency` 公共幂等辅助
- `stores.py`（阶段 02）：`/bootstrap`、`/stores*`
- `dictionaries.py`（阶段 02）：`/dictionaries*`、ETag/304
- `files.py`（阶段 03）：`/files*` 与 `internal_router`（link/unlink/scan-result）
- `events.py`（阶段 04）：`/events/contracts*`、`/events/outbox*`、`/events/inbox*`
- `compat.py`（阶段 05）：旧 `GET /api/v1/platform/stores` 别名与 `DeprecationMiddleware`
