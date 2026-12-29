from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import get_db
from app.envelope import dt_str, ok, page_result
from app.shared.context import (
    apply_rls_context,
    get_internal_service,
    require_shared_permission,
)
from app.shared.schemas import InternalAuditLogCreate
from app.shared.services.audit import audit_to_dict, list_audit_logs, write_audit

router = APIRouter(tags=["shared"])
internal_router = APIRouter(tags=["shared-internal"])


@router.get("/audit-logs")
def get_audit_logs(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:audit_read")),
    actor_id: str | None = None,
    actor_type: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    store_id: str | None = None,
    result: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    rows, total = list_audit_logs(
        db,
        actor,
        actor_id=actor_id,
        actor_type=actor_type,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        store_id=store_id,
        result=result,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return ok(request, page_result([audit_to_dict(row) for row in rows], page, page_size, total))


@internal_router.post("/internal/audit-logs", status_code=201)
def post_internal_audit_log(
    request: Request,
    payload: InternalAuditLogCreate,
    db: Session = Depends(get_db),
    service_name: str = Depends(get_internal_service),
):
    from app.auth import ActorContext as _ActorContext

    actor = _ActorContext(
        user_id=payload.actor_id or service_name,
        roles=frozenset({"service"}),
        permissions=frozenset(),
        source=payload.actor_type,  # type: ignore[arg-type]
        request_id=payload.request_id or getattr(request.state, "request_id", ""),
        trace_id=payload.trace_id or getattr(request.state, "trace_id", ""),
    )
    row = write_audit(
        db,
        actor=actor,
        action=payload.action,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        store_id=payload.store_id,
        result=payload.result,
        reason_code=payload.reason_code,
        diff=payload.diff,
        actor_name=payload.actor_name or service_name,
        request_id=payload.request_id,
        trace_id=payload.trace_id,
        ip=payload.ip,
        user_agent=payload.user_agent,
    )
    db.commit()
    return ok(request, {"id": row.id, "created_at": dt_str(row.created_at)})
