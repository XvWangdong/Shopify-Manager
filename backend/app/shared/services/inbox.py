from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import utcnow
from app.envelope import dt_str
from app.errors import DomainError, not_found
from app.shared.models import InboxEvent


def inbox_to_dict(row: InboxEvent) -> dict:
    return {
        "id": row.id,
        "consumer_domain": row.consumer_domain,
        "consumer": row.consumer,
        "event_id": row.event_id,
        "event_type": row.event_type,
        "idempotency_key": row.idempotency_key,
        "store_id": row.store_id,
        "status": row.status,
        "attempts": row.attempts,
        "last_error": row.last_error,
        "received_at": dt_str(row.received_at),
        "processed_at": dt_str(row.processed_at),
        "expires_at": dt_str(row.expires_at),
    }


def _require_envelope(envelope: dict) -> tuple[str, str]:
    event_id = envelope.get("event_id") if isinstance(envelope, dict) else None
    event_type = envelope.get("event_type") if isinstance(envelope, dict) else None
    if not isinstance(event_id, str) or not event_id or not isinstance(event_type, str) or not event_type:
        raise DomainError(
            "VALIDATION_ERROR",
            "envelope 缺少 event_id/event_type",
            400,
            [{"field": "envelope", "reason": "invalid", "message": "缺少 event_id/event_type"}],
        )
    return event_id, event_type


def _run_handler(
    db: Session, row: InboxEvent, envelope: dict, handler: Callable[[dict], Any]
) -> str:
    try:
        handler(envelope)
    except Exception as exc:  # noqa: BLE001
        row.status = "failed"
        row.last_error = str(exc)[:2000]
        row.processed_at = None
        db.flush()
        raise
    row.status = "processed"
    row.last_error = None
    row.processed_at = utcnow()
    db.flush()
    return "processed"


def consume_once(
    db: Session,
    *,
    consumer_domain: str,
    consumer: str,
    envelope: dict,
    handler: Callable[[dict], Any],
) -> str:
    event_id, event_type = _require_envelope(envelope)
    row = (
        db.query(InboxEvent)
        .filter(InboxEvent.consumer == consumer, InboxEvent.event_id == event_id)
        .first()
    )
    if row is None:
        now = utcnow()
        row = InboxEvent(
            consumer_domain=consumer_domain,
            consumer=consumer,
            event_id=event_id,
            event_type=event_type,
            idempotency_key=envelope.get("idempotency_key"),
            store_id=envelope.get("store_id"),
            status="processing",
            attempts=1,
            received_at=now,
        )
        try:
            with db.begin_nested():
                db.add(row)
                db.flush()
        except IntegrityError:
            row = (
                db.query(InboxEvent)
                .filter(InboxEvent.consumer == consumer, InboxEvent.event_id == event_id)
                .first()
            )
            if row is None:
                raise
        else:
            return _run_handler(db, row, envelope, handler)

    if row.status in {"processed", "skipped", "processing"}:
        return "duplicate"
    if row.status == "dead":
        return "skipped"
    if row.status in {"failed", "received"}:
        row.attempts = (row.attempts or 1) + 1
        row.status = "processing"
        row.last_error = None
        row.processed_at = None
        db.flush()
        return _run_handler(db, row, envelope, handler)
    return "duplicate"


def mark_inbox_dead(db: Session, inbox_id: str, error: str | None = None) -> InboxEvent:
    row = db.get(InboxEvent, inbox_id)
    if row is None:
        raise not_found("SHARED_INBOX_ENTRY_NOT_FOUND", "Inbox 记录不存在")
    row.status = "dead"
    if error is not None:
        row.last_error = error
    row.processed_at = None
    db.flush()
    return row
