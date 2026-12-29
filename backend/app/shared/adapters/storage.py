from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Protocol

from app.config import settings
from app.database import utcnow
from app.envelope import dt_str


@dataclass(frozen=True)
class ObjectMeta:
    size_bytes: int
    mime_type: str
    sha256: str


class StorageBackend(Protocol):
    provider_name: str

    def presign_put(self, key: str, *, mime_type: str, max_bytes: int, expires_in: int = 900) -> dict: ...
    def put_bytes(self, key: str, content: bytes, *, mime_type: str) -> ObjectMeta: ...
    def head(self, key: str) -> ObjectMeta: ...
    def move(self, src_key: str, dst_key: str) -> None: ...
    def delete(self, key: str) -> None: ...
    def presign_get(self, key: str, *, expires_in: int = 300) -> dict: ...


class LocalStorageBackend:
    provider_name = "local"

    def __init__(self, root: Path | str, bucket: str = "shared") -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.bucket = bucket or "shared"

    def _path(self, key: str) -> Path:
        raw = str(key or "")
        if not raw or raw.startswith(("/", "\\")) or ".." in Path(raw).parts:
            raise ValueError("invalid object key")
        target = (self.root / raw).resolve()
        try:
            target.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("object key escapes storage root") from exc
        return target

    @staticmethod
    def _meta_path(path: Path) -> Path:
        return path.with_name(path.name + ".meta.json")

    def presign_put(self, key: str, *, mime_type: str, max_bytes: int, expires_in: int = 900) -> dict:
        self._path(key)
        return {
            "upload_url": f"local://{self.bucket}/{key}",
            "method": "PUT",
            "expires_in": expires_in,
            "headers": {"Content-Type": mime_type},
            "max_bytes": max_bytes,
        }

    def put_bytes(self, key: str, content: bytes, *, mime_type: str) -> ObjectMeta:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        self._meta_path(path).write_text(
            json.dumps({"mime_type": mime_type, "sha256": digest, "size_bytes": len(content)}),
            encoding="utf-8",
        )
        return ObjectMeta(size_bytes=len(content), mime_type=mime_type, sha256=digest)

    def head(self, key: str) -> ObjectMeta:
        path = self._path(key)
        if not path.is_file():
            raise FileNotFoundError(key)
        content = path.read_bytes()
        mime_type = "application/octet-stream"
        meta_path = self._meta_path(path)
        if meta_path.is_file():
            try:
                stored = json.loads(meta_path.read_text(encoding="utf-8"))
                mime_type = stored.get("mime_type") or mime_type
            except (ValueError, OSError):
                pass
        return ObjectMeta(
            size_bytes=len(content),
            mime_type=mime_type,
            sha256=hashlib.sha256(content).hexdigest(),
        )

    def move(self, src_key: str, dst_key: str) -> None:
        src = self._path(src_key)
        dst = self._path(dst_key)
        if not src.is_file():
            raise FileNotFoundError(src_key)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src == dst:
            return
        src.replace(dst)
        src_meta = self._meta_path(src)
        dst_meta = self._meta_path(dst)
        if src_meta.is_file():
            dst_meta.parent.mkdir(parents=True, exist_ok=True)
            src_meta.replace(dst_meta)

    def delete(self, key: str) -> None:
        path = self._path(key)
        for candidate in (path, self._meta_path(path)):
            try:
                if candidate.is_file():
                    candidate.unlink()
            except OSError:
                pass

    def presign_get(self, key: str, *, expires_in: int = 300) -> dict:
        self._path(key)
        return {
            "url": f"local://{self.bucket}/{key}",
            "expires_at": dt_str(utcnow() + timedelta(seconds=expires_in)),
        }


def _validate_object_key(key: str) -> str:
    raw = str(key or "")
    if not raw or raw.startswith(("/", "\\")) or ".." in Path(raw).parts:
        raise ValueError("invalid object key")
    return raw


