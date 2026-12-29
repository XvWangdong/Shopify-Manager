from __future__ import annotations

import hashlib
import re
import uuid
from datetime import timedelta
from pathlib import PurePath

from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.config import settings
from app.database import utcnow
from app.envelope import dt_str
from app.errors import DomainError, conflict, not_found
from app.shared.adapters.storage import get_storage
from app.shared.context import ensure_shared_site_access
from app.shared.models import FileLink, FileObject, Store
from app.shared.services.audit import write_audit, write_denied_audit
from app.shared.services.outbox import emit_event

ALLOWED_DOMAINS = frozenset(
    {"product", "marketing", "trade", "service", "finance", "intelligence", "platform", "shared"}
)
PURPOSES = frozenset(
    {
        "product_upload",
        "media_gen",
        "campaign_asset",
        "migration",
        "export",
        "logistics_label",
        "email_asset",
        "evidence",
        "avatar",
        "other",
    }
)
ALLOWED_MIME_TYPES = frozenset(
    {
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/gif",
        "video/mp4",
        "video/webm",
        "application/pdf",
        "text/csv",
        "application/json",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
    }
)
MB = 1024 * 1024
PURPOSE_MAX_BYTES = {
    "product_upload": 20 * MB,
    "avatar": 20 * MB,
    "email_asset": 20 * MB,
    "evidence": 20 * MB,
    "other": 20 * MB,
    "media_gen": 200 * MB,
    "campaign_asset": 200 * MB,
    "logistics_label": 100 * MB,
    "export": 100 * MB,
    "migration": 100 * MB,
}
MULTIPART_MAX_BYTES = 10 * MB
PRESIGN_TTL_SECONDS = 900
DOWNLOAD_TTL_SECONDS = 300


def _validation(field: str, reason: str, message: str) -> DomainError:
    return DomainError(
        "VALIDATION_ERROR",
        message,
        400,
        [{"field": field, "reason": reason, "message": message}],
    )


def _too_large(message: str = "文件超过大小上限") -> DomainError:
    return DomainError("SHARED_FILE_TOO_LARGE", message, 413)


def _type_not_allowed(message: str = "文件类型不允许") -> DomainError:
    return DomainError("SHARED_FILE_TYPE_NOT_ALLOWED", message, 415)


def _file_state_error(message: str = "文件状态不允许该操作", details: dict | None = None) -> DomainError:
    return DomainError("SHARED_FILE_STATE_INVALID", message, 409, details)


def _deny(
    actor: ActorContext,
    *,
    action: str,
    resource_id: str,
    store_id: str | None,
    reason_code: str,
    code: str = "FORBIDDEN",
    message: str = "无权操作该文件",
    status: int = 403,
):
    write_denied_audit(
        actor=actor,
        action=action,
        resource_type="file_object",
        resource_id=resource_id,
        store_id=store_id,
        reason_code=reason_code,
    )
    raise DomainError(code, message, status)


def _max_bytes(purpose: str) -> int:
    return PURPOSE_MAX_BYTES.get(purpose, 20 * MB)


def file_to_dict(file_obj: FileObject, *, include_storage: bool = False) -> dict:
    data = {
        "id": file_obj.id,
        "store_id": file_obj.store_id,
        "is_shared": file_obj.is_shared,
        "source_domain": file_obj.source_domain,
        "purpose": file_obj.purpose,
        "filename": file_obj.filename,
        "mime_type": file_obj.mime_type,
        "size_bytes": file_obj.size_bytes,
        "sha256": file_obj.sha256,
        "status": file_obj.status,
        "scan_status": file_obj.scan_status,
        "scan_result": file_obj.scan_result,
        "quarantine_reason": file_obj.quarantine_reason,
        "uploaded_by": file_obj.uploaded_by,
        "expires_at": dt_str(file_obj.expires_at),
        "deleted_at": dt_str(file_obj.deleted_at),
        "created_at": dt_str(file_obj.created_at),
        "updated_at": dt_str(file_obj.updated_at),
        "version": file_obj.version,
    }
    if include_storage:
        data.update(
            {
                "storage_provider": file_obj.storage_provider,
                "bucket": file_obj.bucket,
                "object_key": file_obj.object_key,
            }
        )
    return data


