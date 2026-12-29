from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.database import SessionLocal
from app.events.outbox import dispatch_pending_events, publish_event
from app.models import OutboxEvent
from app.services import crawl as crawl_service
from app.services import listing as listing_service
from app.services import media as media_service
from app.workers import tasks as worker_tasks
from app.workers.celery_app import celery_app


def _add_event(
    *,
    event_id: str,
    event_type: str,
    aggregate_type: str = "crawl_task",
    aggregate_id: str = "task-1",
    payload: dict | None = None,
    idempotency_key: str | None = None,
) -> None:
    with SessionLocal() as db:
        db.add(
            OutboxEvent(
                event_id=event_id,
                event_type=event_type,
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
                idempotency_key=idempotency_key or f"key:{event_id}",
                payload=payload or {},
            )
        )
        db.commit()


def _route_queue(route) -> str:
    if isinstance(route, dict):
        return route.get("queue")
    return route


def test_celery_app_registers_tasks_routes_and_eager_mode():
    for name in (
        "product.crawl.process",
        "product.media.process",
        "product.listing.process",
        "product.outbox.dispatch",
    ):
        assert name in celery_app.tasks

    routes = celery_app.conf.task_routes
    assert _route_queue(routes["product.crawl.process"]) == "product.crawl"
    assert _route_queue(routes["product.media.process"]) == "product.media"
    assert _route_queue(routes["product.listing.process"]) == "product.listing"
    assert _route_queue(routes["product.outbox.dispatch"]) == "product.maintenance"

    assert celery_app.conf.task_default_queue == "agent.default"
    assert celery_app.conf.task_serializer == "json"
    assert list(celery_app.conf.accept_content) == ["json"]
    assert celery_app.conf.timezone == "UTC"
    assert celery_app.conf.enable_utc is True
    assert celery_app.conf.task_always_eager is True
    assert celery_app.conf.task_eager_propagates is True


def test_outbox_dispatches_internal_event_via_enqueue_and_marks_published():
    _add_event(
        event_id="evt_internal_1",
        event_type="product.crawl.requested",
        payload={"task_id": "task-1"},
    )
    enqueued: list[OutboxEvent] = []
    published: list[OutboxEvent] = []

    result = dispatch_pending_events(
        enqueue=enqueued.append,
        publisher=published.append,
    )

    assert result == {"fetched": 1, "published": 1, "failed": 0}
    assert [event.event_id for event in enqueued] == ["evt_internal_1"]
    assert published == []

    with SessionLocal() as db:
        row = db.query(OutboxEvent).filter_by(event_id="evt_internal_1").one()
        assert row.published_at is not None

    again = dispatch_pending_events(
        enqueue=enqueued.append,
        publisher=published.append,
    )
    assert again == {"fetched": 0, "published": 0, "failed": 0}


def test_outbox_dispatches_external_event_via_publisher():
    _add_event(
        event_id="evt_external_1",
        event_type="product.listing.published",
        aggregate_type="listing",
        aggregate_id="listing-1",
    )
    enqueued: list[OutboxEvent] = []
    published: list[OutboxEvent] = []

    result = dispatch_pending_events(
        enqueue=enqueued.append,
        publisher=published.append,
    )

    assert result == {"fetched": 1, "published": 1, "failed": 0}
    assert [event.event_id for event in published] == ["evt_external_1"]
    assert enqueued == []

    with SessionLocal() as db:
        row = db.query(OutboxEvent).filter_by(event_id="evt_external_1").one()
        assert row.published_at is not None


def test_outbox_publisher_failure_does_not_mark_published():
    _add_event(
        event_id="evt_external_fail",
        event_type="product.content.published",
        aggregate_type="content_draft",
        aggregate_id="draft-1",
    )

    def failing_publisher(event: OutboxEvent) -> None:
        raise RuntimeError("publish failed")

    result = dispatch_pending_events(publisher=failing_publisher)

    assert result == {"fetched": 1, "published": 0, "failed": 1}
    with SessionLocal() as db:
        row = db.query(OutboxEvent).filter_by(event_id="evt_external_fail").one()
        assert row.published_at is None


