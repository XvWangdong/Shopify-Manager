from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.auth import ActorContext, get_actor
from app.database import get_db
from app.envelope import ok
from app.errors import DomainError
from app.shared.api.common import complete_idempotency, start_idempotency
from app.shared.context import (
    apply_rls_context,
    get_internal_service,
    require_idempotency_key,
    service_actor,
)
from app.shared.schemas import (
    FileCompleteRequest,
    FileDeleteRequest,
    FileLinkCreateRequest,
    FilePresignRequest,
    FileScanResultRequest,
)
from app.shared.services.audit import write_denied_audit
from app.shared.services.files import (
    apply_scan_result,
    complete_file_upload,
    delete_file,
    direct_upload_file,
    file_to_dict,
    get_file,
    link_file,
    link_to_dict,
    presign_file_upload,
    unlink_file,
)

router = APIRouter(tags=["shared"])
internal_router = APIRouter(tags=["shared-internal"])


@router.post("/files/presign")
def post_files_presign(
    request: Request,
    payload: FilePresignRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, body, key=key)
    if replayed is not None:
        return replayed
    try:
        data = presign_file_upload(db, actor, body)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="file_object", resource_id=data["file_id"]
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.post("/files/complete")
def post_files_complete(
    request: Request,
    payload: FileCompleteRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, body, key=key)
    if replayed is not None:
        return replayed
    try:
        file_obj = complete_file_upload(db, actor, payload.file_id, sha256=payload.sha256)
        data = file_to_dict(file_obj)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="file_object", resource_id=file_obj.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.post("/files", status_code=201)
async def post_files_multipart(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    idempotency_header: str | None = Header(default=None, alias="Idempotency-Key"),
    file: UploadFile = File(...),
    purpose: str = Form(...),
    store_id: str | None = Form(None),
    is_shared: bool = Form(False),
    ref_domain: str | None = Form(None),
    ref_entity_type: str | None = Form(None),
    ref_entity_id: str | None = Form(None),
    ref_role: str | None = Form(None),
    idempotency_key: str | None = Form(None),
):
    apply_rls_context(db, actor)
    key = (idempotency_header or idempotency_key or "").strip()
    if not key:
        raise DomainError(
            "VALIDATION_ERROR",
            "Idempotency-Key 必填",
            400,
            [{"field": "Idempotency-Key", "reason": "required", "message": "Idempotency-Key 必填"}],
        )
    if len(key) > 128:
        raise DomainError(
            "VALIDATION_ERROR",
            "Idempotency-Key 过长",
            400,
            [{"field": "Idempotency-Key", "reason": "too_long", "message": "Idempotency-Key 最长 128 字符"}],
        )
    if any([ref_domain, ref_entity_type, ref_entity_id]) and not all([ref_domain, ref_entity_type, ref_entity_id]):
        raise DomainError(
            "VALIDATION_ERROR",
            "ref 字段必须同时提供 domain/entity_type/entity_id",
            400,
            [{"field": "ref", "reason": "incomplete", "message": "ref 字段不完整"}],
        )
    ref = None
    if ref_domain and ref_entity_type and ref_entity_id:
        ref = {
            "domain": ref_domain,
            "entity_type": ref_entity_type,
            "entity_id": ref_entity_id,
            "role": ref_role or "attachment",
        }
    content = await file.read()
    filename = file.filename or ""
    mime_type = file.content_type or ""
    fingerprint_body = {
        "filename": filename,
        "mime_type": mime_type,
        "purpose": purpose,
        "store_id": store_id,
        "is_shared": bool(is_shared),
        "ref": ref,
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    record, replayed = start_idempotency(request, db, actor, fingerprint_body, key=key)
    if replayed is not None:
        return replayed
    try:
        file_obj = direct_upload_file(
            db,
            actor,
            filename=filename,
            mime_type=mime_type,
            content=content,
            purpose=purpose,
            store_id=store_id,
            is_shared=is_shared,
            ref=ref,
        )
        data = file_to_dict(file_obj)
        complete_idempotency(
            db, record, response_status=201, data=data, resource_type="file_object", resource_id=file_obj.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.get("/files/{file_id}")
def get_file_detail(
    file_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    download: bool = Query(False),
):
    apply_rls_context(db, actor)
    data = get_file(db, actor, file_id, download=download)
    db.commit()
    return ok(request, data)


@router.post("/files/{file_id}/actions/delete")
def post_file_delete(
    file_id: str,
    request: Request,
    payload: FileDeleteRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, body, key=key)
    if replayed is not None:
        return replayed
    try:
        file_obj = delete_file(
            db,
            actor,
            file_id,
            reason=payload.reason,
            version=payload.version,
            force=payload.force,
        )
        data = file_to_dict(file_obj)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="file_object", resource_id=file_obj.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@internal_router.post("/internal/files/{file_id}/links", status_code=201)
def post_internal_file_link(
    file_id: str,
    request: Request,
    payload: FileLinkCreateRequest,
    db: Session = Depends(get_db),
    service_name: str = Depends(get_internal_service),
):
    if payload.domain != service_name:
        write_denied_audit(
            actor=service_actor(service_name),
            action="shared.file.link",
            resource_type="file_object",
            resource_id=file_id,
            reason_code="FORBIDDEN",
        )
        raise DomainError("FORBIDDEN", "服务无权关联其他域的文件", 403)
    try:
        link = link_file(
            db,
            actor=service_actor(service_name),
            file_id=file_id,
            domain=payload.domain,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            role=payload.role,
            store_id=payload.store_id,
        )
        db.commit()
        return ok(request, {"link": link_to_dict(link)})
    except Exception:
        db.rollback()
        raise


@internal_router.delete("/internal/files/{file_id}/links/{link_id}")
def delete_internal_file_link(
    file_id: str,
    link_id: str,
    db: Session = Depends(get_db),
    service_name: str = Depends(get_internal_service),
):
    try:
        unlink_file(db, service_name=service_name, file_id=file_id, link_id=link_id)
        db.commit()
        return Response(status_code=204)
    except Exception:
        db.rollback()
        raise


@internal_router.post("/internal/files/{file_id}/scan-result")
def post_internal_scan_result(
    file_id: str,
    request: Request,
    payload: FileScanResultRequest,
    db: Session = Depends(get_db),
    service_name: str = Depends(get_internal_service),
):
    try:
        file_obj = apply_scan_result(
            db,
            service_name=service_name,
            file_id=file_id,
            scan_status=payload.scan_status,
            scan_result=payload.scan_result,
            scanner=payload.scanner,
        )
        db.commit()
        return ok(request, file_to_dict(file_obj))
    except Exception:
        db.rollback()
        raise