def _links_for(db: Session, file_id: str) -> list[FileLink]:
    return db.query(FileLink).filter(FileLink.file_id == file_id).all()


def authorize_file_access(
    db: Session, actor: ActorContext, file_obj: FileObject, *, for_download: bool = False
) -> None:
    action = "shared.file.download" if for_download else "shared.file.read"
    if file_obj.store_id is not None:
        ensure_shared_site_access(
            actor,
            file_obj.store_id,
            action=action,
            resource_type="file_object",
            resource_id=file_obj.id,
        )
    platform_ok = "platform:admin" in actor.permissions or "platform:file" in actor.permissions
    allowed = platform_ok
    if file_obj.is_shared:
        allowed = platform_ok
    elif not allowed:
        if (
            actor.source == "user"
            and file_obj.uploaded_by
            and file_obj.uploaded_by == actor.user_id
        ):
            allowed = True
        else:
            for link in _links_for(db, file_obj.id):
                if link.domain == "platform":
                    if platform_ok:
                        allowed = True
                        break
                elif f"{link.domain}:read" in actor.permissions:
                    allowed = True
                    break
    if not allowed:
        _deny(
            actor,
            action=action,
            resource_id=file_obj.id,
            store_id=file_obj.store_id,
            reason_code="SHARED_FILE_DOWNLOAD_DENIED",
            code="SHARED_FILE_DOWNLOAD_DENIED",
            message="无权访问该文件",
        )


def _validate_ref(actor: ActorContext, ref: dict | None) -> dict | None:
    if ref is None:
        return None
    if not isinstance(ref, dict):
        raise _validation("ref", "invalid", "ref 必须为对象")
    domain = str(ref.get("domain") or "").strip()
    if domain not in ALLOWED_DOMAINS:
        raise _validation("ref.domain", "invalid", "ref.domain 非法")
    entity_type = str(ref.get("entity_type") or "").strip()
    entity_id = str(ref.get("entity_id") or "").strip()
    role = str(ref.get("role") or "attachment").strip()
    if not entity_type or len(entity_type) > 64:
        raise _validation("ref.entity_type", "invalid", "ref.entity_type 非法")
    if not entity_id or len(entity_id) > 64:
        raise _validation("ref.entity_id", "invalid", "ref.entity_id 非法")
    if not role or len(role) > 32:
        raise _validation("ref.role", "invalid", "ref.role 非法")
    if "platform:admin" not in actor.permissions and f"{domain}:write" not in actor.permissions:
        _deny(
            actor,
            action="shared.file.upload",
            resource_id="",
            store_id=None,
            reason_code="FORBIDDEN",
            message=f"缺少 {domain}:write 权限",
        )
    return {"domain": domain, "entity_type": entity_type, "entity_id": entity_id, "role": role}


