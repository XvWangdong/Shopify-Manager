# backend/app/shared/workers

共享底座后台 Worker：Outbox Relay。

## 文件

- `README.md`：本目录说明
- `__init__.py`：包标识
- `relay.py`：`publish_event_default(envelope)`（优先 `SHARED_EVENT_BROKER_URL` RabbitMQ/Kombu，其次 `SHARED_EVENT_PUBLISH_URL` HTTP，均未配置时本地 no-op）、`relay_pending_outbox(...)`（领取 pending/failed 或租约过期 publishing 事件，发布、指数退避、死信与审计；返回 `fetched/published/failed/dead` 计数）。

Celery 任务入口在 `backend/app/workers/tasks.py`：
- `shared.outbox.relay`（队列 `shared.events`，Beat 每 30 秒调度）
- `shared.retention.cleanup`（队列 `shared.maintenance`，Beat 每日 03:00 调度；调用 `app.shared.services.retention.cleanup_retention`）
