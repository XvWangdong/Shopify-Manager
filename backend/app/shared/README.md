# backend/app/shared

全域共享底座后端模块（schema `shared`）：提供站点/字典/编号/文件对象/幂等/Outbox-Inbox/事件契约/操作审计等公共内核，不承载业务状态。

设计文档：`spec/domains/shared/`；分步计划与实现进度：`spec/domains/shared/steps/`。

## 文件

- `README.md`：本目录说明
- `__init__.py`：包标识
- `models.py`：`SharedBase` 与共享底座 12 张 ORM 表（store/dictionary_type/dictionary_item/code_sequence/code_sequence_counter/file_object/file_link/idempotency_record/event_contract/outbox_event/inbox_event/audit_log）
- `seed.py`：`seed_shared_defaults(conn)` 幂等写入系统字典、编号序列定义（含初始计数）与 5 条 `shared.*` 事件契约
- `context.py`：`apply_rls_context`、权限/站点校验、内部服务鉴权、`require_idempotency_key`、`actor_key`
- `schemas.py`：共享 API 请求 Pydantic 模型（编号/内部审计/站点/字典/文件/事件契约）
- `services/`：审计/幂等/编号/Outbox/Inbox/站点/字典/文件/契约/保留清理服务，详见 `services/README.md`
- `api/`：公共/内部路由与兼容别名，详见 `api/README.md`
- `adapters/`：对象存储（本地 + S3 兼容）与事件 broker 发布适配器，详见 `adapters/README.md`
- `workers/`：Outbox Relay，详见 `workers/README.md`

## 实现状态与已知限制

- 已按 `spec/domains/shared/steps/` 完成阶段 00–05（42 项任务；详细验证记录见 `steps/status.md`）。
- 能力补齐：保留清理服务与 Celery Beat 定时任务（Outbox/Inbox/幂等/文件对象）、S3/R2/MinIO 对象存储适配器、RabbitMQ/Kombu 事件发布适配器、PostgreSQL RLS/并发 Relay 可选集成测试。
- 仍待补齐：`shared.audit_log` PostgreSQL 月分区与归档任务；字典 Redis 缓存；内部服务 mTLS/服务签名；真实外部环境联调（PG/S3/RabbitMQ 需提供环境变量后运行集成测试）。
