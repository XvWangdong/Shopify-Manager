from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext, require_perm
from app.database import get_db
from app.envelope import ok
from app.schemas import (
    BatchIdsRequest,
    CandidateTransferRequest,
    ManualReviewRequest,
    MarkDuplicateRequest,
)
from app.services import candidates as candidates_service

router = APIRouter(prefix="/api/v1/product", tags=["product-candidates"])


class BatchMarkDuplicateBody(BatchIdsRequest):
    note: str | None = None


@router.get("/candidates")
def get_candidates(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    status: str | None = None,
    source_type: str | None = None,
    category: str | None = None,
    confidence_min: Decimal | None = Query(default=None),
    confidence_max: Decimal | None = Query(default=None),
    q: str | None = None,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    data = candidates_service.list_candidates(
        db,
        actor,
        status=status,
        source_type=source_type,
        category=category,
        confidence_min=confidence_min,
        confidence_max=confidence_max,
        q=q,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return ok(request, data)


@router.get("/candidates/summary")
def get_candidates_summary(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    source_type: str | None = None,
    category: str | None = None,
    confidence_min: Decimal | None = Query(default=None),
    confidence_max: Decimal | None = Query(default=None),
    q: str | None = None,
):
    data = candidates_service.summary(
        db,
        actor,
        source_type=source_type,
        category=category,
        confidence_min=confidence_min,
        confidence_max=confidence_max,
        q=q,
    )
    return ok(request, data)


@router.post("/candidates/actions/batch-transfer-dd")
def post_candidates_batch_transfer(
    request: Request,
    payload: BatchIdsRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    results = candidates_service.batch_transfer_to_dd(db, actor, payload)
    return ok(request, {"results": results})


@router.post("/candidates/actions/batch-mark-duplicate")
def post_candidates_batch_mark_duplicate(
    request: Request,
    payload: BatchMarkDuplicateBody,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    results = candidates_service.batch_mark_duplicate(db, actor, payload, note=payload.note)
    return ok(request, {"results": results})


@router.get("/candidates/{candidate_id}")
def get_candidate(
    candidate_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    return ok(request, candidates_service.get_candidate(db, actor, candidate_id))


@router.post("/candidates/{candidate_id}/actions/transfer-to-dd")
def post_candidate_transfer_to_dd(
    candidate_id: str,
    request: Request,
    payload: CandidateTransferRequest | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    data = candidates_service.transfer_to_dd(
        db, actor, candidate_id, payload or CandidateTransferRequest()
    )
    return ok(request, data)


@router.post("/candidates/{candidate_id}/actions/request-manual-review")
def post_candidate_request_manual_review(
    candidate_id: str,
    request: Request,
    payload: ManualReviewRequest | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = candidates_service.request_manual_review(
        db, actor, candidate_id, payload or ManualReviewRequest()
    )
    return ok(request, data)


@router.post("/candidates/{candidate_id}/actions/mark-duplicate")
def post_candidate_mark_duplicate(
    candidate_id: str,
    request: Request,
    payload: MarkDuplicateRequest | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    data = candidates_service.mark_duplicate(db, actor, candidate_id, payload or MarkDuplicateRequest())
    return ok(request, data)


@router.get("/candidates/{candidate_id}/raw-artifacts")
def get_candidate_raw_artifacts(
    candidate_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    artifacts = candidates_service.raw_artifacts(db, actor, candidate_id)
    return ok(request, {"items": artifacts, "artifacts": artifacts})
