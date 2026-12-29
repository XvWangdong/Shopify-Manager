from __future__ import annotations

import hashlib

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import SessionLocal, reset_db
from app.main import app
from app.shared.adapters.storage import get_storage
from app.shared.models import FileObject, OutboxEvent
from app.shared.services.inbox import consume_once
from app.shared.services.outbox import emit_event
from app.shared.workers.relay import relay_pending_outbox


def _db() -> Session:
    return SessionLocal()


def _create_store(client: TestClient, code: str = "S01", key: str | None = None) -> dict:
    resp = client.post(
        "/api/v1/shared/stores",
        json={"code": code, "name": f"{code} 站", "timezone": "UTC", "currency": "USD"},
        headers={"Idempotency-Key": key or f"store-{code}"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


def test_acceptance_main_journey():
    reset_db()
    with TestClient(app) as client:
        # store create + idempotent replay
        resp = client.post(
            "/api/v1/shared/stores",
            json={"code": "S01", "name": "S01 站", "timezone": "UTC", "currency": "USD"},
            headers={"Idempotency-Key": "acc-store-s01"},
        )
        assert resp.status_code == 201
        store = resp.json()["data"]
        replay = client.post(
            "/api/v1/shared/stores",
            json={"code": "S01", "name": "S01 站", "timezone": "UTC", "currency": "USD"},
            headers={"Idempotency-Key": "acc-store-s01"},
        )
        assert replay.status_code == 201 and replay.headers.get("Idempotent-Replayed") == "true"
        assert replay.json()["data"]["id"] == store["id"]

        # bootstrap
        resp = client.get("/api/v1/shared/bootstrap")
        assert resp.status_code == 200
        boot = resp.json()["data"]
        assert boot["selected_store_id"] == store["id"]
        assert boot["stores"][0]["code"] == "S01"
        assert any(i["code"] == "USD" for i in boot["dictionaries"]["currency"])

        # dictionary item + etag change
        before = client.get("/api/v1/shared/dictionaries/currency/items")
        etag_before = before.headers["ETag"]
        assert client.get(
            "/api/v1/shared/dictionaries/currency/items", headers={"If-None-Match": etag_before}
        ).status_code == 304
        resp = client.post(
            "/api/v1/shared/dictionaries/currency/items",
            json={"code": "SGD", "label": "新加坡元", "sort": 9},
            headers={"Idempotency-Key": "acc-dict-sgd"},
        )
        assert resp.status_code == 201
        after = client.get("/api/v1/shared/dictionaries/currency/items")
        assert after.headers["ETag"] != etag_before
        assert "SGD" in [i["code"] for i in after.json()["data"]["items"]]

        # file upload with reference -> complete -> scan -> download
        content = b"ACCEPTANCEPNG"
        ref = {"domain": "product", "entity_type": "spu", "entity_id": "spu-acc", "role": "main_image"}
        resp = client.post(
            "/api/v1/shared/files/presign",
            json={
                "filename": "main.png",
                "mime_type": "image/png",
                "size_bytes": len(content),
                "purpose": "product_upload",
                "store_id": store["id"],
                "ref": ref,
            },
            headers={"Idempotency-Key": "acc-presign"},
        )
        assert resp.status_code == 200, resp.text
        file_id = resp.json()["data"]["file_id"]
        db = _db()
        try:
            file_obj = db.get(FileObject, file_id)
            assert file_obj is not None
            get_storage().put_bytes(file_obj.object_key, content, mime_type="image/png")
        finally:
            db.close()
        resp = client.post(
            "/api/v1/shared/files/complete",
            json={"file_id": file_id, "sha256": hashlib.sha256(content).hexdigest()},
            headers={"Idempotency-Key": "acc-complete"},
        )
        assert resp.status_code == 200, resp.text
        resp = client.post(
            f"/api/v1/shared/internal/files/{file_id}/scan-result",
            json={"scan_status": "passed", "scanner": "acceptance"},
            headers={"X-Service-Name": "scanner"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["data"]["status"] == "available"
        resp = client.get(f"/api/v1/shared/files/{file_id}", params={"download": "true"})
        assert resp.status_code == 200
        assert resp.json()["data"]["download"]["url"].startswith("local://")

        # code reserve
        resp = client.post(
            "/api/v1/shared/internal/codes/reserve",
            json={"domain": "product", "code_type": "spu"},
            headers={"X-Service-Name": "product"},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["items"][0]["formatted"] == "SPU-1001"

        # store disable -> outbox event
        resp = client.post(
            f"/api/v1/shared/stores/{store['id']}/actions/disable",
            json={"version": 1, "reason": "acceptance"},
            headers={"Idempotency-Key": "acc-disable"},
        )
        assert resp.status_code == 200

        # contract + custom event + active validation
        resp = client.post(
            "/api/v1/shared/events/contracts",
            json={
                "event_type": "custom.demo.acceptance_done",
                "producer": "shared",
                "aggregate_type": "demo",
                "payload_schema": {"type": "object", "required": ["id"], "properties": {"id": {"type": "string"}}},
                "owner": "Acceptance",
            },
            headers={"Idempotency-Key": "acc-contract"},
        )
        assert resp.status_code == 201
        contract_id = resp.json()["data"]["id"]
        resp = client.post(
            f"/api/v1/shared/events/contracts/{contract_id}/actions/activate",
            json={"version": 1},
            headers={"Idempotency-Key": "acc-contract-activate"},
        )
        assert resp.status_code == 200
        db = _db()
        try:
            emit_event(
                db,
                event_type="custom.demo.acceptance_done",
                producer="shared",
                aggregate_type="demo",
                aggregate_id="demo-1",
                payload={"id": "1"},
            )
            db.commit()
        finally:
            db.close()

        # audit log query
        resp = client.get("/api/v1/shared/audit-logs", params={"action": "shared.store.create"})
        assert resp.status_code == 200
        assert resp.json()["data"]["total"] >= 1
        resp = client.get("/api/v1/shared/audit-logs", params={"action": "shared.file.download"})
        assert resp.status_code == 200
        assert resp.json()["data"]["total"] >= 1

        # relay pending events
        captured: list[dict] = []
        relay_pending_outbox(publisher=lambda env: captured.append(env))
        assert len(captured) >= 4
        assert {env["event_type"] for env in captured} >= {
            "shared.store.status_changed",
            "shared.dictionary.updated",
            "shared.file.ready",
            "custom.demo.acceptance_done",
        }
        resp = client.get("/api/v1/shared/events/outbox", params={"status": "published"})
        assert resp.status_code == 200
        assert resp.json()["data"]["total"] >= 4

        # inbox consume_once + API
        envelope = next(
            env for env in captured if env["event_type"] == "custom.demo.acceptance_done"
        )
        calls = {"n": 0}

        def handler(_env: dict):
            calls["n"] += 1

        db = _db()
        try:
            assert consume_once(
                db, consumer_domain="platform", consumer="platform.acceptance", envelope=envelope, handler=handler
            ) == "processed"
            db.commit()
            assert consume_once(
                db, consumer_domain="platform", consumer="platform.acceptance", envelope=envelope, handler=handler
            ) == "duplicate"
        finally:
            db.close()
        assert calls["n"] == 1
        resp = client.get("/api/v1/shared/events/inbox", params={"status": "processed"})
        assert resp.status_code == 200
        assert resp.json()["data"]["total"] >= 1


def test_acceptance_permissions_and_isolation():
    reset_db()
    with TestClient(app) as client:
        s1 = _create_store(client, "S01", "acc-perm-s01")
        s2 = _create_store(client, "S02", "acc-perm-s02")
        restricted = {"X-Permissions": "product:read"}
        assert client.post(
            "/api/v1/shared/stores",
            json={"code": "S03", "name": "S03", "timezone": "UTC", "currency": "USD"},
            headers={**restricted, "Idempotency-Key": "acc-perm-store"},
        ).status_code == 403
        assert client.post(
            "/api/v1/shared/dictionaries",
            json={"code": "acc_denied", "name": "x"},
            headers={**restricted, "Idempotency-Key": "acc-perm-dict"},
        ).status_code == 403
        assert client.get("/api/v1/shared/audit-logs", headers=restricted).status_code == 403
        assert client.get("/api/v1/shared/events/outbox", headers=restricted).status_code == 403

        scoped = {"X-Site-Ids": s2["id"]}
        resp = client.get("/api/v1/shared/stores", headers=scoped)
        assert [s["code"] for s in resp.json()["data"]["items"]] == ["S02"]
        assert client.get(f"/api/v1/shared/stores/{s1['id']}", headers=scoped).status_code == 403
        assert client.get(
            "/api/v1/shared/bootstrap", params={"store_id": s1["id"]}, headers=scoped
        ).status_code == 403
        assert client.post(
            "/api/v1/shared/internal/codes/reserve",
            json={"domain": "product", "code_type": "spu"},
        ).status_code == 401


def test_acceptance_legacy_aliases_and_openapi():
    reset_db()
    with TestClient(app) as client:
        store = _create_store(client, "S01", "acc-alias-store")
        resp = client.get("/api/v1/platform/stores")
        assert resp.status_code == 200
        assert resp.headers.get("Deprecation") == "true"
        assert "/api/v1/shared" in resp.headers.get("Link", "")
        assert [s["code"] for s in resp.json()["data"]["items"]] == ["S01"]

        resp = client.get("/api/v1/platform/audit-logs")
        assert resp.status_code == 200
        assert resp.headers.get("Deprecation") == "true"

        resp = client.post(
            "/api/v1/platform/files/presign",
            json={
                "filename": "main.png",
                "mime_type": "image/png",
                "size_bytes": 4,
                "purpose": "product_upload",
                "store_id": store["id"],
            },
            headers={"Idempotency-Key": "acc-alias-presign"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.headers.get("Deprecation") == "true"

        openapi = client.get("/openapi.json").json()
        paths = openapi.get("paths", {})
        assert "/api/v1/platform/files/presign" not in paths
        assert "/api/v1/platform/stores" not in paths
        assert "/api/v1/platform/audit-logs" not in paths
        assert "/api/v1/shared/stores" in paths
        assert client.get("/healthz").status_code == 200


def test_acceptance_envelope_and_error_shape():
    reset_db()
    with TestClient(app) as client:
        resp = client.get("/api/v1/shared/bootstrap", headers={"X-Request-Id": "req-acceptance"})
        assert resp.status_code == 200
        assert resp.headers.get("X-Request-Id") == "req-acceptance"
        body = resp.json()
        assert body["code"] == "OK"
        assert body["request_id"] == "req-acceptance"
        assert body["trace_id"]
        store = _create_store(client, "S01", "acc-env-s01")
        resp = client.post(
            "/api/v1/shared/stores",
            json={"code": "S01", "name": "dup", "timezone": "UTC", "currency": "USD"},
            headers={"Idempotency-Key": "acc-env-dup"},
        )
        assert resp.status_code == 409
        err = resp.json()
        assert err["code"] == "SHARED_STORE_CODE_DUPLICATE"
        assert err["request_id"] and err["trace_id"]
        resp = client.post(
            "/api/v1/shared/files/presign",
            json={
                "filename": "x.exe",
                "mime_type": "application/x-msdownload",
                "size_bytes": 4,
                "purpose": "product_upload",
                "store_id": store["id"],
            },
            headers={"Idempotency-Key": "acc-env-bad-mime"},
        )
        assert resp.status_code == 415
        assert resp.json()["code"] == "SHARED_FILE_TYPE_NOT_ALLOWED"
