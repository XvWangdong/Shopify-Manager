# backend/app/events

Outbox 可靠事件分发模块：从 `outbox_events` 读取待发布事件，内部事件转交 Celery，外部事件通过 HTTP 投递或本地 no-op 处理，成功写 `published_at`。

## 文件

- `README.md`：本目录说明
- `__init__.py`：导出 `INTERNAL_EVENT_TYPES`、`dispatch_pending_events`、`publish_event`
- `outbox.py`：
  - `dispatch_pending_events(limit=100, *, session_factory=None, publisher=None, enqueue=None)`：读取待发布 Outbox 事件并分发，返回 `{"fetched", "published", "failed"}`
  - `publish_event(event)`：默认本地 no-op；配置 `OUTBOX_PUBLISH_URL` 时用 `httpx.post` 投递，超时 5 秒，仅 2xx 视为成功

## 配置

- `OUTBOX_PUBLISH_URL`：外部事件投递目标地址；不填则外部事件按本地 no-op 处理

## 分发规则

- 内部事件类型：`product.crawl.requested`、`product.media.requested`、`product.listing.publish_requested`，通过 `enqueue` 转给 Celery（默认调用 `app.workers.tasks.dispatch_internal_task`）
- 其他事件走 `publisher`（默认 `publish_event`）
- 单条事件分发异常只记录日志、计入 `failed`、不写 `published_at`，后续可重试