def _validate_upload(
    db: Session,
    actor: ActorContext,
    *,
    filename: str,
    mime_type: str,
    size_bytes: int,
    purpose: str,
    store_id: str | None,
    is_shared: bool,
    ref: dict | None,
    multipart: bool = False,
) -> dict:
    if purpose not in PURPOSES:
        raise _validation("purpose", "invalid", f"未知用途: {purpose}")
    filename = str(filename or "").strip()
    if not filename or len(filename) > 256:
        raise _validation("filename", "invalid", "filename 必填且 ≤256")
    mime_type = str(mime_type or "").strip()
    if mime_type not in ALLOWED_MIME_TYPES:
        raise _type_not_allowed(f"MIME 类型不允许: {mime_type}")
    if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or size_bytes <= 0:
        raise _validation("size_bytes", "invalid", "size_bytes 必须为正整数")
    limit = _max_bytes(purpose)
    if multipart:
        limit = min(limit, MULTIPART_MAX_BYTES)
    if size_bytes > limit:
        raise _too_large(f"文件超过上限 {limit} 字节")

    if is_shared:
        if store_id is not None:
            raise _validation("store_id", "invalid", "共享文件 store_id 必须为空")
        if "platform:admin" not in actor.permissions:
            _deny(
                actor,
                action="shared.file.upload",
                resource_id="",
                store_id=None,
                reason_code="FORBIDDEN",
                message="共享文件仅平台管理员可上传",
            )
    else:
        if not store_id:
            raise _validation("store_id", "required", "非共享文件必须提供 store_id")
        if "platform:admin" not in actor.permissions and "platform:file" not in actor.permissions:
            _deny(
                actor,
                action="shared.file.upload",
                resource_id="",
                store_id=store_id,
                reason_code="FORBIDDEN",
                message="缺少 platform:file 权限",
            )
        store = db.get(Store, store_id)
        if store is None:
            raise not_found("SHARED_STORE_NOT_FOUND", "站点不存在")
        ensure_shared_site_access(
            actor,
            store_id,
            action="shared.file.upload",
            resource_type="file_object",
            resource_id="",
        )

    cleaned_ref = _validate_ref(actor, ref)
    return {
        "filename": filename,
        "mime_type": mime_type,
        "size_bytes": size_bytes,
        "purpose": purpose,
        "store_id": store_id,
        "is_shared": bool(is_shared),
        "ref": cleaned_ref,
    }


def _create_pending_file(
    db: Session,
    actor: ActorContext,
    *,
    filename: str,
    mime_type: str,
    size_bytes: int,
    purpose: str,
    store_id: str | None,
    is_shared: bool,
    ref: dict | None,
    multipart: bool = False,
) -> FileObject:
    cleaned = _validate_upload(
        db,
        actor,
        filename=filename,
        mime_type=mime_type,
        size_bytes=size_bytes,
        purpose=purpose,
        store_id=store_id,
        is_shared=is_shared,
        ref=ref,
        multipart=multipart,
    )
    storage = get_storage()
    now = utcnow()
    file_id = str(uuid.uuid4())
    cleaned_ref = cleaned["ref"]
    source_domain = cleaned_ref["domain"] if cleaned_ref else "shared"
    temp_key = f"tmp/{file_id}/{uuid.uuid4().hex}"
    uploaded_by = actor.user_id if actor.source == "user" else None
    file_obj = FileObject(
        id=file_id,
        store_id=cleaned["store_id"],
        is_shared=cleaned["is_shared"],
        source_domain=source_domain,
        purpose=cleaned["purpose"],
        storage_provider=storage.provider_name,
        bucket=settings.shared_storage_bucket,
        object_key=temp_key,
        filename=cleaned["filename"],
        mime_type=cleaned["mime_type"],
        size_bytes=cleaned["size_bytes"],
        sha256=None,
        status="pending_upload",
        scan_status="pending",
        uploaded_by=uploaded_by,
        expires_at=now + timedelta(seconds=PRESIGN_TTL_SECONDS),
        created_at=now,
        updated_at=now,
        version=1,
    )
    db.add(file_obj)
    db.flush()
    if cleaned_ref is not None:
        link = FileLink(
            file_id=file_obj.id,
            store_id=file_obj.store_id,
            domain=cleaned_ref["domain"],
            entity_type=cleaned_ref["entity_type"],
            entity_id=cleaned_ref["entity_id"],
            role=cleaned_ref["role"],
            created_by=uploaded_by,
            created_at=now,
        )
        db.add(link)
        db.flush()
    return file_obj


def presign_file_upload(db: Session, actor: ActorContext, payload: dict) -> dict:
    ref = payload.get("ref")
    if hasattr(ref, "model_dump"):
        ref = ref.model_dump()
    file_obj = _create_pending_file(
        db,
        actor,
        filename=payload.get("filename") or "",
        mime_type=payload.get("mime_type") or "",
        size_bytes=payload.get("size_bytes"),
        purpose=payload.get("purpose") or "",
        store_id=payload.get("store_id"),
        is_shared=bool(payload.get("is_shared", False)),
        ref=ref,
    )
    presign = get_storage().presign_put(
        file_obj.object_key,
        mime_type=file_obj.mime_type,
        max_bytes=file_obj.size_bytes,
        expires_in=PRESIGN_TTL_SECONDS,
    )
    write_audit(
        db,
        actor=actor,
        action="shared.file.presign",
        resource_type="file_object",
        resource_id=file_obj.id,
        store_id=file_obj.store_id,
        diff={"purpose": file_obj.purpose, "ref": ref, "status": file_obj.status},
    )
    return {
        "file_id": file_obj.id,
        "upload_url": presign["upload_url"],
        "method": presign["method"],
        "expires_in": presign["expires_in"],
        "headers": presign["headers"],
        "max_bytes": presign["max_bytes"],
    }


