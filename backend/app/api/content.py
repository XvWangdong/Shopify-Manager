from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext, require_perm
from app.database import get_db
from app.envelope import ok
from app.schemas import ContentDraftCreate, ContentDraftPatch, ContentPublishRequest
from app.services import content as content_service

router = APIRouter(prefix="/api/v1/product", tags=["product-content"])


@router.get("/products/{spu_id}/contents")
def list_product_contents(
    request: Request,
    spu_id: str,
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = content_service.list_contents(
        db,
        actor,
        spu_id,
        store_id=store_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return ok(request, data)


@router.post("/products/{spu_id}/contents", status_code=201)
def create_product_content(
    request: Request,
    spu_id: str,
    payload: ContentDraftCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = content_service.generate_draft(
        db,
        actor,
        spu_id,
        payload,
        agent_run_id=actor.agent_run_id,
    )
    return ok(request, data)


@router.get("/contents/{content_id}")
def get_content_detail(
    request: Request,
    content_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = content_service.get_content(db, actor, content_id)
    return ok(request, data)


@router.patch("/contents/{content_id}")
def patch_content_detail(
    request: Request,
    content_id: str,
    payload: ContentDraftPatch,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = content_service.patch_content(db, actor, content_id, payload)
    return ok(request, data)


@router.post("/contents/{content_id}/actions/check")
def check_content_action(
    request: Request,
    content_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = content_service.check_content(db, actor, content_id)
    return ok(request, data)


@router.post("/contents/{content_id}/actions/publish")
def publish_content_action(
    request: Request,
    content_id: str,
    payload: ContentPublishRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:publish")),
):
    data = content_service.publish_content(db, actor, content_id, payload)
    return ok(request, data)
