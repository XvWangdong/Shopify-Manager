from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.database import SessionLocal, reset_db, utcnow
from app.shared.adapters.storage import get_storage
from app.shared.models import AuditLog, FileObject, IdempotencyRecord, InboxEvent, OutboxEvent
from app.shared.services.retention import cleanup_retention


def _db() -> Session:
    return SessionLocal()


def test_retention_cleanup_removes_expired_rows_and_file_objects():
    reset_db()
    now = utcnow()
    storage = get_storage()

    expired_key = "tmp/expired-pending-upload/obj"
    deleted_key = "product_upload/product/old-deleted/obj"
    kept_deleted_key = "product_upload/product/recent-deleted/obj"
    storage.put_bytes(expired_key, b"partial", mime_type="image/png")
    storage.put_bytes(deleted_key, b"old", mime_type="image/png")
    storage.put_bytes(kept_deleted_key, b"recent", mime_type="image/png")

    db = _db()
    try:
        db.add_all(
            [
                OutboxEvent(
                    event_id="evt_ret_old_published",
                    event_type="custom.demo.retention",
                    producer="shared",
                    aggregate_type="demo",
                    aggregate_id="1",
                    idempotency_key="ret-old-published",
                    payload={},
                    status="published",
                    attempts=1,
                    published_at=now - timedelta(days=20),
                    next_attempt_at=now - timedelta(days=20),
                    created_at=now - timedelta(days=20),
                ),
                OutboxEvent(
                    event_id="evt_ret_recent_published",
                    event_type="custom.demo.retention",
                    producer="shared",
                    aggregate_type="demo",
                    aggregate_id="2",
                    idempotency_key="ret-recent-published",
                    payload={},
                    status="published",
                    attempts=1,
                    published_at=now - timedelta(days=2),
                    next_attempt_at=now - timedelta(days=2),
                    created_at=now - timedelta(days=2),
                ),
                OutboxEvent(
                    event_id="evt_ret_old_dead",
                    event_type="custom.demo.retention",
                    producer="shared",
                    aggregate_type="demo",
                    aggregate_id="3",
                    idempotency_key="ret-old-dead",
                    payload={},
                    status="dead",
                    attempts=10,
                    next_attempt_at=now - timedelta(days=100),
                    created_at=now - timedelta(days=100),
                ),
                OutboxEvent(
                    event_id="evt_ret_old_pending",
                    event_type="custom.demo.retention",
                    producer="shared",
                    aggregate_type="demo",
                    aggregate_id="4",
                    idempotency_key="ret-old-pending",
                    payload={},
                    status="pending",
                    next_attempt_at=now - timedelta(days=100),
                    created_at=now - timedelta(days=100),
                ),
                InboxEvent(
                    consumer_domain="platform",
                    consumer="platform.retention",
                    event_id="evt_inbox_old_processed",
                    event_type="custom.demo.retention",
                    status="processed",
                    received_at=now - timedelta(days=70),
                    processed_at=now - timedelta(days=70),
                ),
                InboxEvent(
                    consumer_domain="platform",
                    consumer="platform.retention",
                    event_id="evt_inbox_recent_processed",
                    event_type="custom.demo.retention",
                    status="processed",
                    received_at=now - timedelta(days=10),
                    processed_at=now - timedelta(days=10),
                ),
                InboxEvent(
                    consumer_domain="platform",
                    consumer="platform.retention",
                    event_id="evt_inbox_old_dead",
                    event_type="custom.demo.retention",
                    status="dead",
                    received_at=now - timedelta(days=100),
                ),
                InboxEvent(
                    consumer_domain="platform",
                    consumer="platform.retention",
                    event_id="evt_inbox_recent_dead",
                    event_type="custom.demo.retention",
                    status="dead",
                    received_at=now - timedelta(days=10),
                ),
                IdempotencyRecord(
                    operation="GET:/demo",
                    actor_key="user:u1",
                    idempotency_key="idem-expired",
                    request_hash="h1",
                    status="completed",
                    response_status=200,
                    response_body={"ok": True},
                    created_at=now - timedelta(days=3),
                    expires_at=now - timedelta(days=1),
                ),
                IdempotencyRecord(
                    operation="GET:/demo",
                    actor_key="user:u2",
                    idempotency_key="idem-active",
                    request_hash="h2",
                    status="completed",
                    response_status=200,
                    response_body={"ok": True},
                    created_at=now,
                    expires_at=now + timedelta(days=1),
                ),
                FileObject(
                    id="file-ret-expired",
                    store_id=None,
                    is_shared=True,
                    source_domain="shared",
                    purpose="other",
                    storage_provider="local",
                    bucket="shared",
                    object_key=expired_key,
                    filename="partial.png",
                    mime_type="image/png",
                    size_bytes=7,
                    status="pending_upload",
                    scan_status="pending",
                    expires_at=now - timedelta(hours=1),
                    created_at=now - timedelta(hours=2),
                ),
                FileObject(
                    id="file-ret-deleted",
                    store_id=None,
                    is_shared=True,
                    source_domain="shared",
                    purpose="other",
                    storage_provider="local",
                    bucket="shared",
                    object_key=deleted_key,
                    filename="old.png",
                    mime_type="image/png",
                    size_bytes=3,
                    status="deleted",
                    scan_status="passed",
                    deleted_at=now - timedelta(days=10),
                    created_at=now - timedelta(days=20),
                ),
                FileObject(
                    id="file-ret-deleted-recent",
                    store_id=None,
                    is_shared=True,
                    source_domain="shared",
                    purpose="other",
                    storage_provider="local",
                    bucket="shared",
                    object_key=kept_deleted_key,
                    filename="recent.png",
                    mime_type="image/png",
                    size_bytes=6,
                    status="deleted",
                    scan_status="passed",
                    deleted_at=now - timedelta(days=1),
                    created_at=now - timedelta(days=3),
                ),
            ]
        )
        db.commit()

        counts = cleanup_retention(db, now=now)
        db.commit()

        assert counts == {
            "outbox_published_deleted": 1,
            "outbox_dead_deleted": 1,
            "inbox_deleted": 2,
            "idempotency_deleted": 1,
            "files_expired_deleted": 1,
            "file_objects_removed": 2,
        }
        remaining_outbox = {row.event_id for row in db.query(OutboxEvent).all()}
        assert remaining_outbox == {"evt_ret_recent_published", "evt_ret_old_pending"}
        remaining_inbox = {row.event_id for row in db.query(InboxEvent).all()}
        assert remaining_inbox == {"evt_inbox_recent_processed", "evt_inbox_recent_dead"}
        remaining_idem = {row.idempotency_key for row in db.query(IdempotencyRecord).all()}
        assert remaining_idem == {"idem-active"}

        expired_file = db.get(FileObject, "file-ret-expired")
        assert expired_file.status == "deleted"
        assert expired_file.deleted_at is not None
        assert expired_file.version == 2

        audit = (
            db.query(AuditLog)
            .filter(AuditLog.action == "shared.retention.cleanup")
            .one()
        )
        assert audit.result == "success"
        assert audit.diff["outbox_published_deleted"] == 1
        assert audit.diff["file_objects_removed"] == 2
    finally:
        db.close()

    try:
        storage.head(expired_key)
        raise AssertionError("expired pending upload object should be removed")
    except FileNotFoundError:
        pass
    try:
        storage.head(deleted_key)
        raise AssertionError("old deleted file object should be removed")
    except FileNotFoundError:
        pass
    assert storage.head(kept_deleted_key).size_bytes == 6


def test_retention_celery_task_registration_and_run():
    from app.workers.celery_app import celery_app
    from app.workers.tasks import cleanup_shared_retention

    assert "shared.retention.cleanup" in celery_app.tasks
    assert celery_app.conf.task_routes["shared.retention.cleanup"]["queue"] == "shared.maintenance"
    assert "shared.retention.cleanup" in {
        entry["task"] for entry in celery_app.conf.beat_schedule.values()
    }
    reset_db()
    result = cleanup_shared_retention()
    assert result["outbox_published_deleted"] == 0
    assert result["file_objects_removed"] == 0
