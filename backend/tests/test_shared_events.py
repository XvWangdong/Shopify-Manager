from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import SessionLocal, reset_db, utcnow
from app.errors import DomainError
from app.main import app
from app.shared.models import AuditLog, EventContract, InboxEvent, OutboxEvent
from app.shared.services.contracts import validate_event_payload
from app.shared.services.inbox import consume_once, mark_inbox_dead
from app.shared.services.outbox import emit_event
from app.shared.workers.relay import relay_pending_outbox


def _db() -> Session:
    return SessionLocal()


def _contract_body(event_type: str = "custom.demo.flow_created", **extra) -> dict:
    body = {
        "event_type": event_type,
        "schema_version": 1,
        "producer": "shared",
        "aggregate_type": "demo",
        "payload_schema": {
            "type": "object",
            "required": ["id"],
            "properties": {"id": {"type": "string"}},
        },
        "owner": "SharedTest",
        "description": "测试契约",
    }
    body.update(extra)
    return body


def test_contracts_seed_and_api_lifecycle():
    reset_db()
    db = _db()
    try:
        seeded = (
            db.query(EventContract)
            .filter(EventContract.producer == "shared", EventContract.status == "active")
            .all()
        )
        assert {c.event_type for c in seeded} == {
            "shared.store.status_changed",
            "shared.dictionary.updated",
            "shared.file.ready",
            "shared.file.quarantined",
            "shared.file.deleted",
        }
        assert all(c.schema_version == 1 for c in seeded)
    finally:
        db.close()

    with TestClient(app) as client:
        resp = client.get(
            "/api/v1/shared/events/contracts",
            headers={"X-Permissions": "product:read"},
        )
        assert resp.status_code == 403
        resp = client.get("/api/v1/shared/events/contracts")
        assert resp.status_code == 200
        assert resp.json()["data"]["total"] >= 5

        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=_contract_body(),
            headers={"Idempotency-Key": "contract-1"},
        )
        assert resp.status_code == 201, resp.text
        contract = resp.json()["data"]
        assert contract["status"] == "draft" and contract["version"] == 1
        # replay
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=_contract_body(),
            headers={"Idempotency-Key": "contract-1"},
        )
        assert resp.status_code == 201 and resp.headers.get("Idempotent-Replayed") == "true"

        # duplicate
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=_contract_body(),
            headers={"Idempotency-Key": "contract-dup"},
        )
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_EVENT_CONTRACT_DUPLICATE"
        # external $ref schema invalid
        bad_schema = _contract_body(event_type="custom.demo.bad_ref")
        bad_schema["payload_schema"] = {"$ref": "https://example.com/schema.json"}
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=bad_schema,
            headers={"Idempotency-Key": "contract-bad-ref"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_EVENT_CONTRACT_INVALID_SCHEMA"
        # invalid type schema
        bad_schema = _contract_body(event_type="custom.demo.bad_type")
        bad_schema["payload_schema"] = {"type": "not-a-type"}
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=bad_schema,
            headers={"Idempotency-Key": "contract-bad-type"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_EVENT_CONTRACT_INVALID_SCHEMA"
        # non-draft on create rejected
        bad_status = _contract_body(event_type="custom.demo.non_draft", status="active")
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=bad_status,
            headers={"Idempotency-Key": "contract-non-draft"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_EVENT_CONTRACT_INVALID_STATE"
        # invalid event_type
        bad_event = _contract_body(event_type="BadType")
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=bad_event,
            headers={"Idempotency-Key": "contract-bad-event"},
        )
        assert resp.status_code == 400

        cid = contract["id"]
        # invalid transition draft -> retire
        resp = client.post(
            f"/api/v1/shared/events/contracts/{cid}/actions/retire",
            json={"version": 1},
            headers={"Idempotency-Key": "contract-retire-invalid"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_EVENT_CONTRACT_INVALID_STATE"
        # version conflict
        resp = client.post(
            f"/api/v1/shared/events/contracts/{cid}/actions/activate",
            json={"version": 2},
            headers={"Idempotency-Key": "contract-activate-old"},
        )
        assert resp.status_code == 409 and resp.json()["code"] == "VERSION_CONFLICT"
        # activate
        resp = client.post(
            f"/api/v1/shared/events/contracts/{cid}/actions/activate",
            json={"version": 1},
            headers={"Idempotency-Key": "contract-activate"},
        )
        assert resp.status_code == 200 and resp.json()["data"]["status"] == "active"
        resp = client.post(
            f"/api/v1/shared/events/contracts/{cid}/actions/deprecate",
            json={"version": 2, "note": "下线计划"},
            headers={"Idempotency-Key": "contract-deprecate"},
        )
        assert resp.status_code == 200 and resp.json()["data"]["status"] == "deprecated"
        resp = client.post(
            f"/api/v1/shared/events/contracts/{cid}/actions/retire",
            json={"version": 3, "note": "退役"},
            headers={"Idempotency-Key": "contract-retire"},
        )
        assert resp.status_code == 200 and resp.json()["data"]["status"] == "retired"
        resp = client.get("/api/v1/shared/events/contracts", params={"event_type": "custom.demo.flow_created"})
        assert resp.json()["data"]["items"][0]["status"] == "retired"

    db = _db()
    try:
        assert db.query(AuditLog).filter(AuditLog.action.like("shared.event_contract.%")).count() >= 4
    finally:
        db.close()


def test_payload_validation():
    reset_db()
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json=_contract_body(),
            headers={"Idempotency-Key": "payload-contract"},
        )
        cid = resp.json()["data"]["id"]
        resp = client.post(
            f"/api/v1/shared/events/contracts/{cid}/actions/activate",
            json={"version": 1},
            headers={"Idempotency-Key": "payload-activate"},
        )
        assert resp.status_code == 200

    db = _db()
    try:
        # invalid payload
        try:
            emit_event(
                db,
                event_type="custom.demo.flow_created",
                producer="shared",
                aggregate_type="demo",
                aggregate_id="demo-1",
                payload={},
            )
        except DomainError as exc:
            assert exc.code == "SHARED_EVENT_PAYLOAD_INVALID"
            assert exc.http_status == 422
        else:
            raise AssertionError("expected payload invalid")
        db.rollback()
        assert db.query(OutboxEvent).filter(OutboxEvent.event_type == "custom.demo.flow_created").count() == 0

        ok_event = emit_event(
            db,
            event_type="custom.demo.flow_created",
            producer="shared",
            aggregate_type="demo",
            aggregate_id="demo-1",
            payload={"id": "1"},
        )
        db.commit()
        assert ok_event.status == "pending"

        # seeded contract accepts phase 03 payload shape
        ready = emit_event(
            db,
            event_type="shared.file.ready",
            producer="shared",
            aggregate_type="file",
            aggregate_id="file-1",
            payload={
                "file_id": "file-1",
                "store_id": None,
                "source_domain": "product",
                "purpose": "product_upload",
                "mime_type": "image/png",
                "size_bytes": 4,
                "sha256": "abc",
            },
        )
        db.commit()
        assert ready.event_type == "shared.file.ready"
        # unregistered event type not validated
        unregistered = emit_event(
            db,
            event_type="custom.demo.unregistered",
            producer="shared",
            aggregate_type="demo",
            aggregate_id="1",
            payload={"anything": True},
        )
        db.commit()
        assert unregistered.event_type == "custom.demo.unregistered"
        # direct call too
        validate_event_payload(db, "shared.store.status_changed", 1, {
            "store_id": "s", "code": "S01", "from": "active", "to": "disabled",
            "changed_by": "u", "changed_at": "2026-11-18T00:00:00Z",
        })
    finally:
        db.close()


def test_relay_success_failure_backoff_dead_and_retry_api():
    reset_db()
    t0 = utcnow() + timedelta(seconds=1)
    db = _db()
    try:
        ev = emit_event(
            db,
            event_type="custom.demo.relay_event",
            producer="shared",
            aggregate_type="demo",
            aggregate_id="1",
            payload={"x": 1},
        )
        event_id = ev.event_id
        db.commit()
    finally:
        db.close()

    captured: list[dict] = []
    state = {"fail": True}

    def publisher(envelope: dict):
        captured.append(envelope)
        if state["fail"]:
            state["fail"] = False
            raise RuntimeError("broker down")

    result = relay_pending_outbox(publisher=publisher, now=t0)
    assert result == {"fetched": 1, "published": 0, "failed": 1, "dead": 0}
    db = _db()
    try:
        ev = db.query(OutboxEvent).filter_by(event_id=event_id).one()
        assert ev.status == "failed" and ev.attempts == 1 and ev.last_error == "broker down"
        next_at = ev.next_attempt_at
        if next_at.tzinfo is None:
            next_at = next_at.replace(tzinfo=timezone.utc)
        assert next_at > t0
    finally:
        db.close()

    # same now does not pick again
    assert relay_pending_outbox(publisher=publisher, now=t0) == {
        "fetched": 0, "published": 0, "failed": 0, "dead": 0,
    }
    # after delay success
    result = relay_pending_outbox(publisher=publisher, now=t0 + timedelta(seconds=61))
    assert result == {"fetched": 1, "published": 1, "failed": 0, "dead": 0}
    assert len(captured) == 2
    assert set(captured[-1].keys()) >= {
        "event_id", "event_type", "occurred_at", "producer", "aggregate_type",
        "aggregate_id", "store_id", "version", "idempotency_key", "payload",
    }
    assert captured[-1]["event_type"] == "custom.demo.relay_event"
    db = _db()
    try:
        ev = db.query(OutboxEvent).filter_by(event_id=event_id).one()
        assert ev.status == "published" and ev.published_at is not None and ev.locked_by is None
    finally:
        db.close()

    # dead letter path + retry API
    db = _db()
    try:
        ev2 = emit_event(
            db,
            event_type="custom.demo.dead_event",
            producer="shared",
            aggregate_type="demo",
            aggregate_id="2",
            payload={"x": 2},
        )
        event_id2 = ev2.event_id
        db.commit()
    finally:
        db.close()

    def always_fail(envelope: dict):
        raise RuntimeError("still down")

    res = relay_pending_outbox(publisher=always_fail, now=t0, max_attempts=1)
    assert res["dead"] == 1 and res["fetched"] == 1
    db = _db()
    try:
        ev = db.query(OutboxEvent).filter_by(event_id=event_id2).one()
        assert ev.status == "dead"
        assert db.query(AuditLog).filter(AuditLog.action == "shared.outbox.dead_lettered").count() == 1
    finally:
        db.close()

    with TestClient(app) as client:
        resp = client.get("/api/v1/shared/events/outbox", params={"status": "dead"})
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["total"] == 1 and "payload" not in data["items"][0]
        resp = client.get("/api/v1/shared/events/outbox", params={"status": "dead", "include_payload": "true"})
        assert resp.json()["data"]["items"][0]["payload"] == {"x": 2}
        resp = client.get(f"/api/v1/shared/events/outbox/{event_id2}")
        assert resp.status_code == 200
        assert resp.json()["data"]["payload"] == {"x": 2}
        assert client.get("/api/v1/shared/events/outbox/missing").status_code == 404

        resp = client.post(
            f"/api/v1/shared/events/outbox/{event_id2}/actions/retry",
            json={"note": "人工重试"},
            headers={"Idempotency-Key": "retry-dead-1"},
        )
        assert resp.status_code == 200, resp.text
        retried = resp.json()["data"]
        assert retried["status"] == "pending" and retried["attempts"] == 0 and retried["last_error"] is None
        replay = client.post(
            f"/api/v1/shared/events/outbox/{event_id2}/actions/retry",
            json={"note": "人工重试"},
            headers={"Idempotency-Key": "retry-dead-1"},
        )
        assert replay.status_code == 200 and replay.headers.get("Idempotent-Replayed") == "true"
        resp = client.post(
            f"/api/v1/shared/events/outbox/{event_id2}/actions/retry",
            json={"note": "再试"},
            headers={"Idempotency-Key": "retry-dead-2"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_OUTBOX_INVALID_STATE"
        resp = client.get(
            "/api/v1/shared/events/outbox",
            headers={"X-Permissions": "product:read"},
        )
        assert resp.status_code == 403

    db = _db()
    try:
        assert db.query(AuditLog).filter(AuditLog.action == "shared.outbox.retry").count() == 1
        assert db.query(AuditLog).filter(AuditLog.action == "shared.event.outbox.view").count() == 1
    finally:
        db.close()


def test_inbox_consume_once_and_retry_and_api():
    reset_db()
    envelope = {
        "event_id": "evt_inbox_1",
        "event_type": "custom.demo.inbox_event",
        "store_id": None,
        "idempotency_key": "custom.demo.inbox_event:1:v1",
        "payload": {},
    }
    calls = {"count": 0}

    def handler(env: dict):
        calls["count"] += 1
        return {"ok": True}

    db = _db()
    try:
        assert consume_once(
            db, consumer_domain="platform", consumer="platform.demo", envelope=envelope, handler=handler
        ) == "processed"
        db.commit()
        assert consume_once(
            db, consumer_domain="platform", consumer="platform.demo", envelope=envelope, handler=handler
        ) == "duplicate"
        assert calls["count"] == 1
        # skipped existing
        env_skip = {**envelope, "event_id": "evt_inbox_skip"}
        db.add(InboxEvent(
            consumer_domain="platform", consumer="platform.demo", event_id="evt_inbox_skip",
            event_type="custom.demo.inbox_event", status="skipped", attempts=1,
        ))
        db.commit()
        assert consume_once(
            db, consumer_domain="platform", consumer="platform.demo", envelope=env_skip, handler=handler
        ) == "duplicate"

        # failure then retry
        env_fail = {**envelope, "event_id": "evt_inbox_fail"}
        def failing(env: dict):
            calls["count"] += 1
            raise RuntimeError("boom")
        try:
            consume_once(
                db, consumer_domain="platform", consumer="platform.demo", envelope=env_fail, handler=failing
            )
        except RuntimeError:
            db.commit()
        else:
            raise AssertionError("expected handler exception")
        row = db.query(InboxEvent).filter_by(consumer="platform.demo", event_id="evt_inbox_fail").one()
        assert row.status == "failed" and row.last_error == "boom" and row.attempts == 1
        assert consume_once(
            db, consumer_domain="platform", consumer="platform.demo", envelope=env_fail, handler=handler
        ) == "processed"
        db.commit()
        row = db.query(InboxEvent).filter_by(consumer="platform.demo", event_id="evt_inbox_fail").one()
        assert row.status == "processed" and row.attempts == 2
        assert calls["count"] == 3

        # dead -> skipped; mark_inbox_dead
        dead_row = InboxEvent(
            consumer_domain="platform", consumer="platform.demo", event_id="evt_inbox_dead",
            event_type="custom.demo.inbox_event", status="dead", attempts=3,
        )
        db.add(dead_row)
        db.commit()
        db.refresh(dead_row)
        env_dead = {**envelope, "event_id": "evt_inbox_dead"}
        assert consume_once(
            db, consumer_domain="platform", consumer="platform.demo", envelope=env_dead, handler=handler
        ) == "skipped"
        row2 = mark_inbox_dead(db, row.id, error="manual")
        db.commit()
        assert row2.status == "dead" and row2.last_error == "manual"
        try:
            mark_inbox_dead(db, "missing")
        except DomainError as exc:
            assert exc.code == "SHARED_INBOX_ENTRY_NOT_FOUND"
        else:
            raise AssertionError("expected not found")
        try:
            consume_once(
                db, consumer_domain="platform", consumer="platform.demo", envelope={"event_type": "x"}, handler=handler
            )
        except DomainError as exc:
            assert exc.code == "VALIDATION_ERROR"
        else:
            raise AssertionError("expected validation error")
        inbox_id = row.id
        db.commit()
    finally:
        db.close()

    with TestClient(app) as client:
        resp = client.get("/api/v1/shared/events/inbox")
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["total"] >= 4
        resp = client.get("/api/v1/shared/events/inbox", params={"status": "processed"})
        assert resp.status_code == 200
        assert all(i["status"] == "processed" for i in resp.json()["data"]["items"])
        resp = client.get(f"/api/v1/shared/events/inbox/{inbox_id}")
        assert resp.status_code == 200
        assert resp.json()["data"]["status"] == "dead"
        assert client.get("/api/v1/shared/events/inbox/999999").status_code == 404
        resp = client.get("/api/v1/shared/events/inbox", headers={"X-Permissions": "product:read"})
        assert resp.status_code == 403


def test_celery_task_registration_and_eager_run():
    from app.workers.celery_app import celery_app
    from app.workers.tasks import relay_shared_outbox

    assert "shared.outbox.relay" in celery_app.tasks
    assert celery_app.conf.task_routes["shared.outbox.relay"]["queue"] == "shared.events"
    reset_db()
    result = relay_shared_outbox(limit=10)
    assert result == {"fetched": 0, "published": 0, "failed": 0, "dead": 0}