def test_publish_event_defaults_to_local_noop(monkeypatch):
    monkeypatch.delenv("OUTBOX_PUBLISH_URL", raising=False)
    event = SimpleNamespace(
        event_id="evt_local",
        event_type="product.listing.published",
        occurred_at=None,
        producer="product",
        aggregate_type="listing",
        aggregate_id="listing-1",
        store_id=None,
        version=1,
        idempotency_key="key:evt_local",
        trace_id=None,
        payload={},
    )
    assert publish_event(event) == {"published": True, "mode": "local"}


def test_crawl_task_eager_calls_service(monkeypatch):
    called: list[str] = []
    monkeypatch.setattr(crawl_service, "process_task", lambda task_id: called.append(task_id))

    result = worker_tasks.process_crawl_task.delay("t-1")

    assert result.get() == {"task_id": "t-1", "status": "processed"}
    assert called == ["t-1"]


def test_media_task_eager_calls_service(monkeypatch):
    called: list[str] = []
    monkeypatch.setattr(media_service, "process_task", lambda task_id: called.append(task_id))

    result = worker_tasks.process_media_task.delay("m-1")

    assert result.get() == {"task_id": "m-1", "status": "processed"}
    assert called == ["m-1"]


def test_listing_task_eager_calls_service(monkeypatch):
    called: list[str] = []
    monkeypatch.setattr(
        listing_service,
        "process_record",
        lambda record_id: called.append(record_id) or {"id": record_id},
    )

    result = worker_tasks.process_listing_record.delay("r-1")

    assert result.get() == {"record_id": "r-1", "status": "processed"}
    assert called == ["r-1"]


def test_outbox_task_calls_dispatcher(monkeypatch):
    captured: list[int] = []

    def fake_dispatch(limit: int = 100) -> dict[str, int]:
        captured.append(limit)
        return {"fetched": 2, "published": 2, "failed": 0}

    import app.events.outbox as outbox_module

    monkeypatch.setattr(outbox_module, "dispatch_pending_events", fake_dispatch)

    result = worker_tasks.dispatch_outbox_task.delay(limit=5)

    assert result.get() == {"published": 2}
    assert captured == [5]


def test_dispatch_internal_task_routes_events_in_eager_mode(monkeypatch):
    called: list[tuple[str, str]] = []
    monkeypatch.setattr(
        crawl_service, "process_task", lambda task_id: called.append(("crawl", task_id))
    )
    monkeypatch.setattr(
        media_service, "process_task", lambda task_id: called.append(("media", task_id))
    )
    monkeypatch.setattr(
        listing_service,
        "process_record",
        lambda record_id: called.append(("listing", record_id)),
    )

    crawl_event = SimpleNamespace(
        event_type="product.crawl.requested",
        aggregate_id="task-1",
        payload={"task_id": "task-1"},
    )
    assert worker_tasks.dispatch_internal_task(crawl_event) is not False

    media_event = SimpleNamespace(
        event_type="product.media.requested",
        aggregate_id="media-1",
        payload={"task_id": "media-1"},
    )
    assert worker_tasks.dispatch_internal_task(media_event) is not False

    listing_event = SimpleNamespace(
        event_type="product.listing.publish_requested",
        aggregate_id="listing-1",
        payload={"record_id": "record-1", "listing_id": "listing-1"},
    )
    assert worker_tasks.dispatch_internal_task(listing_event) is not False

    unknown_event = SimpleNamespace(
        event_type="product.listing.published",
        aggregate_id="listing-1",
        payload={},
    )
    assert worker_tasks.dispatch_internal_task(unknown_event) is False
    assert called == [
        ("crawl", "task-1"),
        ("media", "media-1"),
        ("listing", "record-1"),
    ]


@pytest.mark.parametrize("limit", [100])
def test_dispatch_pending_events_respects_limit(limit: int):
    for idx in range(3):
        _add_event(
            event_id=f"evt_limit_{idx}",
            event_type="product.listing.published",
            aggregate_type="listing",
            aggregate_id=f"listing-{idx}",
        )
    published: list[str] = []
    result = dispatch_pending_events(
        limit=2,
        publisher=lambda event: published.append(event.event_id),
    )
    assert result == {"fetched": 2, "published": 2, "failed": 0}
    assert len(published) == 2
    remaining = dispatch_pending_events(
        limit=limit,
        publisher=lambda event: published.append(event.event_id),
    )
    assert remaining == {"fetched": 1, "published": 1, "failed": 0}