def _extension(filename: str) -> str:
    suffix = PurePath(filename).suffix.lower()
    cleaned = re.sub(r"[^a-z0-9.]", "", suffix)[:16]
    if cleaned and not cleaned.startswith("."):
        cleaned = "." + cleaned
    return cleaned if cleaned else ""


def _finalize_upload(db: Session, file_obj: FileObject, *, declared_sha256: str | None = None) -> FileObject:
    if file_obj.status != "pending_upload":
        raise _file_state_error(
            "文件状态不允许完成上传",
            {"current_status": file_obj.status, "allowed_statuses": ["pending_upload"]},
        )
    storage = get_storage()
    try:
        meta = storage.head(file_obj.object_key)
    except FileNotFoundError as exc:
        raise _file_state_error("上传对象不存在", {"reason": "object_missing"}) from exc
    except ValueError as exc:
        raise _file_state_error("上传对象 key 非法", {"reason": "invalid_key"}) from exc
    if meta.size_bytes != file_obj.size_bytes:
        raise _too_large("上传对象大小与声明不一致")
    if meta.mime_type != file_obj.mime_type:
        raise _type_not_allowed("上传对象 MIME 与声明不一致")
    if declared_sha256 is not None and declared_sha256 != meta.sha256:
        raise _file_state_error("sha256 校验不一致", {"reason": "sha256_mismatch"})
    final_key = (
        f"{file_obj.purpose}/{file_obj.source_domain}/{file_obj.id}/"
        f"{meta.sha256}{_extension(file_obj.filename)}"
    )
    storage.move(file_obj.object_key, final_key)
    now = utcnow()
    file_obj.object_key = final_key
    file_obj.sha256 = meta.sha256
    file_obj.status = "pending_scan"
    file_obj.scan_status = "pending"
    file_obj.expires_at = None
    file_obj.updated_at = now
    file_obj.version = (file_obj.version or 1) + 1
    db.flush()
    return file_obj


def complete_file_upload(
    db: Session, actor: ActorContext, file_id: str, sha256: str | None = None
) -> FileObject:
    file_obj = db.get(FileObject, file_id)
    if file_obj is None or file_obj.status == "deleted":
        raise not_found("SHARED_FILE_NOT_FOUND", "文件不存在")
    if file_obj.store_id is not None:
        ensure_shared_site_access(
            actor,
            file_obj.store_id,
            action="shared.file.upload",
            resource_type="file_object",
            resource_id=file_obj.id,
        )
    if actor.source != "system":
        platform_ok = "platform:admin" in actor.permissions or "platform:file" in actor.permissions
        uploader_ok = not file_obj.uploaded_by or file_obj.uploaded_by == actor.user_id
        if not platform_ok or not uploader_ok:
            _deny(
                actor,
                action="shared.file.complete",
                resource_id=file_obj.id,
                store_id=file_obj.store_id,
                reason_code="FORBIDDEN",
                message="无权完成该文件上传",
            )
    finalized = _finalize_upload(db, file_obj, declared_sha256=sha256)
    write_audit(
        db,
        actor=actor,
        action="shared.file.complete",
        resource_type="file_object",
        resource_id=finalized.id,
        store_id=finalized.store_id,
        diff={"status": finalized.status, "sha256": finalized.sha256},
    )
    return finalized


