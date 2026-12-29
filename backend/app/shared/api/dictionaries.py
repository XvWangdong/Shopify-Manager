from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.auth import ActorContext, get_actor
from app.database import get_db
from app.envelope import ok
from app.errors import DomainError
from app.shared.api.common import complete_idempotency, start_idempotency
from app.shared.context import (
    apply_rls_context,
    require_idempotency_key,
    require_shared_permission,
)
from app.shared.schemas import (
    DictionaryItemCreate,
    DictionaryItemUpdate,
    DictionaryTypeCreate,
)
from app.shared.services.dictionaries import (
    create_item,
    create_type,
    dictionary_etag,
    item_to_dict,
    list_items,
    list_types,
    type_to_dict,
    update_item,
)

router = APIRouter(tags=["shared"])


def _normalize_status_filter(status: str, actor: ActorContext) -> str:
    if status not in {"active", "disabled", "all"}:
        raise DomainError(
            "VALIDATION_ERROR",
            "status 仅支持 active/disabled/all",
            400,
            [{"field": "status", "reason": "invalid", "message": "status 仅支持 active/disabled/all"}],
        )
    if status == "all" and "platform:admin" not in actor.permissions:
        return "active"
    return status


@router.get("/dictionaries")
def get_dictionaries(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    status: str = "active",
):
    apply_rls_context(db, actor)
    normalized = _normalize_status_filter(status, actor)
    items = list_types(db, status=None if normalized == "all" else normalized)
    return ok(request, {"items": items, "total": len(items)})


@router.get("/dictionaries/{type_code}/items")
def get_dictionary_items(
    type_code: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    status: str = "active",
    q: str | None = None,
):
    apply_rls_context(db, actor)
    normalized = _normalize_status_filter(status, actor)
    data = list_items(db, type_code, status=normalized, q=q)
    etag = dictionary_etag(type_code, data["type"]["revision"])
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    return JSONResponse(
        content=ok(request, data),
        headers={"ETag": etag, "Cache-Control": "private, max-age=60"},
    )


@router.post("/dictionaries", status_code=201)
def post_dictionary_type(
    request: Request,
    payload: DictionaryTypeCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    record, replayed = start_idempotency(request, db, actor, payload.model_dump(mode="json"), key=key)
    if replayed is not None:
        return replayed
    try:
        row = create_type(db, actor, payload.model_dump())
        data = type_to_dict(row, item_count=0)
        complete_idempotency(
            db, record, response_status=201, data=data, resource_type="dictionary_type", resource_id=row.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.post("/dictionaries/{type_code}/items", status_code=201)
def post_dictionary_item(
    type_code: str,
    request: Request,
    payload: DictionaryItemCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    record, replayed = start_idempotency(request, db, actor, payload.model_dump(mode="json"), key=key)
    if replayed is not None:
        return replayed
    try:
        item = create_item(db, actor, type_code, payload.model_dump())
        data = item_to_dict(item)
        complete_idempotency(
            db, record, response_status=201, data=data, resource_type="dictionary_item", resource_id=item.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.patch("/dictionaries/{type_code}/items/{item_id}")
def patch_dictionary_item(
    type_code: str,
    item_id: str,
    request: Request,
    payload: DictionaryItemUpdate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    record, replayed = start_idempotency(request, db, actor, payload.model_dump(mode="json"), key=key)
    if replayed is not None:
        return replayed
    try:
        item = update_item(db, actor, type_code, item_id, payload.model_dump(exclude_unset=True))
        data = item_to_dict(item)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="dictionary_item", resource_id=item.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise
