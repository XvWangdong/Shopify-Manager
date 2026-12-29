from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import SessionLocal, reset_db
from app.main import app
from app.shared.adapters.storage import LocalStorageBackend, get_storage
from app.shared.models import AuditLog, FileLink, FileObject, OutboxEvent


def _db() -> Session:
    return SessionLocal()


def _create_store(client: TestClient, code: str = "S01") -> str:
    resp = client.post(
        "/api/v1/shared/stores",
        json={"code": code, "name": f"{code} 站", "timezone": "UTC", "currency": "USD"},
        headers={"Idempotency-Key": f"store-{code}"},
    )
    assert resp.status_code == 201
    return resp.json()["data"]["id"]


def _presign(
    client: TestClient,
    store_id: str | None,
    *,
    key: str,
    filename: str = "main.png",
    mime_type: str = "image/png",
    size_bytes: int = 4,
    purpose: str = "product_upload",
    is_shared: bool = False,
    ref: dict | None = None,
    headers: dict | None = None,
):
    payload = {
        "filename": filename,
        "mime_type": mime_type,
        "size_bytes": size_bytes,
        "purpose": purpose,
        "store_id": store_id,
        "is_shared": is_shared,
    }
    if ref is not None:
        payload["ref"] = ref
    h = {"Idempotency-Key": key}
    if headers:
        h.update(headers)
    return client.post("/api/v1/shared/files/presign", json=payload, headers=h)


def _put_temp(file_id: str, content: bytes, mime_type: str = "image/png") -> str:
    db = _db()
    try:
        file_obj = db.get(FileObject, file_id)
        assert file_obj is not None
        get_storage().put_bytes(file_obj.object_key, content, mime_type=mime_type)
        return file_obj.object_key
    finally:
        db.close()


def _complete(client: TestClient, file_id: str, *, key: str, sha256: str | None = None, headers: dict | None = None):
    h = {"Idempotency-Key": key}
    if headers:
        h.update(headers)
    body = {"file_id": file_id}
    if sha256 is not None:
        body["sha256"] = sha256
    return client.post("/api/v1/shared/files/complete", json=body, headers=h)


def _scan(client: TestClient, file_id: str, status: str, *, service: str = "scanner", extra: dict | None = None):
    body = {"scan_status": status}
    if extra:
        body.update(extra)
    return client.post(
        f"/api/v1/shared/internal/files/{file_id}/scan-result",
        json=body,
        headers={"X-Service-Name": service},
    )


def _upload_ready(client: TestClient, store_id: str, *, tag: str, content: bytes = b"PNGDATA", ref: dict | None = None):
    resp = _presign(
        client,
        store_id,
        key=f"presign-{tag}",
        size_bytes=len(content),
        ref=ref,
    )
    assert resp.status_code == 200, resp.text
    file_id = resp.json()["data"]["file_id"]
    _put_temp(file_id, content)
    resp = _complete(client, file_id, key=f"complete-{tag}")
    assert resp.status_code == 200, resp.text
    assert _scan(client, file_id, "passed").status_code == 200
    return file_id


def test_storage_adapter():
    backend = LocalStorageBackend(Path(__import__("tempfile").mkdtemp()), bucket="test-bucket")
    assert backend.provider_name == "local"
    p = backend.presign_put("a/b.txt", mime_type="text/plain", max_bytes=10, expires_in=60)
    assert p["method"] == "PUT" and p["max_bytes"] == 10 and p["headers"]["Content-Type"] == "text/plain"
    meta = backend.put_bytes("a/b.txt", b"hello", mime_type="text/plain")
    assert meta.size_bytes == 5 and meta.sha256 == hashlib.sha256(b"hello").hexdigest()
    assert backend.head("a/b.txt").mime_type == "text/plain"
    backend.move("a/b.txt", "c/d.txt")
    with pytest.raises(FileNotFoundError):
        backend.head("a/b.txt")
    assert backend.head("c/d.txt").size_bytes == 5
    signed = backend.presign_get("c/d.txt", expires_in=30)
    assert signed["url"].startswith("local://test-bucket/") and signed["expires_at"]
    backend.delete("c/d.txt")
    with pytest.raises(FileNotFoundError):
        backend.head("c/d.txt")
    with pytest.raises(ValueError):
        backend.put_bytes("../escape.txt", b"x", mime_type="text/plain")