def direct_upload_file(
    db: Session,
    actor: ActorContext,
    *,
    filename: str,
    mime_type: str,
    content: bytes,
    purpose: str,
    store_id: str | None = None,
    is_shared: bool = False,
    ref: dict | None = None,
) -> FileObject:
    if not content:
        raise _validation("file", "empty", "文件内容不能为空")
    file_obj = _create_pending_file(
        db,
        actor,
        filename=filename,
        mime_type=mime_type,
        size_bytes=len(content),
        purpose=purpose,
        store_id=store_id,
        is_shared=is_shared,
        ref=ref,
        multipart=True,
    )
    get_storage().put_bytes(file_obj.object_key, content, mime_type=mime_type)
    finalized = _finalize_upload(db, file_obj)
    write_audit(
        db,
        actor=actor,
        action="shared.file.upload",
        resource_type="file_object",
        resource_id=finalized.id,
        store_id=finalized.store_id,
        diff={"purpose": finalized.purpose, "status": finalized.status, "size_bytes": finalized.size_bytes},
    )
    return finalized


def get_file(db: Session, actor: ActorContext, file_id: str, *, download: bool = False) -> dict:
    file_obj = db.get(FileObject, file_id)
    if file_obj is None or file_obj.status == "deleted":
        raise not_found("SHARED_FILE_NOT_FOUND", "文件不存在")
    authorize_file_access(db, actor, file_obj, for_download=download)
    if download:
        if file_obj.status in {"pending_upload", "pending_scan"}:
            raise DomainError("SHARED_FILE_SCAN_PENDING", "文件仍在处理/扫描中，不可下载", 409)
        if file_obj.status == "quarantined":
            raise DomainError("SHARED_FILE_QUARANTINED", "文件已被隔离，禁止下载", 409)
        if file_obj.status != "available":
            raise DomainError("SHARED_FILE_SCAN_PENDING", "文件当前不可下载", 409)
        signed = get_storage().presign_get(file_obj.object_key, expires_in=DOWNLOAD_TTL_SECONDS)
        write_audit(
            db,
            actor=actor,
            action="shared.file.download",
            resource_type="file_object",
            resource_id=file_obj.id,
            store_id=file_obj.store_id,
            diff={"filename": file_obj.filename, "purpose": file_obj.purpose},
        )
        return {
            "file": file_to_dict(file_obj),
            "download": {"url": signed["url"], "expires_at": signed["expires_at"]},
        }
    links = _links_for(db, file_obj.id)
    can_see_links = (
        "platform:admin" in actor.permissions
        or "platform:file" in actor.permissions
        or (actor.source == "user" and file_obj.uploaded_by == actor.user_id)
    )
    summary = (
        [
            {
                "id": link.id,
                "domain": link.domain,
                "entity_type": link.entity_type,
                "entity_id": link.entity_id,
                "role": link.role,
            }
            for link in links
        ]
        if can_see_links
        else []
    )
    return {"file": file_to_dict(file_obj), "links": summary}


def link_to_dict(link: FileLink) -> dict:
    return {
        "id": link.id,
        "file_id": link.file_id,
        "store_id": link.store_id,
        "domain": link.domain,
        "entity_type": link.entity_type,
        "entity_id": link.entity_id,
        "role": link.role,
        "created_by": link.created_by,
        "created_at": dt_str(link.created_at),
    }


