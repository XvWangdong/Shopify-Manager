from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import SessionLocal, reset_db, utcnow
from app.main import app
from app.shared.models import AuditLog, CodeSequence, IdempotencyRecord, OutboxEvent
from app.shared.services import audit as audit_service
from app.shared.services import codes as codes_service
from app.shared.services import idempotency as idem_service
from app.shared.services import outbox as outbox_service


def _db() -> Session:
    return SessionLocal()


def test_permissions_and_internal_auth_and_denied_audit():
    reset_db()
    with TestClient(app) as client:
        resp = client.get("/api/v1/shared/codes/sequences")
        assert resp.status_code == 200
        resp = client.get(
            "/api/v1/shared/codes/sequences",
            headers={"X-Permissions": "product:read"},
        )
        assert resp.status_code == 403
        assert resp.json()["code"] == "FORBIDDEN"

        resp = client.post(
            "/api/v1/shared/internal/codes/reserve",
            json={"domain": "product", "code_type": "spu"},
        )
        assert resp.status_code == 401
        resp = client.post(
            "/api/v1/shared/internal/codes/reserve",
            headers={"X-Service-Name": "product"},
            json={"domain": "product", "code_type": "spu"},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["items"][0]["formatted"] == "SPU-1001"

    db = _db()
    try:
        denied = db.query(AuditLog).filter(AuditLog.action == "shared.access.denied").all()
        assert denied, "denied audit should be persisted"
    finally:
        db.close()


def test_audit_write_redaction_denied_and_query():
    reset_db()
    db = _db()
    try:
        actor = ActorContext(user_id="user-a", site_ids=frozenset({"store-1"}))
        row = audit_service.write_audit(
            db,
            actor=actor,
            action="shared.test.write",
            resource_type="thing",
            resource_id="1",
            store_id="store-1",
            diff={"password": "secret", "token": "t", "nested": {"api_key": "k", "ok": 1}},
        )
        db.commit()
        assert row.diff["password"] == "[REDACTED]"
        assert row.diff["token"] == "[REDACTED]"
        assert row.diff["nested"]["api_key"] == "[REDACTED]"
        assert row.diff["nested"]["ok"] == 1

        denied = audit_service.write_denied_audit(
            actor=actor,
            action="shared.access.denied",
            resource_type="shared_endpoint",
            resource_id="GET /x",
            reason_code="FORBIDDEN",
        )
        assert denied is not None
        assert denied.result == "denied"

        # default 7-day window, filters, pagination
        rows, total = audit_service.list_audit_logs(db, actor, action="shared.test.write")
        assert total == 1 and rows[0].id == row.id
        try:
            audit_service.list_audit_logs(db, actor, store_id="other")
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "SITE_SCOPE_DENIED"
        else:
            raise AssertionError("expected SITE_SCOPE_DENIED")
        unscoped = ActorContext(user_id="admin", site_ids=None)
        rows, total = audit_service.list_audit_logs(db, unscoped, result="denied")
        assert total == 1
    finally:
        db.close()

    with TestClient(app) as client:
        resp = client.get(
            "/api/v1/shared/audit-logs",
            headers={"X-Permissions": "product:read"},
        )
        assert resp.status_code == 403
        resp = client.get(
            "/api/v1/shared/audit-logs",
            params={"action": "shared.test.write"},
            headers={"X-Permissions": "platform:audit_read", "X-Site-Ids": "store-1"},
        )
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["total"] == 1
        assert body["items"][0]["diff"]["password"] == "[REDACTED]"
        # out of scope store -> 403
        resp = client.get(
            "/api/v1/shared/audit-logs",
            params={"store_id": "store-2"},
            headers={"X-Permissions": "platform:audit_read", "X-Site-Ids": "store-1"},
        )
        assert resp.status_code == 403
        # internal audit append
        resp = client.post(
            "/api/v1/shared/internal/audit-logs",
            headers={"X-Service-Name": "product"},
            json={
                "actor_type": "system",
                "action": "shared.test.internal",
                "resource_type": "thing",
                "resource_id": "2",
                "diff": {"password": "x"},
            },
        )
        assert resp.status_code == 201
        assert "id" in resp.json()["data"]


def test_idempotency_lifecycle():
    reset_db()
    db = _db()
    try:
        fp = idem_service.request_fingerprint("post", "/x", {"a": 1})
        assert fp == idem_service.request_fingerprint("POST", "/x", {"a": 1})
        assert fp != idem_service.request_fingerprint("POST", "/x", {"a": 2})
        now = datetime(2026, 11, 18, tzinfo=timezone.utc)
        rec, cached = idem_service.idempotency_begin(
            db, operation="op", actor_key="user:1", key="k1", request_hash=fp, now=now
        )
        assert cached is None and rec.status == "in_progress"
        idem_service.idempotency_complete(db, rec, response_status=201, data={"id": "x"})
        db.commit()

        rec2, cached = idem_service.idempotency_begin(
            db, operation="op", actor_key="user:1", key="k1", request_hash=fp, now=now
        )
        assert cached == {"response_status": 201, "data": {"id": "x"}}
        assert rec2.id == rec.id

        try:
            idem_service.idempotency_begin(
                db, operation="op", actor_key="user:1", key="k1", request_hash="other", now=now
            )
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "IDEMPOTENCY_CONFLICT"
        else:
            raise AssertionError("expected IDEMPOTENCY_CONFLICT")

        # in progress and lease active
        rec3, _ = idem_service.idempotency_begin(
            db, operation="op", actor_key="user:2", key="k2", request_hash="hash", now=now
        )
        db.commit()
        try:
            idem_service.idempotency_begin(
                db, operation="op", actor_key="user:2", key="k2", request_hash="hash", now=now + timedelta(seconds=10)
            )
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "SHARED_IDEMPOTENCY_IN_PROGRESS"
        else:
            raise AssertionError("expected in progress")
        # lease expired -> reclaimed
        rec4, cached = idem_service.idempotency_begin(
            db, operation="op", actor_key="user:2", key="k2", request_hash="hash", now=now + timedelta(seconds=301)
        )
        assert cached is None and rec4.status == "in_progress"
        idem_service.idempotency_fail(db, rec4)
        db.commit()
        _, cached = idem_service.idempotency_begin(
            db, operation="op", actor_key="user:2", key="k2", request_hash="hash", now=now + timedelta(seconds=400)
        )
        assert cached is None
        db.commit()
        assert db.query(IdempotencyRecord).count() == 2
    finally:
        db.close()


def test_code_sequences_and_api():
    reset_db()
    db = _db()
    try:
        r1 = codes_service.reserve_code(db, "product", "spu")
        r2 = codes_service.reserve_code(db, "product", "spu")
        assert [x.formatted for x in r1 + r2] == ["SPU-1001", "SPU-1002"]
        batch = codes_service.reserve_code(db, "product", "spu", count=2)
        assert [x.formatted for x in batch] == ["SPU-1003", "SPU-1004"]
        day1 = datetime(2026, 11, 18, 10, 0, tzinfo=timezone.utc)
        a = codes_service.reserve_code(db, "product", "crawl_task", now=day1)
        b = codes_service.reserve_code(db, "product", "crawl_task", now=day1)
        c = codes_service.reserve_code(db, "product", "crawl_task", now=day1 + timedelta(days=1))
        assert a[0].formatted == "CR-20261118-001"
        assert b[0].formatted == "CR-20261118-002"
        assert c[0].formatted == "CR-20261119-001"
        db.commit()

        try:
            codes_service.reserve_code(db, "product", "unknown")
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "SHARED_CODE_TYPE_UNKNOWN"
        else:
            raise AssertionError("expected unknown type")

        definition = db.query(CodeSequence).filter_by(domain="product", code_type="dd").one()
        definition.scope_policy = "custom"
        definition.status = "disabled"
        db.flush()
        try:
            codes_service.reserve_code(db, "product", "dd", scope_key="x")
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "SHARED_CODE_SEQUENCE_DISABLED"
        else:
            raise AssertionError("expected disabled")
        db.rollback()

        # custom scope requires scope_key
        definition = db.query(CodeSequence).filter_by(domain="product", code_type="dd").one()
        definition.scope_policy = "custom"
        db.flush()
        try:
            codes_service.reserve_code(db, "product", "dd")
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "SHARED_CODE_SCOPE_INVALID"
        else:
            raise AssertionError("expected scope invalid")
        db.rollback()
    finally:
        db.close()

    with TestClient(app) as client:
        resp = client.get("/api/v1/shared/codes/sequences")
        assert resp.status_code == 200
        items = resp.json()["data"]["items"]
        assert len(items) == 7
        spu = next(x for x in items if x["code_type"] == "spu")
        assert spu["counter_count"] == 1
        resp = client.get(f"/api/v1/shared/codes/sequences/{spu['id']}/counters")
        assert resp.status_code == 200
        assert resp.json()["data"]["items"][0]["next_value"] == 1005
        resp = client.get("/api/v1/shared/codes/sequences/missing/counters")
        assert resp.status_code == 404


def test_outbox_emit_and_serialization():
    reset_db()
    db = _db()
    try:
        ev = outbox_service.emit_event(
            db,
            event_type="shared.test.kernel_event",
            producer="shared",
            aggregate_type="test",
            aggregate_id="agg-1",
            payload={"x": 1},
        )
        db.commit()
        assert ev.status == "pending"
        assert ev.idempotency_key == "shared.test.kernel_event:agg-1:v1"
        again = outbox_service.emit_event(
            db,
            event_type="shared.test.kernel_event",
            producer="shared",
            aggregate_type="test",
            aggregate_id="agg-1",
            payload={"x": 2},
        )
        db.commit()
        assert again.event_id == ev.event_id
        assert db.query(OutboxEvent).count() == 1
        data = outbox_service.outbox_to_dict(ev)
        assert "payload" not in data and data["trace_id"] is None
        data2 = outbox_service.outbox_to_dict(ev, include_payload=True)
        assert data2["payload"] == {"x": 1}
        try:
            outbox_service.emit_event(
                db, event_type="Bad", producer="shared", aggregate_type="t", aggregate_id="1"
            )
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "VALIDATION_ERROR"
        else:
            raise AssertionError("expected invalid event_type")
        try:
            outbox_service.emit_event(
                db,
                event_type="shared.test.big",
                producer="shared",
                aggregate_type="t",
                aggregate_id="1",
                payload={"blob": "x" * 300000},
            )
        except Exception as exc:  # noqa: BLE001
            assert getattr(exc, "code", None) == "SHARED_EVENT_PAYLOAD_TOO_LARGE"
        else:
            raise AssertionError("expected payload too large")
    finally:
        db.close()
