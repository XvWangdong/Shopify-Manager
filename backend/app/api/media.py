from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Header, Query, Request, Response
from sqlalchemy.orm import Session

from app.auth import ActorContext, require_perm
from app.database import get_db
from app.envelope import ok
from app.schemas import (
    AssetPatch,
    AssetRegisterRequest,
    MediaDraftCreate,
    MediaRejectRequest,
    MediaSelectRequest,
    MediaSuggestRequest,
    MediaTaskCreate,
)
from app.services import media as media_service
from app.workers.tasks import enqueue_process

router = APIRouter(prefix="/api/v1/product", tags=["product-media"])


@router.get("/assets")
def list_assets(
    request: Request,
    store_id: str | None = Query(default=None),
    asset_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    spu_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = media_service.list_assets(
        db,
        actor,
        store_id=store_id,
        asset_type=asset_type,
        source=source,
        spu_id=spu_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return ok(request, data)


@router.post("/assets", status_code=201)
def register_asset(
    request: Request,
    payload: AssetRegisterRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = media_service.register_asset(db, actor, payload)
    return ok(request, data)


@router.patch("/assets/{asset_id}")
def patch_asset(
    request: Request,
    asset_id: str,
    payload: AssetPatch,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = media_service.patch_asset(db, actor, asset_id, payload)
    return ok(request, data)


@router.get("/media-gen/drafts")
def list_media_drafts(
    request: Request,
    spu_id: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = media_service.list_drafts(db, actor, spu_id=spu_id, store_id=store_id)
    return ok(request, data)


@router.post("/media-gen/drafts")
def create_media_draft(
    request: Request,
    payload: MediaDraftCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = media_service.create_draft(db, actor, payload)
    return ok(request, data)


@router.get("/media-gen/drafts/{draft_id}")
def get_media_draft(
    request: Request,
    draft_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = media_service.get_draft(db, actor, draft_id)
    return ok(request, data)


@router.post("/media-gen/tasks", status_code=202)
def create_media_task(
    request: Request,
    payload: MediaTaskCreate,
    background_tasks: BackgroundTasks,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    task, created = media_service.create_task(
        db,
        actor,
        payload,
        idempotency_key=idempotency_key,
        agent_run_id=actor.agent_run_id,
    )
    if created:
        enqueue_process("media", task["id"], background_tasks)
    data = {
        **task,
        "task_id": task["id"],
        "poll_url": f"/api/v1/product/media-gen/tasks/{task['id']}",
    }
    return ok(request, data)


@router.get("/media-gen/tasks")
def list_media_tasks(
    request: Request,
    spu_id: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = media_service.list_tasks(
        db,
        actor,
        spu_id=spu_id,
        store_id=store_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return ok(request, data)


@router.get("/media-gen/tasks/{task_id}")
def get_media_task(
    request: Request,
    task_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = media_service.get_task(db, actor, task_id)
    return ok(request, data)


@router.post("/media-gen/tasks/{task_id}/actions/cancel")
def cancel_media_task(
    request: Request,
    task_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = media_service.cancel_task(db, actor, task_id)
    return ok(request, data)


@router.delete("/media-gen/tasks/{task_id}", status_code=204)
def delete_media_task(
    task_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    media_service.delete_task(db, actor, task_id)
    return Response(status_code=204)


@router.post("/media-gen/candidates/{candidate_id}/actions/retry")
def retry_media_candidate(
    request: Request,
    candidate_id: str,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = media_service.retry_candidate(db, actor, candidate_id)
    return ok(request, data)


@router.post("/media-gen/candidates/{candidate_id}/actions/reject")
def reject_media_candidate(
    request: Request,
    candidate_id: str,
    payload: MediaRejectRequest | None = Body(default=None),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = media_service.reject_candidate(db, actor, candidate_id, payload)
    return ok(request, data)


@router.post("/media-gen/candidates/{candidate_id}/actions/select")
def select_media_candidate(
    request: Request,
    candidate_id: str,
    payload: MediaSelectRequest | None = Body(default=None),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:asset_select")),
):
    data = media_service.select_candidate(db, actor, candidate_id, payload or MediaSelectRequest())
    return ok(request, data)


@router.post("/media-gen/ai-suggest")
def media_ai_suggest(
    request: Request,
    payload: MediaSuggestRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    data = media_service.ai_suggest(db, actor, payload)
    return ok(request, data)