def test_presign_complete_validation_and_idempotency():
    reset_db()
    with TestClient(app) as client:
        store_id = _create_store(client)
        content = b"PNGDATA"
        ref = {"domain": "product", "entity_type": "spu", "entity_id": "spu-1001", "role": "main_image"}
        resp = _presign(client, store_id, key="presign-1", size_bytes=len(content), ref=ref)
        assert resp.status_code == 200, resp.text
        data = resp.json()["data"]
        file_id = data["file_id"]
        assert data["method"] == "PUT" and data["expires_in"] == 900 and data["headers"]["Content-Type"] == "image/png"
        assert data["max_bytes"] == len(content)

        # replay same idempotency key
        replay = _presign(client, store_id, key="presign-1", size_bytes=len(content), ref=ref)
        assert replay.status_code == 200
        assert replay.headers.get("Idempotent-Replayed") == "true"
        assert replay.json()["data"]["file_id"] == file_id

        db = _db()
        try:
            assert db.query(FileObject).count() == 1
            file_obj = db.get(FileObject, file_id)
            assert file_obj.status == "pending_upload" and file_obj.source_domain == "product"
            assert db.query(FileLink).filter_by(file_id=file_id).count() == 1
            temp_key = file_obj.object_key
        finally:
            db.close()

        # missing idempotency key
        resp = client.post(
            "/api/v1/shared/files/presign",
            json={"filename": "a.png", "mime_type": "image/png", "size_bytes": 1, "purpose": "product_upload", "store_id": store_id},
        )
        assert resp.status_code == 400
        # validation errors
        assert _presign(client, store_id, key="bad-purpose", purpose="nope").status_code == 400
        assert _presign(client, store_id, key="bad-mime", mime_type="application/x-msdownload").status_code == 415
        assert _presign(client, store_id, key="too-large", size_bytes=30 * 1024 * 1024).status_code == 413
        assert _presign(client, None, key="missing-store").status_code == 400
        # shared upload requires platform:admin
        resp = _presign(
            client,
            None,
            key="shared-nonadmin",
            is_shared=True,
            headers={"X-Permissions": "platform:file"},
        )
        assert resp.status_code == 403
        # ref write permission required
        resp = _presign(
            client,
            store_id,
            key="no-domain-write",
            ref=ref,
            headers={"X-Permissions": "platform:file"},
        )
        assert resp.status_code == 403
        # site scope denied
        resp = _presign(
            client,
            store_id,
            key="scope-denied",
            headers={"X-Permissions": "platform:file", "X-Site-Ids": "other-site"},
        )
        assert resp.status_code == 403 and resp.json()["code"] == "SITE_SCOPE_DENIED"

        # complete success
        get_storage().put_bytes(temp_key, content, mime_type="image/png")
        resp = _complete(client, file_id, key="complete-1", sha256=hashlib.sha256(content).hexdigest())
        assert resp.status_code == 200, resp.text
        completed = resp.json()["data"]
        assert completed["status"] == "pending_scan"
        assert completed["sha256"] == hashlib.sha256(content).hexdigest()
        db = _db()
        try:
            file_obj = db.get(FileObject, file_id)
            assert file_obj.object_key != temp_key
            assert file_obj.object_key.startswith("product_upload/product/")
            assert file_obj.version == 2
        finally:
            db.close()
        # complete again -> invalid state
        resp = _complete(client, file_id, key="complete-2")
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_FILE_STATE_INVALID"

        # more presign -> complete validation failures
        mismatches = [
            (b"OTHERLEN", "image/png", None, 413),  # size mismatch
            (content, "image/jpeg", None, 415),  # mime mismatch
            (content, "image/png", "0" * 64, 409),  # sha mismatch
        ]
        for idx, (body, mime, sha, expected) in enumerate(mismatches):
            r = _presign(client, store_id, key=f"pm-{idx}", size_bytes=len(content))
            fid = r.json()["data"]["file_id"]
            db = _db()
            try:
                tk = db.get(FileObject, fid).object_key
            finally:
                db.close()
            if idx != 2:
                get_storage().put_bytes(tk, body, mime_type=mime)
            else:
                get_storage().put_bytes(tk, body, mime_type=mime)
            resp = _complete(client, fid, key=f"cm-{idx}", sha256=sha)
            assert resp.status_code == expected, (idx, resp.status_code, resp.text)
        # missing object
        r = _presign(client, store_id, key="pm-missing", size_bytes=len(content))
        fid = r.json()["data"]["file_id"]
        resp = _complete(client, fid, key="cm-missing")
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_FILE_STATE_INVALID"


