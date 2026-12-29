from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext, get_actor
from app.database import get_db
from app.envelope import ok, page_result
from app.shared.api.common import complete_idempotency, start_idempotency
from app.shared.context import (
    apply_rls_context,
    require_idempotency_key,
    require_shared_permission,
)
from app.shared.schemas import StoreCreate, StoreStatusAction, StoreUpdate
from app.shared.services.stores import (
    bootstrap_data,
    change_store_status,
    create_store,
    get_store,
    list_stores,
    store_to_dict,
    update_store,
)

router = APIRouter(tags=["shared"])


@router.get("/bootstrap")
def get_bootstrap(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    store_id: str | None = None,
    dictionary_types: str | None = None,
):
    apply_rls_context(db, actor)
    types = None
    if dictionary_types:
        types = [part.strip() for part in dictionary_types.split(",") if part.strip()]
    data = bootstrap_data(db, actor, store_id=store_id, dictionary_types=types)
    return ok(request, data)


@router.get("/stores")
def get_stores(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    rows, total = list_stores(db, actor, status=status, page=page, page_size=page_size)
    return ok(request, page_result([store_to_dict(row) for row in rows], page, page_size, total))


@router.get("/stores/{store_id}")
def get_store_detail(
    store_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
):
    apply_rls_context(db, actor)
    row = get_store(db, actor, store_id)
    return ok(request, store_to_dict(row))


@router.post("/stores", status_code=201)
def post_store(
    request: Request,
    payload: StoreCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    fingerprint_body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, fingerprint_body, key=key)
    if replayed is not None:
        return replayed
    try:
        store = create_store(db, actor, payload.model_dump())
        data = store_to_dict(store)
        complete_idempotency(
            db, record, response_status=201, data=data, resource_type="store", resource_id=store.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.patch("/stores/{store_id}")
def patch_store(
    store_id: str,
    request: Request,
    payload: StoreUpdate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    fingerprint_body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, fingerprint_body, key=key)
    if replayed is not None:
        return replayed
    try:
        store = update_store(db, actor, store_id, payload.model_dump(exclude_unset=True))
        data = store_to_dict(store)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="store", resource_id=store.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


def _store_action(
    store_id: str,
    action: str,
    payload: StoreStatusAction,
    request: Request,
    db: Session,
    actor: ActorContext,
    key: str,
):
    apply_rls_context(db, actor)
    record, replayed = start_idempotency(request, db, actor, payload.model_dump(mode="json"), key=key)
    if replayed is not None:
        return replayed
    try:
        store = change_store_status(db, actor, store_id, action, payload.model_dump())
        data = store_to_dict(store)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="store", resource_id=store.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.post("/stores/{store_id}/actions/disable")
def post_store_disable(
    store_id: str,
    request: Request,
    payload: StoreStatusAction,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    return _store_action(store_id, "disable", payload, request, db, actor, key)


@router.post("/stores/{store_id}/actions/enable")
def post_store_enable(
    store_id: str,
    request: Request,
    payload: StoreStatusAction,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    return _store_action(store_id, "enable", payload, request, db, actor, key)


@router.post("/stores/{store_id}/actions/archive")
def post_store_archive(
    store_id: str,
    request: Request,
    payload: StoreStatusAction,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    return _store_action(store_id, "archive", payload, request, db, actor, key)
