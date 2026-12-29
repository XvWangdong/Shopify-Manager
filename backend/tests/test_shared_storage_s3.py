from __future__ import annotations

import hashlib

import pytest

from app.shared.adapters.storage import S3StorageBackend


class FakeS3Client:
    def __init__(self):
        self.objects: dict[tuple[str, str], dict] = {}
        self.presign_calls: list[dict] = []

    def _not_found(self, bucket: str, key: str):
        from botocore.exceptions import ClientError

        raise ClientError(
            {"Error": {"Code": "404", "Message": "Not Found"}},
            "HeadObject",
        )

    def put_object(self, *, Bucket, Key, Body, ContentType, Metadata=None):
        self.objects[(Bucket, Key)] = {
            "body": bytes(Body),
            "content_type": ContentType,
            "metadata": dict(Metadata or {}),
        }
        return {}

    def head_object(self, *, Bucket, Key):
        item = self.objects.get((Bucket, Key))
        if item is None:
            self._not_found(Bucket, Key)
        return {
            "ContentLength": len(item["body"]),
            "ContentType": item["content_type"],
            "Metadata": item["metadata"],
        }

    def get_object(self, *, Bucket, Key):
        item = self.objects.get((Bucket, Key))
        if item is None:
            self._not_found(Bucket, Key)

        class Body:
            def read(self_inner):
                return item["body"]

        return {"Body": Body()}

    def copy_object(self, *, Bucket, Key, CopySource):
        src_bucket = CopySource["Bucket"]
        src_key = CopySource["Key"]
        item = self.objects.get((src_bucket, src_key))
        if item is None:
            self._not_found(src_bucket, src_key)
        self.objects[(Bucket, Key)] = dict(item)
        return {}

    def delete_object(self, *, Bucket, Key):
        self.objects.pop((Bucket, Key), None)
        return {}

    def generate_presigned_url(self, ClientMethod, Params, ExpiresIn, HttpMethod=None):
        self.presign_calls.append(
            {
                "method": ClientMethod,
                "params": Params,
                "expires_in": ExpiresIn,
                "http_method": HttpMethod,
            }
        )
        return f"https://s3.example.test/{Params['Bucket']}/{Params['Key']}?X-Amz-Expires={ExpiresIn}"


def test_s3_storage_adapter_roundtrip_with_fake_client():
    client = FakeS3Client()
    backend = S3StorageBackend(client=client, bucket="shared-bucket")
    assert backend.provider_name == "s3"

    presign = backend.presign_put("tmp/a.png", mime_type="image/png", max_bytes=10, expires_in=60)
    assert presign["method"] == "PUT"
    assert presign["expires_in"] == 60
    assert presign["headers"] == {"Content-Type": "image/png"}
    assert presign["max_bytes"] == 10
    assert presign["upload_url"].startswith("https://s3.example.test/shared-bucket/tmp/a.png")
    assert client.presign_calls[-1]["method"] == "put_object"
    assert client.presign_calls[-1]["params"]["ContentType"] == "image/png"

    content = b"hello-s3"
    meta = backend.put_bytes("tmp/a.png", content, mime_type="image/png")
    digest = hashlib.sha256(content).hexdigest()
    assert meta.size_bytes == len(content)
    assert meta.sha256 == digest
    assert meta.mime_type == "image/png"

    head = backend.head("tmp/a.png")
    assert head.size_bytes == len(content)
    assert head.mime_type == "image/png"
    assert head.sha256 == digest

    # Fallback: object without sha256 metadata is hashed from the body.
    client.objects[("shared-bucket", "tmp/a.png")]["metadata"] = {}
    assert backend.head("tmp/a.png").sha256 == digest

    backend.move("tmp/a.png", "final/a.png")
    with pytest.raises(FileNotFoundError):
        backend.head("tmp/a.png")
    assert backend.head("final/a.png").sha256 == digest

    signed = backend.presign_get("final/a.png", expires_in=30)
    assert signed["url"].startswith("https://s3.example.test/shared-bucket/final/a.png")
    assert signed["expires_at"]
    assert client.presign_calls[-1]["method"] == "get_object"

    backend.delete("final/a.png")
    with pytest.raises(FileNotFoundError):
        backend.head("final/a.png")


def test_s3_storage_adapter_rejects_invalid_key():
    backend = S3StorageBackend(client=FakeS3Client(), bucket="shared-bucket")
    with pytest.raises(ValueError):
        backend.put_bytes("../escape.png", b"x", mime_type="image/png")
