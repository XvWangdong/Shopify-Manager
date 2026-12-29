from __future__ import annotations

import json
import re
import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.database import utcnow
from app.envelope import dt_str
from app.errors import DomainError
from app.shared.models import OutboxEvent

EVENT_TYPE_RE = re.compile(r"^[a-z_]+(\.[a-z_]+){2,}$")
ALLOWED_PRODUCERS = frozenset(
    {"product", "marketing", "trade", "service", "finance", "intelligence", "platform", "shared", "agent"}
)
MAX_PAYLOAD_BYTES = 262144


def _emit_error(field: str, message: str) -> DomainError:
    return DomainError(
        "VALIDATION_ERROR",
        message,
        400,
        [{"field": field, "reason": "invalid", "message": message}],
    )


def emit_event(
    db: Session,
    *,
    event_type: str,
    producer: str,
    aggregate_type: str,
    aggregate_id: str,
    payload: dict | None = None,
    store_id: str | None = None,
    version: int = 1,
    schema_version: int = 1,
    idempotency_key: str | None = None,
    trace_id: str | None = None,
) -> OutboxEvent:
    if not event_type or len(event_type) > 96 or not EVENT_TYPE_RE.match(event_type):
        raise _emit_error("event_type", "event_type 格式非法")
    if producer not in ALLOWED_PRODUCERS:
        raise _emit_error("producer", "producer 非法")
    if not aggregate_type or len(aggregate_type) > 48:
        raise _emit_error("aggregate_type", "aggregate_type 非法")
    if not aggregate_id or len(aggregate_id) > 64:
        raise _emit_error("aggregate_id", "aggregate_id 非法")
    if isinstance(version, bool) or not isinstance(version, int) or version < 0:
        raise _emit_error("version", "version 非法")
    if isinstance(schema_version, bool) or not isinstance(schema_version, int) or schema_version < 1:
        raise _emit_error("schema_version", "schema_version 非法")
    body = payload if payload is not None else {}
    if not isinstance(body, dict):
        raise _emit_error("payload", "payload 必须为对象")
    try:
        raw = json.dumps(body, ensure_ascii=False, default=str)
    except (TypeError, ValueError) as exc:
        raise _emit_error("payload", "payload 无法序列化") from exc
    if len(raw.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        raise DomainError("SHARED_EVENT_PAYLOAD_TOO_LARGE", "事件载荷超过 256KB 上限", 422)

    key = idempotency_key or f"{event_type}:{aggregate_id}:v{version}"
    existing = db.query(OutboxEvent).filter(OutboxEvent.idempotency_key == key).first()
    if existing is not None:
        return existing

    from app.shared.services.contracts import validate_event_payload

    validate_event_payload(db, event_type, schema_version, body)

    now = utcnow()
    event = OutboxEvent(
        event_id="evt_" + uuid.uuid4().hex,
        event_type=event_type,
        schema_version=schema_version,
        occurred_at=now,
        producer=producer,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        store_id=store_id,
        version=version,
        idempotency_key=key,
        trace_id=trace_id,
        payload=body,
        status="pending",
        attempts=0,
        next_attempt_at=now,
        created_at=now,
    )
    db.add(event)
    db.flush()
    return event


def outbox_to_dict(event: OutboxEvent, *, include_payload: bool = False) -> dict:
    data = {
        "id": event.id,
        "event_id": event.event_id,
        "event_type": event.event_type,
        "schema_version": event.schema_version,
        "occurred_at": dt_str(event.occurred_at),
        "producer": event.producer,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "store_id": event.store_id,
        "version": event.version,
        "idempotency_key": event.idempotency_key,
        "trace_id": event.trace_id,
        "status": event.status,
        "attempts": event.attempts,
        "next_attempt_at": dt_str(event.next_attempt_at),
        "last_error": event.last_error,
        "published_at": dt_str(event.published_at),
        "locked_until": dt_str(event.locked_until),
        "locked_by": event.locked_by,
        "created_at": dt_str(event.created_at),
    }
    if include_payload:
        data["payload"] = event.payload or {}
    return data


def event_to_envelope(event: OutboxEvent) -> dict:
    return {
        "event_id": event.event_id,
        "event_type": event.event_type,
        "schema_version": event.schema_version,
        "occurred_at": dt_str(event.occurred_at),
        "producer": event.producer,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "store_id": event.store_id,
        "version": event.version,
        "idempotency_key": event.idempotency_key,
        "trace_id": event.trace_id,
        "payload": event.payload or {},
    }