def test_multipart_upload_and_scan_download_events():
    reset_db()
    with TestClient(app) as client:
        store_id = _create_store(client)
        content = b"\x89PNG\r\n\x1a\n" + b"data"
        # form idempotency_key fallback
        resp = client.post(
            "/api/v1/shared/files",
            files={"file": ("small.png", content, "image/png")},
            data={"purpose": "product_upload", "store_id": store_id, "idempotency_key": "multi-1"},
        )
        assert resp.status_code == 201, resp.text
        data = resp.json()["data"]
        assert data["status"] == "pending_scan"
        assert data["sha256"] == hashlib.sha256(content).hexdigest()
        assert data["source_domain"] == "shared"
        fid = data["id"]

        # missing key 400
        resp = client.post(
            "/api/v1/shared/files",
            files={"file": ("small.png", content, "image/png")},
            data={"purpose": "product_upload", "store_id": store_id},
        )
        assert resp.status_code == 400

        # scan auth / success
        resp = client.post(
            f"/api/v1/shared/internal/files/{fid}/scan-result",
            json={"scan_status": "passed"},
        )
        assert resp.status_code == 401
        resp = _scan(client, fid, "passed", extra={"scan_result": {"engine": "test"}, "scanner": "scanner-1"})
        assert resp.status_code == 200, resp.text
        assert resp.json()["data"]["status"] == "available"

        # download metadata / URL
        resp = client.get(f"/api/v1/shared/files/{fid}", params={"download": "true"})
        assert resp.status_code == 200, resp.text
        data = resp.json()["data"]
        assert data["download"]["url"].startswith("local://")
        assert data["download"]["expires_at"]
        assert "bucket" not in data["file"] and "object_key" not in data["file"]

        # metadata & links visible to uploader/admin
        resp = client.get(f"/api/v1/shared/files/{fid}")
        assert resp.status_code == 200
        assert resp.json()["data"]["links"] == []

        # failed scan file
        resp = _presign(client, store_id, key="fail-scan-presign", size_bytes=4)
        fid2 = resp.json()["data"]["file_id"]
        _put_temp(fid2, b"DATA")
        assert _complete(client, fid2, key="fail-scan-complete").status_code == 200
        resp = _scan(client, fid2, "failed", extra={"scan_result": {"reason": "virus"}})
        assert resp.status_code == 200
        assert resp.json()["data"]["status"] == "quarantined"
        assert resp.json()["data"]["quarantine_reason"] == "virus"
        resp = client.get(f"/api/v1/shared/files/{fid2}", params={"download": "true"})
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_FILE_QUARANTINED"
        resp = _scan(client, fid2, "passed")
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_FILE_STATE_INVALID"

    db = _db()
    try:
        ready = db.query(OutboxEvent).filter(OutboxEvent.event_type == "shared.file.ready").all()
        assert len(ready) == 1 and ready[0].status == "pending"
        assert set(ready[0].payload.keys()) == {
            "file_id", "store_id", "source_domain", "purpose", "mime_type", "size_bytes", "sha256"
        }
        quar = db.query(OutboxEvent).filter(OutboxEvent.event_type == "shared.file.quarantined").all()
        assert len(quar) == 1
        assert set(quar[0].payload.keys()) == {"file_id", "store_id", "source_domain", "purpose", "reason"}
        assert db.query(AuditLog).filter(AuditLog.action == "shared.file.download").count() == 1
    finally:
        db.close()


def test_file_authorization_scope_and_shared_files():
    reset_db()
    with TestClient(app) as client:
        store_id = _create_store(client)
        ref = {"domain": "product", "entity_type": "spu", "entity_id": "spu-1", "role": "main_image"}
        uploader_headers = {
            "X-User-Id": "user-a",
            "X-Permissions": "platform:file,product:read,product:write",
        }
        resp = _presign(
            client,
            store_id,
            key="auth-presign",
            size_bytes=4,
            ref=ref,
            headers=uploader_headers,
        )
        assert resp.status_code == 200, resp.text
        fid = resp.json()["data"]["file_id"]
        _put_temp(fid, b"DATA")
        resp = _complete(client, fid, key="auth-complete", headers=uploader_headers)
        assert resp.status_code == 200
        assert _scan(client, fid, "passed").status_code == 200

        # uploader can read/download even without platform perms
        resp = client.get(
            f"/api/v1/shared/files/{fid}",
            headers={"X-User-Id": "user-a", "X-Permissions": "product:read"},
        )
        assert resp.status_code == 200
        # product reader can download via link read permission
        resp = client.get(
            f"/api/v1/shared/files/{fid}",
            params={"download": "true"},
            headers={"X-User-Id": "user-b", "X-Permissions": "product:read"},
        )
        assert resp.status_code == 200
        # unrelated domain denied + audit denied
        resp = client.get(
            f"/api/v1/shared/files/{fid}",
            params={"download": "true"},
            headers={"X-User-Id": "user-c", "X-Permissions": "finance:read"},
        )
        assert resp.status_code == 403 and resp.json()["code"] == "SHARED_FILE_DOWNLOAD_DENIED"
        # site restricted denied
        resp = client.get(
            f"/api/v1/shared/files/{fid}",
            headers={"X-Permissions": "platform:admin", "X-Site-Ids": "other-site"},
        )
        assert resp.status_code == 403 and resp.json()["code"] == "SITE_SCOPE_DENIED"

        # shared file only platform perms
        resp = _presign(client, None, key="shared-presign", is_shared=True, size_bytes=4)
        sid = resp.json()["data"]["file_id"]
        _put_temp(sid, b"DATA")
        assert _complete(client, sid, key="shared-complete").status_code == 200
        assert _scan(client, sid, "passed").status_code == 200
        resp = client.get(
            f"/api/v1/shared/files/{sid}",
            params={"download": "true"},
            headers={"X-User-Id": "user-b", "X-Permissions": "product:read"},
        )
        assert resp.status_code == 403
        resp = client.get(f"/api/v1/shared/files/{sid}", params={"download": "true"})
        assert resp.status_code == 200

    db = _db()
    try:
        denied = db.query(AuditLog).filter(AuditLog.action == "shared.file.download", AuditLog.result == "denied").all()
        assert denied
    finally:
        db.close()


