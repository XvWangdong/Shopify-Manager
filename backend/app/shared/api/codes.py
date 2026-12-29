from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import get_db
from app.envelope import dt_str, ok, page_result
from app.errors import not_found
from app.shared.context import (
    apply_rls_context,
    get_internal_service,
    require_shared_permission,
)
from app.shared.models import CodeSequence, CodeSequenceCounter
from app.shared.schemas import CodeReserveRequest
from app.shared.services.codes import reserve_code

router = APIRouter(tags=["shared"])
internal_router = APIRouter(tags=["shared-internal"])


def _sequence_to_dict(row: CodeSequence, counter_count: int) -> dict:
    return {
        "id": row.id,
        "domain": row.domain,
        "code_type": row.code_type,
        "prefix": row.prefix,
        "code_template": row.code_template,
        "width": row.width,
        "step": row.step,
        "scope_policy": row.scope_policy,
        "status": row.status,
        "description": row.description,
        "version": row.version,
        "created_at": dt_str(row.created_at),
        "updated_at": dt_str(row.updated_at),
        "counter_count": counter_count,
    }


def _counter_to_dict(row: CodeSequenceCounter) -> dict:
    return {
        "id": row.id,
        "sequence_id": row.sequence_id,
        "scope_key": row.scope_key,
        "next_value": row.next_value,
        "version": row.version,
        "created_at": dt_str(row.created_at),
        "updated_at": dt_str(row.updated_at),
    }


@router.get("/codes/sequences")
def get_code_sequences(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    domain: str | None = None,
    code_type: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    query = db.query(CodeSequence)
    if domain:
        query = query.filter(CodeSequence.domain == domain)
    if code_type:
        query = query.filter(CodeSequence.code_type == code_type)
    if status:
        query = query.filter(CodeSequence.status == status)
    total = query.count()
    rows = (
        query.order_by(CodeSequence.domain.asc(), CodeSequence.code_type.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = []
    for row in rows:
        count = (
            db.query(CodeSequenceCounter)
            .filter(CodeSequenceCounter.sequence_id == row.id)
            .count()
        )
        items.append(_sequence_to_dict(row, count))
    return ok(request, page_result(items, page, page_size, total))


@router.get("/codes/sequences/{sequence_id}/counters")
def get_code_sequence_counters(
    sequence_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    scope_key: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    sequence = db.get(CodeSequence, sequence_id)
    if sequence is None:
        raise not_found("SHARED_CODE_SEQUENCE_NOT_FOUND", "编号序列不存在")
    query = db.query(CodeSequenceCounter).filter(CodeSequenceCounter.sequence_id == sequence_id)
    if scope_key is not None:
        query = query.filter(CodeSequenceCounter.scope_key == scope_key)
    total = query.count()
    rows = (
        query.order_by(CodeSequenceCounter.scope_key.asc(), CodeSequenceCounter.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return ok(request, page_result([_counter_to_dict(row) for row in rows], page, page_size, total))


@internal_router.post("/internal/codes/reserve")
def post_internal_codes_reserve(
    request: Request,
    payload: CodeReserveRequest,
    db: Session = Depends(get_db),
    service_name: str = Depends(get_internal_service),
):
    _ = service_name
    results = reserve_code(
        db,
        payload.domain,
        payload.code_type,
        store_id=payload.store_id,
        scope_key=payload.scope_key,
        count=payload.count,
    )
    db.commit()
    items = [
        {
            "domain": item.domain,
            "code_type": item.code_type,
            "scope_key": item.scope_key,
            "value": item.value,
            "formatted": item.formatted,
        }
        for item in results
    ]
    return ok(request, {"items": items})
