from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import SessionLocal, reset_db
from app.main import app
from app.shared.models import AuditLog, OutboxEvent


def _store_payload(code: str = "S01", name: str = "S01 美国站", **extra) -> dict:
    payload = {
        "code": code,
        "name": name,
        "timezone": "America/Los_Angeles",
        "currency": "USD",
    }
    payload.update(extra)
    return payload


def _create_store(client: TestClient, code: str = "S01", name: str = "S01 美国站", key: str | None = None, **extra):
    headers = {"Idempotency-Key": key or f"create-{code}"}
    return client.post("/api/v1/shared/stores", json=_store_payload(code, name, **extra), headers=headers)


def test_bootstrap_and_site_scope():
    reset_db()
    with TestClient(app) as client:
        s1 = _create_store(client, "S01", "S01 美国站").json()["data"]
        s2 = _create_store(client, "S02", "S02 欧洲站", timezone="Europe/Berlin", currency="EUR").json()["data"]
        s3 = _create_store(client, "S03", "S03 英国站", timezone="Europe/London", currency="GBP").json()["data"]
        resp = client.post(
            f"/api/v1/shared/stores/{s3['id']}/actions/disable",
            json={"version": 1, "reason": "测试"},
            headers={"Idempotency-Key": "disable-s03"},
        )
        assert resp.status_code == 200

        resp = client.get("/api/v1/shared/bootstrap")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert [s["code"] for s in data["stores"]] == ["S01", "S02"]
        assert data["selected_store_id"] == s1["id"]
        assert "USD" in [i["code"] for i in data["dictionaries"]["currency"]]
        assert set(data["stores"][0].keys()) == {"id", "code", "name", "timezone", "currency", "status"}

        resp = client.get("/api/v1/shared/bootstrap", params={"store_id": s2["id"], "dictionary_types": "currency,unknown"})
        assert resp.status_code == 200
        assert resp.json()["data"]["selected_store_id"] == s2["id"]
        assert list(resp.json()["data"]["dictionaries"]) == ["currency"]

        resp = client.get("/api/v1/shared/bootstrap", params={"store_id": "missing"})
        assert resp.status_code == 404

        restricted = {"X-Site-Ids": s2["id"]}
        resp = client.get("/api/v1/shared/stores", headers=restricted)
        assert [s["code"] for s in resp.json()["data"]["items"]] == ["S02"]
        resp = client.get(f"/api/v1/shared/stores/{s1['id']}", headers=restricted)
        assert resp.status_code == 403
        assert resp.json()["code"] == "SITE_SCOPE_DENIED"
        resp = client.get("/api/v1/shared/bootstrap", params={"store_id": s1["id"]}, headers=restricted)
        assert resp.status_code == 403
        resp = client.get("/api/v1/shared/bootstrap", headers=restricted)
        assert [s["code"] for s in resp.json()["data"]["stores"]] == ["S02"]


