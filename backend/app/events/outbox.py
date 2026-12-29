from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any

import httpx

from app.database import SessionLocal, utcnow
from app.models import OutboxEvent

logger = logging.getLogger(__name__)

INTERNAL_EVENT_TYPES = frozenset(
    {
        "product.crawl.requested",
        "product.media.requested",
        "product.listing.publish_requested",
    }
)


def _event_payload(event: OutboxEvent) -> dict[str, Any]:
    occurred_at = event.occurred_at
    if hasattr(occurred_at, "isoformat"):
        occurred_at = occurred_at.isoformat()
    return {
        "event_id": event.event_id,
        "event_type": event.event_type,
        "occurred_at": occurred_at,
        "producer": event.producer,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "store_id": event.store_id,
        "version": event.version,
        "idempotency_key": event.idempotency_key,
        "trace_id": event.trace_id,
        "payload": event.payload or {},
    }


def publish_event(event: OutboxEvent) -> dict[str, Any]:
    url = os.getenv("OUTBOX_PUBLISH_URL")
    if not url:
        return {"published": True, "mode": "local"}
    response = httpx.post(url, json=_event_payload(event), timeout=5.0)
    response.raise_for_status()
    return {"published": True, "mode": "http", "status_code": response.status_code}


def _default_enqueue(event: OutboxEvent) -> Any:
    from app.workers.tasks import dispatch_internal_task

    return dispatch_internal_task(event)


def dispatch_pending_events(
    limit: int = 100,
    *,
    session_factory: Callable[[], Any] | None = None,
    publisher: Callable[[OutboxEvent], Any] | None = None,
    enqueue: Callable[[OutboxEvent], Any] | None = None,
) -> dict[str, int]:
    factory = session_factory or SessionLocal
    enqueue_handler = enqueue or _default_enqueue
    publisher_handler = publisher or publish_event

    db = factory()
    try:
        events = (
            db.query(OutboxEvent)
            .filter(OutboxEvent.published_at.is_(None))
            .order_by(OutboxEvent.occurred_at.asc())
            .limit(limit)
            .all()
        )
        fetched = len(events)
        published = 0
        failed = 0

        for event in events:
            try:
                if event.event_type in INTERNAL_EVENT_TYPES:
                    enqueue_handler(event)
                else:
                    publisher_handler(event)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "outbox event dispatch failed: event_id=%s event_type=%s",
                    event.event_id,
                    event.event_type,
                )
                failed += 1
                continue
            event.published_at = utcnow()
            published += 1

        db.commit()
        return {"fetched": fetched, "published": published, "failed": failed}
    finally:
        db.close()