def delete_file(
    db: Session,
    actor: ActorContext,
    file_id: str,
    *,
    reason: str,
    version: int | None = None,
    force: bool = False,
) -> FileObject:
    file_obj = db.get(FileObject, file_id)
    if file_obj is None or file_obj.status == "deleted":
        raise not_found("SHARED_FILE_NOT_FOUND", "文件不存在")
    if file_obj.store_id is not None:
        ensure_shared_site_access(
            actor,
            file_obj.store_id,
            action="shared.file.delete",
            resource_type="file_object",
            resource_id=file_obj.id,
            request=None,
        )
    links = _links_for(db, file_obj.id)
    is_admin = "platform:admin" in actor.permissions
    allowed = (
        is_admin
        or "platform:file" in actor.permissions
        or (actor.source == "user" and file_obj.uploaded_by == actor.user_id)
        or any(f"{link.domain}:write" in actor.permissions for link in links)
    )
    if not allowed:
        _deny(
            actor,
            action="shared.file.delete",
            resource_id=file_obj.id,
            store_id=file_obj.store_id,
            reason_code="FORBIDDEN",
            message="无权删除该文件",
        )
    if version is not None and int(version) != file_obj.version:
        raise conflict("VERSION_CONFLICT", "文件版本不一致，请刷新后重试")
    if links and not force:
        raise conflict("SHARED_FILE_IN_USE", "文件仍被业务对象引用")
    if force and not is_admin:
        _deny(
            actor,
            action="shared.file.delete",
            resource_id=file_obj.id,
            store_id=file_obj.store_id,
            reason_code="FORBIDDEN",
            message="仅平台管理员可强制删除",
        )
    if not str(reason or "").strip():
        raise _validation("reason", "required", "reason 必填")
    if force:
        db.query(FileLink).filter(FileLink.file_id == file_obj.id).delete(synchronize_session=False)
        db.flush()
    now = utcnow()
    file_obj.status = "deleted"
    file_obj.deleted_at = now
    file_obj.updated_at = now
    file_obj.expires_at = None
    file_obj.version = (file_obj.version or 1) + 1
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.file.delete",
        resource_type="file_object",
        resource_id=file_obj.id,
        store_id=file_obj.store_id,
        diff={"reason": reason, "force": force},
    )
    emit_event(
        db,
        event_type="shared.file.deleted",
        producer="shared",
        aggregate_type="file",
        aggregate_id=file_obj.id,
        store_id=file_obj.store_id,
        version=file_obj.version,
        payload={
            "file_id": file_obj.id,
            "store_id": file_obj.store_id,
            "source_domain": file_obj.source_domain,
            "reason": reason,
            "deleted_by": actor.user_id or None,
        },
        idempotency_key=f"shared.file.deleted:{file_obj.id}:v{file_obj.version}",
        trace_id=actor.trace_id or None,
    )
    return file_obj


def link_file(
    db: Session,
    *,
    actor: ActorContext,
    file_id: str,
    domain: str,
    entity_type: str,
    entity_id: str,
    role: str = "attachment",
    store_id: str | None = None,
) -> FileLink:
    file_obj = db.get(FileObject, file_id)
    if file_obj is None or file_obj.status == "deleted":
        raise not_found("SHARED_FILE_NOT_FOUND", "文件不存在")
    domain = str(domain or "").strip()
    if domain not in ALLOWED_DOMAINS:
        raise _validation("domain", "invalid", "domain 非法")
    entity_type = str(entity_type or "").strip()
    entity_id = str(entity_id or "").strip()
    role = str(role or "attachment").strip()
    if not entity_type or len(entity_type) > 64:
        raise _validation("entity_type", "invalid", "entity_type 非法")
    if not entity_id or len(entity_id) > 64:
        raise _validation("entity_id", "invalid", "entity_id 非法")
    if not role or len(role) > 32:
        raise _validation("role", "invalid", "role 非法")
    effective_store = store_id if store_id is not None else file_obj.store_id
    if file_obj.store_id is not None and effective_store not in (None, file_obj.store_id):
        raise _validation("store_id", "invalid", "store_id 与文件所属站点不一致")
    existing = (
        db.query(FileLink)
        .filter(
            FileLink.file_id == file_id,
            FileLink.domain == domain,
            FileLink.entity_type == entity_type,
            FileLink.entity_id == entity_id,
            FileLink.role == role,
        )
        .first()
    )
    if existing is not None:
        return existing
    now = utcnow()
    link = FileLink(
        file_id=file_id,
        store_id=effective_store,
        domain=domain,
        entity_type=entity_type,
        entity_id=entity_id,
        role=role,
        created_by=actor.user_id if actor.source == "user" else None,
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(link)
            db.flush()
    except Exception:
        existing = (
            db.query(FileLink)
            .filter(
                FileLink.file_id == file_id,
                FileLink.domain == domain,
                FileLink.entity_type == entity_type,
                FileLink.entity_id == entity_id,
                FileLink.role == role,
            )
            .first()
        )
        if existing is None:
            raise
        return existing
    write_audit(
        db,
        actor=actor,
        action="shared.file.link",
        resource_type="file_link",
        resource_id=link.id,
        store_id=effective_store,
        diff={"file_id": file_id, "domain": domain, "entity_type": entity_type, "entity_id": entity_id},
    )
    return link


def unlink_file(db: Session, *, service_name: str, file_id: str, link_id: str) -> None:
    from app.shared.context import service_actor

    link = db.query(FileLink).filter(FileLink.id == link_id, FileLink.file_id == file_id).first()
    if link is None:
        raise not_found("SHARED_FILE_LINK_NOT_FOUND", "文件关联不存在")
    if link.domain != service_name:
        actor = service_actor(service_name)
        write_denied_audit(
            actor=actor,
            action="shared.file.unlink",
            resource_type="file_link",
            resource_id=link_id,
            store_id=link.store_id,
            reason_code="FORBIDDEN",
        )
        raise DomainError("FORBIDDEN", "服务无权移除其他域的关联", 403)
    actor = service_actor(service_name)
    store_id = link.store_id
    db.delete(link)
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.file.unlink",
        resource_type="file_link",
        resource_id=link_id,
        store_id=store_id,
        diff={"file_id": file_id},
    )


