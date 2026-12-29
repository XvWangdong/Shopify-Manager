# backend/app/workers

Celery 应用与异步任务入口：把产品域抓取、素材生成、Listing 处理、Outbox 分发注册为 Celery 任务。默认 `INLINE_TASKS=true` 或 `CELERY_TASK_ALWAYS_EAGER=true` 时为 eager 模式本地同步执行，不依赖外部 broker。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识 `workers` 为 Python 包
- `celery_app.py`：创建 `shopify_product` Celery 应用，读取 broker/backend、配置序列化/UTC/队列路由/eager 模式，并确保任务模块被导入注册
- `tasks.py`：任务定义：`process_crawl_task`、`process_media_task`、`process_listing_record`、`dispatch_outbox_task`、`relay_shared_outbox`（共享底座 Outbox Relay），以及把内部事件路由到对应任务的 `dispatch_internal_task`

## 任务与路由

| 任务名 | 队列 | 说明 |
|---|---|---|
| `product.crawl.process` | `product.crawl` | 调用 `app.services.crawl.process_task(task_id)` |
| `product.media.process` | `product.media` | 调用 `app.services.media.process_task(task_id)` |
| `product.listing.process` | `product.listing` | 调用 `app.services.listing.process_record(record_id)` |
| `product.outbox.dispatch` | `product.maintenance` | 调用 `app.events.outbox.dispatch_pending_events(limit)` |
| `shared.outbox.relay` | `shared.events` | 调用 `app.shared.workers.relay.relay_pending_outbox(limit)`（共享底座 Outbox Relay） |

## 环境变量

- `CELERY_BROKER_URL`：显式 broker 地址；未设置时用 `RABBITMQ_URL`，否则 `memory://`
- `CELERY_RESULT_BACKEND`：结果后端，默认 `cache+memory://`
- `CELERY_TASK_ALWAYS_EAGER` / `INLINE_TASKS`：任一为真时启用 `task_always_eager=True` 与 `task_eager_propagates=True`

## 启动示例

```powershell
cd backend
uv run celery -A app.workers.celery_app:celery_app worker -Q product.crawl,product.media,product.listing,product.maintenance,shared.events -l info
uv run celery -A app.workers.celery_app:celery_app beat -l info
```

## 当前接入方式

API 仍通过 FastAPI `BackgroundTasks` 调用服务函数；需要异步化时可将调用替换为 `process_crawl_task.apply_async(...)` 等 Celery 任务调用，并让 Outbox 内部事件经 `dispatch_pending_events()` 投递。
