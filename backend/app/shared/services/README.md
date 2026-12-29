# backend/app/shared/services

共享底座服务层（不承载业务状态，通过共享路由/共享库被各域调用）。

## 文件

- `README.md`：本目录说明
- `__init__.py`：包标识
- `audit.py`：操作审计写入/拒绝审计/查询与脱敏（`write_audit`、`write_denied_audit`、`list_audit_logs`、`sanitize_diff`、`audit_to_dict`）
- `idempotency.py`：写接口幂等记录（`request_fingerprint`、`idempotency_begin`、`idempotency_complete`、`idempotency_fail`）
- `codes.py`：编号定义/分段/并发分配（`resolve_scope_key`、`reserve_code`、`CodeResult`）
- `outbox.py`：Outbox 写入与序列化（`emit_event`、`outbox_to_dict`、`event_to_envelope`）
- `stores.py`（阶段 02）：站点服务与 bootstrap
- `dictionaries.py`（阶段 02）：字典服务与 ETag/revision
- `files.py`（阶段 03）：文件对象服务（上传/下载/关联/扫描）
- `contracts.py`（阶段 04）：事件契约与 payload 校验
- `inbox.py`（阶段 04）：消费幂等（`consume_once` 等）
- `retention.py`（能力补齐）：保留清理（`cleanup_retention`，清理过期 Outbox/Inbox/幂等记录与待上传/已删除文件对象，并写 `shared.retention.cleanup` 审计）