def apply_scan_result(
    db: Session,
    *,
    service_name: str,
    file_id: str,
    scan_status: str,
    scan_result: dict | None = None,
    scanner: str | None = None,
) -> FileObject:
    from app.shared.context import service_actor

    if scan_status not in {"passed", "failed"}:
        raise _validation("scan_status", "invalid", "scan_status 仅支持 passed/failed")
    file_obj = db.get(FileObject, file_id)
    if file_obj is None or file_obj.status == "deleted":
        raise not_found("SHARED_FILE_NOT_FOUND", "文件不存在")
    if file_obj.status != "pending_scan":
        raise _file_state_error(
            "文件状态不允许回写扫描结果",
            {"current_status": file_obj.status, "allowed_statuses": ["pending_scan"]},
        )
    now = utcnow()
    merged = dict(scan_result or {})
    if scanner:
        merged["scanner"] = scanner
    file_obj.scan_status = scan_status
    file_obj.scan_result = merged
    if scan_status == "passed":
        file_obj.status = "available"
    else:
        file_obj.status = "quarantined"
        reason = merged.get("reason") if isinstance(merged, dict) else None
        file_obj.quarantine_reason = reason or f"scan failed ({scanner or service_name})"
    file_obj.updated_at = now
    file_obj.version = (file_obj.version or 1) + 1
    db.flush()
    actor = service_actor(service_name)
    write_audit(
        db,
        actor=actor,
        action="shared.file.scan",
        resource_type="file_object",
        resource_id=file_obj.id,
        store_id=file_obj.store_id,
        diff={"status": file_obj.status, "scan_status": file_obj.scan_status},
    )
    if scan_status == "passed":
        emit_event(
            db,
            event_type="shared.file.ready",
            producer="shared",
            aggregate_type="file",
            aggregate_id=file_obj.id,
            store_id=file_obj.store_id,
            version=file_obj.version,
            payload={
                "file_id": file_obj.id,
                "store_id": file_obj.store_id,
                "source_domain": file_obj.source_domain,
                "purpose": file_obj.purpose,
                "mime_type": file_obj.mime_type,
                "size_bytes": file_obj.size_bytes,
                "sha256": file_obj.sha256,
            },
            idempotency_key=f"shared.file.ready:{file_obj.id}:v{file_obj.version}",
        )
    else:
        emit_event(
            db,
            event_type="shared.file.quarantined",
            producer="shared",
            aggregate_type="file",
            aggregate_id=file_obj.id,
            store_id=file_obj.store_id,
            version=file_obj.version,
            payload={
                "file_id": file_obj.id,
                "store_id": file_obj.store_id,
                "source_domain": file_obj.source_domain,
                "purpose": file_obj.purpose,
                "reason": file_obj.quarantine_reason,
            },
            idempotency_key=f"shared.file.quarantined:{file_obj.id}:v{file_obj.version}",
        )
    return file_obj


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