class S3StorageBackend:
    """S3-compatible object storage (AWS S3 / Cloudflare R2 / MinIO)."""

    provider_name = "s3"

    def __init__(self, client, bucket: str) -> None:
        self.client = client
        self.bucket = bucket or "shared"

    def presign_put(self, key: str, *, mime_type: str, max_bytes: int, expires_in: int = 900) -> dict:
        _validate_object_key(key)
        upload_url = self.client.generate_presigned_url(
            "put_object",
            Params={"Bucket": self.bucket, "Key": key, "ContentType": mime_type},
            ExpiresIn=expires_in,
            HttpMethod="PUT",
        )
        return {
            "upload_url": upload_url,
            "method": "PUT",
            "expires_in": expires_in,
            "headers": {"Content-Type": mime_type},
            "max_bytes": max_bytes,
        }

    def put_bytes(self, key: str, content: bytes, *, mime_type: str) -> ObjectMeta:
        _validate_object_key(key)
        digest = hashlib.sha256(content).hexdigest()
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=content,
            ContentType=mime_type,
            Metadata={"sha256": digest},
        )
        return ObjectMeta(size_bytes=len(content), mime_type=mime_type, sha256=digest)

    def head(self, key: str) -> ObjectMeta:
        _validate_object_key(key)
        from botocore.exceptions import ClientError

        try:
            response = self.client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                raise FileNotFoundError(key) from exc
            raise
        metadata = response.get("Metadata") or {}
        sha256 = metadata.get("sha256")
        if not sha256:
            body = self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
            sha256 = hashlib.sha256(body).hexdigest()
        return ObjectMeta(
            size_bytes=int(response.get("ContentLength") or 0),
            mime_type=response.get("ContentType") or "application/octet-stream",
            sha256=sha256,
        )

    def move(self, src_key: str, dst_key: str) -> None:
        _validate_object_key(src_key)
        _validate_object_key(dst_key)
        if src_key == dst_key:
            return
        from botocore.exceptions import ClientError

        try:
            self.client.copy_object(
                Bucket=self.bucket,
                Key=dst_key,
                CopySource={"Bucket": self.bucket, "Key": src_key},
            )
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                raise FileNotFoundError(src_key) from exc
            raise
        self.client.delete_object(Bucket=self.bucket, Key=src_key)

    def delete(self, key: str) -> None:
        _validate_object_key(key)
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def presign_get(self, key: str, *, expires_in: int = 300) -> dict:
        _validate_object_key(key)
        url = self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_in,
            HttpMethod="GET",
        )
        return {"url": url, "expires_at": dt_str(utcnow() + timedelta(seconds=expires_in))}


def create_s3_client():
    import boto3
    from botocore.config import Config

    kwargs: dict = {}
    if settings.shared_storage_region:
        kwargs["region_name"] = settings.shared_storage_region
    if settings.shared_storage_endpoint_url:
        kwargs["endpoint_url"] = settings.shared_storage_endpoint_url
    if settings.shared_storage_access_key:
        kwargs["aws_access_key_id"] = settings.shared_storage_access_key
    if settings.shared_storage_secret_key:
        kwargs["aws_secret_access_key"] = settings.shared_storage_secret_key
    if settings.shared_storage_force_path_style:
        kwargs["config"] = Config(s3={"addressing_style": "path"})
    return boto3.client("s3", **kwargs)


_storage: StorageBackend | None = None


def reset_storage() -> None:
    global _storage
    _storage = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is None:
        provider = settings.shared_storage_provider
        if provider == "local":
            _storage = LocalStorageBackend(settings.shared_storage_dir, settings.shared_storage_bucket)
        elif provider in {"s3", "r2", "minio"}:
            _storage = S3StorageBackend(create_s3_client(), settings.shared_storage_bucket)
        else:
            raise ValueError(f"unsupported shared storage provider: {provider}")
    return _storage
