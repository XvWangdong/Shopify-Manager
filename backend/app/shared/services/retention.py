from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.config import settings
from app.database import utcnow
from app.shared.adapters.storage import StorageBackend, get_storage
from app.shared.models import FileObject, IdempotencyRecord, InboxEvent, OutboxEvent
from app.shared.services.audit import write_audit

logger = logging.getLogger(__name__)

RETENTION_ACTOR = ActorContext(
    user_id="shared-retention",
    roles=frozenset({"system"}),
    permissions=frozenset(),
    source="system",
)


def _utc(value: datetime | None) -> datetime:
    if value is None:
        return utcnow()
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def cleanup_retention(
    db: Session,
    *,
    now: datetime | None = None,
    outbox_published_retention_days: int | None = None,
    outbox_dead_retention_days: int | None = None,
    inbox_retention_days: int | None = None,
    inbox_dead_retention_days: int | None = None,
    file_deleted_retention_days: int | None = None,
    storage: StorageBackend | None = None,
) -> dict[str, int]:
    current = _utc(now)
    storage_backend = storage or get_storage()
    published_days = (
        settings.shared_retention_outbox_published_days
        if outbox_published_retention_days is None
        else outbox_published_retention_days
    )
    outbox_dead_days = (
        settings.shared_retention_outbox_dead_days
        if outbox_dead_retention_days is None
        else outbox_dead_retention_days
    )
    inbox_days = settings.shared_retention_inbox_days if inbox_retention_days is None else inbox_retention_days
    inbox_dead_days = (
        settings.shared_retention_inbox_dead_days
        if inbox_dead_retention_days is None
        else inbox_dead_retention_days
    )
    file_deleted_days = (
        settings.shared_retention_file_deleted_days
        if file_deleted_retention_days is None
        else file_deleted_retention_days
    )

    counts = {
        "outbox_published_deleted": 0,
        "outbox_dead_deleted": 0,
        "inbox_deleted": 0,
        "idempotency_deleted": 0,
        "files_expired_deleted": 0,
        "file_objects_removed": 0,
    }

    published_cutoff = current - timedelta(days=published_days)
    published_query = db.query(OutboxEvent).filter(
        OutboxEvent.status == "published",
        func.coalesce(OutboxEvent.published_at, OutboxEvent.created_at) < published_cutoff,
    )
    counts["outbox_published_deleted"] = published_query.delete(synchronize_session=False)

    dead_cutoff = current - timedelta(days=outbox_dead_days)
    counts["outbox_dead_deleted"] = (
        db.query(OutboxEvent)
        .filter(OutboxEvent.status == "dead", OutboxEvent.created_at < dead_cutoff)
        .delete(synchronize_session=False)
    )

    inbox_cutoff = current - timedelta(days=inbox_days)
    counts["inbox_deleted"] += (
        db.query(InboxEvent)
        .filter(
            InboxEvent.status.in_(["processed", "skipped"]),
            InboxEvent.received_at < inbox_cutoff,
        )
        .delete(synchronize_session=False)
    )
    inbox_dead_cutoff = current - timedelta(days=inbox_dead_days)
    counts["inbox_deleted"] += (
        db.query(InboxEvent)
        .filter(InboxEvent.status == "dead", InboxEvent.received_at < inbox_dead_cutoff)
        .delete(synchronize_session=False)
    )

    counts["idempotency_deleted"] = (
        db.query(IdempotencyRecord)
        .filter(IdempotencyRecord.expires_at < current)
        .delete(synchronize_session=False)
    )

    expired_pending = (
        db.query(FileObject)
        .filter(
            FileObject.status == "pending_upload",
            FileObject.expires_at.isnot(None),
            FileObject.expires_at < current,
        )
        .all()
    )
    for file_obj in expired_pending:
        if _delete_object(storage_backend, file_obj.object_key):
            counts["file_objects_removed"] += 1
        file_obj.status = "deleted"
        file_obj.deleted_at = current
        file_obj.expires_at = None
        file_obj.updated_at = current
        file_obj.version = (file_obj.version or 1) + 1
        counts["files_expired_deleted"] += 1
    db.flush()

    deleted_cutoff = current - timedelta(days=file_deleted_days)
    old_deleted = (
        db.query(FileObject)
        .filter(
            FileObject.status == "deleted",
            FileObject.deleted_at.isnot(None),
            FileObject.deleted_at < deleted_cutoff,
        )
        .all()
    )
    for file_obj in old_deleted:
        if _delete_object(storage_backend, file_obj.object_key):
            counts["file_objects_removed"] += 1

    write_audit(
        db,
        actor=RETENTION_ACTOR,
        action="shared.retention.cleanup",
        resource_type="shared_retention",
        resource_id="cleanup",
        diff={**counts, "executed_at": current.isoformat()},
    )
    db.flush()
    return counts


def _delete_object(storage: StorageBackend, object_key: str) -> bool:
    try:
        storage.delete(object_key)
        return True
    except Exception:  # noqa: BLE001
        logger.exception("failed to delete retained file object: %s", object_key)
        return False
