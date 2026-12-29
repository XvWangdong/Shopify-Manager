from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.config import settings
from app.database import SessionLocal, utcnow
from app.shared.models import OutboxEvent
from app.shared.services.audit import write_audit
from app.shared.services.outbox import event_to_envelope

logger = logging.getLogger(__name__)

LEASE_SECONDS = 60


def publish_event_default(envelope: dict) -> None:
    if settings.shared_event_broker_url:
        from app.shared.adapters.broker import publish_event_broker

        publish_event_broker(envelope)
        return
    url = settings.shared_event_publish_url
    if not url:
        logger.debug("shared event publish local mode: %s", envelope.get("event_type"))
        return
    response = httpx.post(url, json=envelope, timeout=5.0)
    response.raise_for_status()


def relay_pending_outbox(
    *,
    limit: int = 100,
    publisher: Callable[[dict], None] | None = None,
    now: datetime | None = None,
    max_attempts: int = 10,
    session_factory: Callable[[], Session] | None = None,
) -> dict[str, int]:
    factory = session_factory or SessionLocal
    publish = publisher or publish_event_default
    current = now or utcnow()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    counts = {"fetched": 0, "published": 0, "failed": 0, "dead": 0}

    session = factory()
    items: list[tuple[int, int, str, str | None, str, dict]] = []
    try:
        query = session.query(OutboxEvent).filter(
            or_(
                and_(
                    OutboxEvent.status.in_(["pending", "failed"]),
                    OutboxEvent.next_attempt_at <= current,
                ),
                and_(
                    OutboxEvent.status == "publishing",
                    OutboxEvent.locked_until.isnot(None),
                    OutboxEvent.locked_until < current,
                ),
            )
        )
        if session.get_bind().dialect.name == "postgresql":
            query = query.with_for_update(skip_locked=True)
        events = query.order_by(OutboxEvent.id.asc()).limit(limit).all()
        counts["fetched"] = len(events)
        if not events:
            return counts
        for event in events:
            event.status = "publishing"
            event.attempts = (event.attempts or 0) + 1
            event.locked_by = "shared-relay"
            event.locked_until = current + timedelta(seconds=LEASE_SECONDS)
            items.append(
                (
                    event.id,
                    event.attempts,
                    event.event_id,
                    event.store_id,
                    event.event_type,
                    event_to_envelope(event),
                )
            )
        session.commit()
    finally:
        session.close()

    results: list[tuple[tuple[int, int, str, str | None, str, dict], bool, str | None]] = []
    for item in items:
        try:
            publish(item[5])
            results.append((item, True, None))
        except Exception as exc:  # noqa: BLE001
            results.append((item, False, str(exc)[:512]))

    session = factory()
    try:
        for item, ok, error in results:
            event_pk, attempts, event_id, store_id, event_type, _envelope = item
            event = session.get(OutboxEvent, event_pk)
            if event is None:
                continue
            if ok:
                event.status = "published"
                event.published_at = current
                event.last_error = None
                event.locked_until = None
                event.locked_by = None
                counts["published"] += 1
            else:
                if attempts >= max_attempts:
                    event.status = "dead"
                    event.last_error = error
                    event.locked_until = None
                    event.locked_by = None
                    event.next_attempt_at = current
                    counts["dead"] += 1
                    actor = ActorContext(
                        user_id="shared-relay",
                        roles=frozenset({"system"}),
                        permissions=frozenset(),
                        source="system",
                    )
                    write_audit(
                        session,
                        actor=actor,
                        action="shared.outbox.dead_lettered",
                        resource_type="outbox_event",
                        resource_id=event_id,
                        store_id=store_id,
                        result="failed",
                        reason_code="OUTBOX_DEAD",
                        diff={"event_type": event_type, "attempts": attempts},
                    )
                else:
                    event.status = "failed"
                    event.last_error = error
                    event.locked_until = None
                    event.locked_by = None
                    delay = min(60 * (2 ** (max(attempts, 1) - 1)), 3600)
                    event.next_attempt_at = current + timedelta(seconds=delay)
                    counts["failed"] += 1
        session.commit()
    finally:
        session.close()
    return counts