def test_stores_crud_actions_events_idempotency():
    reset_db()
    with TestClient(app) as client:
        # missing idempotency key
        resp = client.post("/api/v1/shared/stores", json=_store_payload())
        assert resp.status_code == 400
        assert resp.json()["code"] == "VALIDATION_ERROR"

        resp = _create_store(client, "S01", key="k-create-s01")
        assert resp.status_code == 201
        store = resp.json()["data"]
        assert store["status"] == "active" and store["version"] == 1

        # replay same key/body
        resp2 = _create_store(client, "S01", key="k-create-s01")
        assert resp2.status_code == 201
        assert resp2.headers.get("Idempotent-Replayed") == "true"
        assert resp2.json()["data"]["id"] == store["id"]

        # duplicate code/domain
        resp = _create_store(client, "S01", key="k-dup-code")
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_STORE_CODE_DUPLICATE"
        resp = _create_store(client, "S09", key="k-dup-domain", primary_domain="dup.example.com")
        assert resp.status_code == 201
        resp = _create_store(client, "S10", key="k-dup-domain2", primary_domain="dup.example.com")
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_STORE_DOMAIN_DUPLICATE"

        # patch: optimistic lock and immutable code
        resp = client.patch(
            f"/api/v1/shared/stores/{store['id']}",
            json={"name": "S01 新名字", "version": 1},
            headers={"Idempotency-Key": "k-patch-1"},
        )
        assert resp.status_code == 200
        updated = resp.json()["data"]
        assert updated["name"] == "S01 新名字" and updated["version"] == 2
        resp = client.patch(
            f"/api/v1/shared/stores/{store['id']}",
            json={"name": "旧版本", "version": 1},
            headers={"Idempotency-Key": "k-patch-old"},
        )
        assert resp.status_code == 409 and resp.json()["code"] == "VERSION_CONFLICT"
        resp = client.patch(
            f"/api/v1/shared/stores/{store['id']}",
            json={"code": "S99", "version": 2},
            headers={"Idempotency-Key": "k-patch-code"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_STORE_CODE_IMMUTABLE"

        # status transitions
        resp = client.post(
            f"/api/v1/shared/stores/{store['id']}/actions/archive",
            json={"version": 2},
            headers={"Idempotency-Key": "k-archive-active"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_STORE_INVALID_STATE"
        resp = client.post(
            f"/api/v1/shared/stores/{store['id']}/actions/disable",
            json={"version": 2, "reason": "暂停"},
            headers={"Idempotency-Key": "k-disable"},
        )
        assert resp.status_code == 200 and resp.json()["data"]["status"] == "disabled"
        v = resp.json()["data"]["version"]
        resp = client.post(
            f"/api/v1/shared/stores/{store['id']}/actions/enable",
            json={"version": v},
            headers={"Idempotency-Key": "k-enable"},
        )
        assert resp.status_code == 200 and resp.json()["data"]["status"] == "active"
        v = resp.json()["data"]["version"]
        resp = client.post(
            f"/api/v1/shared/stores/{store['id']}/actions/disable",
            json={"version": v, "reason": "再停"},
            headers={"Idempotency-Key": "k-disable-2"},
        )
        assert resp.status_code == 200
        v = resp.json()["data"]["version"]
        resp = client.post(
            f"/api/v1/shared/stores/{store['id']}/actions/archive",
            json={"version": v},
            headers={"Idempotency-Key": "k-archive"},
        )
        assert resp.status_code == 200 and resp.json()["data"]["status"] == "archived"
        v = resp.json()["data"]["version"]
        resp = client.post(
            f"/api/v1/shared/stores/{store['id']}/actions/enable",
            json={"version": v},
            headers={"Idempotency-Key": "k-enable-archived"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_STORE_INVALID_STATE"

    db = _db()
    try:
        aud = db.query(AuditLog).filter(AuditLog.action == "shared.store.create").all()
        assert len(aud) == 2  # S01 + S09
        upd = db.query(AuditLog).filter(AuditLog.action == "shared.store.update").all()
        assert len(upd) == 1
        status_aud = db.query(AuditLog).filter(AuditLog.action == "shared.store.status_changed").all()
        assert len(status_aud) >= 4
        events = db.query(OutboxEvent).filter(OutboxEvent.event_type == "shared.store.status_changed").all()
        assert len(events) >= 4
        ev = events[0]
        assert ev.status == "pending"
        assert set(ev.payload.keys()) == {"store_id", "code", "from", "to", "changed_by", "changed_at"}
    finally:
        db.close()


def test_dictionaries_crud_etag_events():
    reset_db()
    with TestClient(app) as client:
        resp = client.get("/api/v1/shared/dictionaries")
        assert resp.status_code == 200
        items = resp.json()["data"]["items"]
        assert len(items) == 6
        assert all("item_count" in t for t in items)

        resp = client.get("/api/v1/shared/dictionaries/currency/items")
        assert resp.status_code == 200
        etag = resp.headers["ETag"]
        data = resp.json()["data"]
        assert data["type"]["code"] == "currency"
        assert "USD" in [i["code"] for i in data["items"]]
        revision_before = data["type"]["revision"]
        resp304 = client.get("/api/v1/shared/dictionaries/currency/items", headers={"If-None-Match": etag})
        assert resp304.status_code == 304
        assert resp304.content in (b"", None)

        # create custom type
        resp = client.post(
            "/api/v1/shared/dictionaries",
            json={"code": "return_reason", "name": "退货原因", "description": "测试"},
            headers={"Idempotency-Key": "dict-type-1"},
        )
        assert resp.status_code == 201
        assert resp.json()["data"]["code"] == "return_reason"
        resp = client.post(
            "/api/v1/shared/dictionaries",
            json={"code": "return_reason", "name": "重复"},
            headers={"Idempotency-Key": "dict-type-dup"},
        )
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_DICTIONARY_DUPLICATE"

        # create item
        resp = client.post(
            "/api/v1/shared/dictionaries/return_reason/items",
            json={"code": "damaged", "label": "破损", "sort": 1},
            headers={"Idempotency-Key": "dict-item-1"},
        )
        assert resp.status_code == 201
        item = resp.json()["data"]
        assert item["code"] == "damaged"
        resp = client.post(
            "/api/v1/shared/dictionaries/return_reason/items",
            json={"code": "damaged", "label": "重复"},
            headers={"Idempotency-Key": "dict-item-dup"},
        )
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_DICTIONARY_ITEM_DUPLICATE"
        resp = client.post(
            "/api/v1/shared/dictionaries/unknown/items",
            json={"code": "x", "label": "x"},
            headers={"Idempotency-Key": "dict-item-unknown"},
        )
        assert resp.status_code == 404 and resp.json()["code"] == "SHARED_DICTIONARY_NOT_FOUND"

        # patch item + ETag change + immutability/optimistic lock
        resp = client.get("/api/v1/shared/dictionaries/currency/items")
        usd = next(i for i in resp.json()["data"]["items"] if i["code"] == "USD")
        resp = client.patch(
            f"/api/v1/shared/dictionaries/currency/items/{usd['id']}",
            json={"label": "美元（测试）", "version": usd["version"]},
            headers={"Idempotency-Key": "dict-item-patch-usd"},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["label"] == "美元（测试）"
        resp_after = client.get("/api/v1/shared/dictionaries/currency/items")
        assert resp_after.headers["ETag"] != etag
        assert resp_after.json()["data"]["type"]["revision"] != revision_before
        resp = client.patch(
            f"/api/v1/shared/dictionaries/currency/items/{usd['id']}",
            json={"label": "改旧版", "version": usd["version"]},
            headers={"Idempotency-Key": "dict-item-patch-old"},
        )
        assert resp.status_code == 409 and resp.json()["code"] == "VERSION_CONFLICT"
        updated_label = resp_after.json()["data"]["items"]
        usd_new = next(i for i in updated_label if i["code"] == "USD")
        resp = client.patch(
            f"/api/v1/shared/dictionaries/currency/items/{usd['id']}",
            json={"code": "USX", "version": usd_new["version"]},
            headers={"Idempotency-Key": "dict-item-patch-code"},
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SHARED_DICTIONARY_ITEM_IMMUTABLE"

        # disabled item filter/admin all
        resp = client.post(
            "/api/v1/shared/dictionaries/return_reason/items",
            json={"code": "other", "label": "其他", "status": "disabled"},
            headers={"Idempotency-Key": "dict-item-2"},
        )
        assert resp.status_code == 201
        resp = client.get("/api/v1/shared/dictionaries/return_reason/items", params={"status": "active"})
        codes = [i["code"] for i in resp.json()["data"]["items"]]
        assert "damaged" in codes and "other" not in codes
        resp = client.get("/api/v1/shared/dictionaries/return_reason/items", params={"status": "all", "q": "dam"})
        assert [i["code"] for i in resp.json()["data"]["items"]] == ["damaged"]

    db = _db()
    try:
        events = db.query(OutboxEvent).filter(OutboxEvent.event_type == "shared.dictionary.updated").all()
        assert len(events) >= 4
        for ev in events:
            assert ev.status == "pending"
            assert set(ev.payload.keys()) == {"type_code", "revision", "action", "item_id", "updated_at"}
            assert ev.payload["action"] in {"type_created", "item_created", "item_updated"}
        aud = db.query(AuditLog).filter(AuditLog.action.like("shared.dictionary.%")).all()
        assert len(aud) >= 4
    finally:
        db.close()


def test_shared_permissions_denied_audit():
    reset_db()
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/shared/stores",
            json=_store_payload(),
            headers={"X-Permissions": "product:read", "Idempotency-Key": "restricted-post"},
        )
        assert resp.status_code == 403 and resp.json()["code"] == "FORBIDDEN"
        resp = client.post(
            "/api/v1/shared/dictionaries",
            json={"code": "x_type", "name": "x"},
            headers={"X-Permissions": "product:read", "Idempotency-Key": "restricted-dict"},
        )
        assert resp.status_code == 403
        # non-admin cannot see disabled via status=all; only active
        resp = client.get(
            "/api/v1/shared/dictionaries",
            params={"status": "all"},
            headers={"X-Permissions": "product:read"},
        )
        assert resp.status_code == 200
        assert all(t["status"] == "active" for t in resp.json()["data"]["items"])
    db = _db()
    try:
        denied = db.query(AuditLog).filter(AuditLog.action == "shared.access.denied").all()
        assert len(denied) >= 2
    finally:
        db.close()


def _db() -> Session:
    return SessionLocal()