def test_delete_file_force_and_events():
    reset_db()
    with TestClient(app) as client:
        store_id = _create_store(client)
        ref = {"domain": "product", "entity_type": "spu", "entity_id": "spu-1"}
        fid = _upload_ready(client, store_id, tag="del", ref=ref)
        resp = client.post(
            f"/api/v1/shared/files/{fid}/actions/delete",
            json={"reason": "清理"},
            headers={"Idempotency-Key": "del-1"},
        )
        assert resp.status_code == 409 and resp.json()["code"] == "SHARED_FILE_IN_USE"
        resp = client.post(
            f"/api/v1/shared/files/{fid}/actions/delete",
            json={"reason": "清理", "force": True},
            headers={"Idempotency-Key": "del-2", "X-Permissions": "platform:file"},
        )
        assert resp.status_code == 403
        resp = client.post(
            f"/api/v1/shared/files/{fid}/actions/delete",
            json={"reason": "清理", "force": True},
            headers={"Idempotency-Key": "del-3"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["data"]["status"] == "deleted"
        resp = client.get(f"/api/v1/shared/files/{fid}")
        assert resp.status_code == 404
        # delete again -> 404
        resp = client.post(
            f"/api/v1/shared/files/{fid}/actions/delete",
            json={"reason": "again"},
            headers={"Idempotency-Key": "del-4"},
        )
        assert resp.status_code == 404

    db = _db()
    try:
        assert db.query(FileLink).filter_by(file_id=fid).count() == 0
        events = db.query(OutboxEvent).filter(OutboxEvent.event_type == "shared.file.deleted").all()
        assert len(events) == 1
        assert set(events[0].payload.keys()) == {"file_id", "store_id", "source_domain", "reason", "deleted_by"}
        assert db.query(AuditLog).filter(AuditLog.action == "shared.file.delete", AuditLog.result == "success").count() == 1
    finally:
        db.close()


def test_internal_links_and_unlink():
    reset_db()
    with TestClient(app) as client:
        store_id = _create_store(client)
        resp = _presign(client, store_id, key="link-presign", size_bytes=4)
        fid = resp.json()["data"]["file_id"]
        _put_temp(fid, b"DATA")
        assert _complete(client, fid, key="link-complete").status_code == 200

        body = {"domain": "product", "entity_type": "spu", "entity_id": "spu-1"}
        resp = client.post(f"/api/v1/shared/internal/files/{fid}/links", json=body)
        assert resp.status_code == 401
        resp = client.post(
            f"/api/v1/shared/internal/files/{fid}/links",
            json=body,
            headers={"X-Service-Name": "product"},
        )
        assert resp.status_code == 201, resp.text
        link = resp.json()["data"]["link"]
        assert link["domain"] == "product" and link["role"] == "attachment"
        resp2 = client.post(
            f"/api/v1/shared/internal/files/{fid}/links",
            json=body,
            headers={"X-Service-Name": "product"},
        )
        assert resp2.status_code == 201 and resp2.json()["data"]["link"]["id"] == link["id"]
        resp = client.post(
            f"/api/v1/shared/internal/files/{fid}/links",
            json=body,
            headers={"X-Service-Name": "finance"},
        )
        assert resp.status_code == 403
        db = _db()
        try:
            assert db.query(FileLink).filter_by(file_id=fid).count() == 1
        finally:
            db.close()

        resp = client.delete(
            f"/api/v1/shared/internal/files/{fid}/links/{link['id']}",
            headers={"X-Service-Name": "finance"},
        )
        assert resp.status_code == 403
        resp = client.delete(
            f"/api/v1/shared/internal/files/{fid}/links/{link['id']}",
            headers={"X-Service-Name": "product"},
        )
        assert resp.status_code == 204
        assert resp.content == b""
        resp = client.delete(
            f"/api/v1/shared/internal/files/{fid}/links/{link['id']}",
            headers={"X-Service-Name": "product"},
        )
        assert resp.status_code == 404 and resp.json()["code"] == "SHARED_FILE_LINK_NOT_FOUND"
