from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import utcnow
from app.errors import DomainError
from app.shared.context import ensure_utc
from app.shared.models import IdempotencyRecord

LOCK_SECONDS = 300


def request_fingerprint(method: str, path: str, body: object, store_id: str | None = None) -> str:
    canonical = json.dumps(
        {"method": method.upper(), "path": path, "store_id": store_id, "body": body},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _ensure_utc(value: datetime | None) -> datetime | None:
    return ensure_utc(value)


def idempotency_begin(
    db: Session,
    *,
    operation: str,
    actor_key: str,
    key: str,
    request_hash: str,
    ttl_hours: int = 24,
    now: datetime | None = None,
) -> tuple[IdempotencyRecord, dict | None]:
    current = now or utcnow()
    record = (
        db.query(IdempotencyRecord)
        .filter(
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.actor_key == actor_key,
            IdempotencyRecord.idempotency_key == key,
        )
        .first()
    )
    if record is None:
        record = IdempotencyRecord(
            operation=operation,
            actor_key=actor_key,
            idempotency_key=key,
            request_hash=request_hash,
            status="in_progress",
            locked_until=current + timedelta(seconds=LOCK_SECONDS),
            created_at=current,
            expires_at=current + timedelta(hours=ttl_hours),
        )
        try:
            with db.begin_nested():
                db.add(record)
                db.flush()
            return record, None
        except IntegrityError:
            record = (
                db.query(IdempotencyRecord)
                .filter(
                    IdempotencyRecord.operation == operation,
                    IdempotencyRecord.actor_key == actor_key,
                    IdempotencyRecord.idempotency_key == key,
                )
                .first()
            )
            if record is None:
                raise

    if record.request_hash != request_hash:
        raise DomainError("IDEMPOTENCY_CONFLICT", "同一 Idempotency-Key 的请求内容不一致", 409)

    if record.status == "completed":
        return record, {"response_status": record.response_status, "data": record.response_body}

    locked_until = _ensure_utc(record.locked_until)
    if record.status == "in_progress" and locked_until is not None and locked_until > current:
        raise DomainError("SHARED_IDEMPOTENCY_IN_PROGRESS", "相同幂等键请求正在处理中", 409)

    record.status = "in_progress"
    record.locked_until = current + timedelta(seconds=LOCK_SECONDS)
    record.completed_at = None
    record.expires_at = current + timedelta(hours=ttl_hours)
    record.response_status = None
    record.response_body = None
    record.response_ref = None
    db.flush()
    return record, None


def idempotency_complete(
    db: Session,
    record: IdempotencyRecord,
    *,
    response_status: int,
    data: object,
    resource_type: str | None = None,
    resource_id: str | None = None,
) -> None:
    record.status = "completed"
    record.response_status = response_status
    record.response_body = data
    record.resource_type = resource_type
    record.resource_id = resource_id
    record.completed_at = utcnow()
    record.locked_until = None
    db.flush()


def idempotency_fail(db: Session, record: IdempotencyRecord) -> None:
    record.status = "failed"
    record.completed_at = utcnow()
    record.locked_until = None
    db.flush()
