from __future__ import annotations

from typing import Any

from app.services import crawl as crawl_service
from app.services import listing as listing_service
from app.services import media as media_service
from app.workers.celery_app import celery_app


@celery_app.task(name="product.crawl.process", bind=True, max_retries=2)
def process_crawl_task(self, task_id: str) -> dict[str, Any]:
    try:
        crawl_service.process_task(task_id)
    except Exception as exc:  # noqa: BLE001
        raise self.retry(exc=exc, countdown=5)
    return {"task_id": task_id, "status": "processed"}


@celery_app.task(name="product.media.process")
def process_media_task(task_id: str) -> dict[str, Any]:
    media_service.process_task(task_id)
    return {"task_id": task_id, "status": "processed"}


@celery_app.task(name="product.listing.process")
def process_listing_record(record_id: str) -> dict[str, Any]:
    listing_service.process_record(record_id)
    return {"record_id": record_id, "status": "processed"}


@celery_app.task(name="product.outbox.dispatch")
def dispatch_outbox_task(limit: int = 100) -> dict[str, int]:
    from app.events.outbox import dispatch_pending_events

    result = dispatch_pending_events(limit=limit)
    return {"published": result.get("published", 0)}


@celery_app.task(name="shared.outbox.relay")
def relay_shared_outbox(limit: int = 100) -> dict[str, int]:
    from app.shared.workers.relay import relay_pending_outbox

    return relay_pending_outbox(limit=limit)


@celery_app.task(name="shared.retention.cleanup")
def cleanup_shared_retention() -> dict[str, int]:
    from app.database import SessionLocal
    from app.shared.services.retention import cleanup_retention

    db = SessionLocal()
    try:
        result = cleanup_retention(db)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def enqueue_process(kind: str, object_id: str, background_tasks: Any = None) -> dict[str, Any]:
    """Dispatch a long-running process either in-process (dev/tests) or to Celery.

    With INLINE_TASKS=true (default local dev/tests) behavior remains the same as
    before: schedule on FastAPI BackgroundTasks. With INLINE_TASKS=false, tasks
    are sent to Celery queues (product.crawl / product.media / product.listing).
    """
    from app.config import settings

    if settings.inline_tasks and background_tasks is not None:
        if kind == "crawl":
            background_tasks.add_task(crawl_service.process_task, object_id)
        elif kind == "media":
            background_tasks.add_task(media_service.process_task, object_id)
        elif kind == "listing":
            background_tasks.add_task(listing_service.process_record, object_id)
        else:
            raise ValueError(f"unknown process kind: {kind}")
        return {"mode": "background", "kind": kind, "id": object_id}

    if kind == "crawl":
        result = process_crawl_task.apply_async(
            args=[object_id], task_id=f"product.crawl:{object_id}", queue="product.crawl"
        )
    elif kind == "media":
        result = process_media_task.apply_async(
            args=[object_id], task_id=f"product.media:{object_id}", queue="product.media"
        )
    elif kind == "listing":
        result = process_listing_record.apply_async(
            args=[object_id], task_id=f"product.listing:{object_id}", queue="product.listing"
        )
    else:
        raise ValueError(f"unknown process kind: {kind}")
    return {"mode": "celery", "kind": kind, "id": object_id, "task_id": getattr(result, "id", None)}


def dispatch_internal_task(event: Any) -> Any:
    event_type = event.event_type
    payload = event.payload or {}

    if event_type == "product.crawl.requested":
        task_id = payload.get("task_id") or event.aggregate_id
        if not task_id:
            return False
        return process_crawl_task.apply_async(
            args=[task_id],
            task_id=f"product.crawl:{task_id}",
            queue="product.crawl",
        )

    if event_type == "product.media.requested":
        task_id = payload.get("task_id") or event.aggregate_id
        if not task_id:
            return False
        return process_media_task.apply_async(
            args=[task_id],
            task_id=f"product.media:{task_id}",
            queue="product.media",
        )

    if event_type == "product.listing.publish_requested":
        record_id = payload.get("record_id") or payload.get("listing_id") or event.aggregate_id
        if not record_id:
            return False
        return process_listing_record.apply_async(
            args=[record_id],
            task_id=f"product.listing:{record_id}",
            queue="product.listing",
        )

    return False
