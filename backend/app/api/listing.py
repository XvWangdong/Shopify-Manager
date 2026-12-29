from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Header, Query, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext, require_perm
from app.database import get_db
from app.envelope import ok
from app.schemas import ListingActionRequest, ListingPublishRequest
from app.services import listing as listing_service
from app.workers.tasks import enqueue_process

router = APIRouter(prefix="/api/v1/product", tags=["product-listing"])


@router.get("/listings")
def list_listings(
    request: Request,
    spu_ids: str | None = Query(default=None),
    q: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = listing_service.list_listings(
        db,
        actor,
        spu_ids=spu_ids,
        q=q,
        store_id=store_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return ok(request, data)


@router.post("/listings/publish")
def publish_listings(
    request: Request,
    payload: ListingPublishRequest,
    background_tasks: BackgroundTasks,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:listing")),
):
    data = listing_service.publish_listings(
        db,
        actor,
        payload,
        idempotency_key=idempotency_key,
    )
    for result in data.get("results", []):
        if result.get("status") == "queued" and result.get("record_id"):
            enqueue_process("listing", result["record_id"], background_tasks)
    return ok(request, data)


@router.get("/listings/{listing_id}")
def get_listing_detail(
    request: Request,
    listing_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = listing_service.get_listing(db, actor, listing_id)
    return ok(request, data)


@router.post("/listings/{listing_id}/actions/retry")
def retry_listing(
    request: Request,
    listing_id: str,
    background_tasks: BackgroundTasks,
    payload: ListingActionRequest | None = Body(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:listing")),
):
    data = listing_service.retry_listing(
        db,
        actor,
        listing_id,
        payload or ListingActionRequest(),
        idempotency_key=idempotency_key,
    )
    record = data.get("record") or {}
    if record.get("status") == "queued" and record.get("id"):
        enqueue_process("listing", record["id"], background_tasks)
    return ok(request, data)


@router.post("/listings/{listing_id}/actions/unpublish")
def unpublish_listing(
    request: Request,
    listing_id: str,
    background_tasks: BackgroundTasks,
    payload: ListingActionRequest | None = Body(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:listing")),
):
    data = listing_service.unpublish_listing(
        db,
        actor,
        listing_id,
        payload or ListingActionRequest(),
        idempotency_key=idempotency_key,
    )
    record = data.get("record") or {}
    if record.get("status") == "queued" and record.get("id"):
        enqueue_process("listing", record["id"], background_tasks)
    return ok(request, data)


@router.get("/listings/{listing_id}/records")
def list_listing_records(
    request: Request,
    listing_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = listing_service.list_records(db, actor, listing_id, page=page, page_size=page_size)
    return ok(request, data)
