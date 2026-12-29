from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.adapters.platform import platform_stub
from app.auth import ActorContext, get_actor
from app.database import get_db
from app.envelope import ok
from app.errors import not_found
from app.services import listing as listing_service
from app.workers.tasks import enqueue_process

router = APIRouter(prefix="/api/v1/platform/approvals", tags=["platform-dev"])


class ApprovalActionBody(BaseModel):
    note: str | None = None


def _get_or_404(approval_id: str) -> dict:
    approval = platform_stub.get_approval(approval_id)
    if approval is None:
        raise not_found("PLATFORM_APPROVAL_NOT_FOUND", "审批不存在")
    return approval


@router.get("/{approval_id}")
def get_approval(
    request: Request,
    approval_id: str,
    actor: ActorContext = Depends(get_actor),
):
    approval = _get_or_404(approval_id)
    return ok(request, approval)


@router.post("/{approval_id}/actions/approve")
def approve_approval(
    request: Request,
    approval_id: str,
    background_tasks: BackgroundTasks,
    payload: ApprovalActionBody | None = Body(default=None),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
):
    _get_or_404(approval_id)
    note = payload.note if payload else None
    decided = platform_stub.decide_approval(
        approval_id,
        "approve",
        decided_by=actor.user_id,
        note=note,
    )
    if decided is None:
        raise not_found("PLATFORM_APPROVAL_NOT_FOUND", "审批不存在")
    result = listing_service.handle_approval_decision(
        db,
        approval_id,
        "approve",
        event_id=f"dev:{approval_id}:approve",
        decided_by=actor.user_id,
        note=note,
    )
    if result.get("status") == "approve" and result.get("record_id"):
        enqueue_process("listing", result["record_id"], background_tasks)
    return ok(request, decided)


@router.post("/{approval_id}/actions/reject")
def reject_approval(
    request: Request,
    approval_id: str,
    background_tasks: BackgroundTasks,
    payload: ApprovalActionBody | None = Body(default=None),
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
):
    _get_or_404(approval_id)
    note = payload.note if payload else None
    decided = platform_stub.decide_approval(
        approval_id,
        "reject",
        decided_by=actor.user_id,
        note=note,
    )
    if decided is None:
        raise not_found("PLATFORM_APPROVAL_NOT_FOUND", "审批不存在")
    listing_service.handle_approval_decision(
        db,
        approval_id,
        "reject",
        event_id=f"dev:{approval_id}:reject",
        decided_by=actor.user_id,
        note=note,
    )
    return ok(request, decided)
