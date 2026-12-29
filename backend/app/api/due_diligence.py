from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from app.auth import ActorContext, require_perm
from app.database import get_db
from app.envelope import ok
from app.errors import DomainError
from app.schemas import (
    DueDiligenceAction,
    DueDiligenceCreate,
    DueDiligenceDraft,
    DueDiligencePatch,
    GenerateAiRequest,
    ReturnToCandidateRequest,
    SaveToLibraryRequest,
)
from app.services import due_diligence as dd_service

router = APIRouter(prefix="/api/v1/product", tags=["product-due-diligence"])


@router.get("/due-diligences")
def get_due_diligences(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    status: str | None = None,
    candidate_id: str | None = None,
    q: str | None = None,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    data = dd_service.list_dd(
        db,
        actor,
        status=status,
        candidate_id=candidate_id,
        q=q,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return ok(request, data)


@router.get("/due-diligences/summary")
def get_due_diligences_summary(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    q: str | None = None,
):
    return ok(request, dd_service.summary_dd(db, actor, q=q))


@router.post("/due-diligences")
def post_due_diligence(
    request: Request,
    payload: DueDiligenceCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    return ok(request, dd_service.create_dd(db, actor, payload))


@router.get("/due-diligences/{dd_id}")
def get_due_diligence(
    dd_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    return ok(request, dd_service.get_dd(db, actor, dd_id))


@router.patch("/due-diligences/{dd_id}")
def patch_due_diligence(
    dd_id: str,
    request: Request,
    payload: DueDiligencePatch,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    return ok(request, dd_service.patch_dd(db, actor, dd_id, payload))


@router.post("/due-diligences/{dd_id}/actions/generate-ai")
def post_due_diligence_generate_ai(
    dd_id: str,
    request: Request,
    response: Response,
    payload: GenerateAiRequest | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    payload = payload or GenerateAiRequest()
    dd = dd_service.resolve_dd(db, actor, dd_id)
    force = bool(payload.force)
    if not force and dd.ai_suggestion:
        return ok(
            request,
            {"run_id": None, "status": "existing", "ai_suggestion": dd.ai_suggestion},
        )
    try:
        from app.adapters.agent_runtime import agent_runtime_stub
    except ImportError as exc:
        raise DomainError("DEPENDENCY_UNAVAILABLE", "Agent 运行时不可用", 503) from exc
    try:
        run = agent_runtime_stub.create_direct_run(
            actor=actor,
            agent="product",
            subgraph="due_diligence",
            input_data={"due_diligence_id": dd.id, "force": force},
            idempotency_key=idempotency_key or f"generate_ai:{dd.id}",
        )
    except DomainError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DomainError("DEPENDENCY_UNAVAILABLE", f"Agent 运行时调用失败：{exc}", 503) from exc
    run_id = run.get("run_id")
    data = {
        "run_id": run_id,
        "task_id": run.get("task_id") or run_id,
        "status": run.get("status") or "queued",
        "poll_url": run.get("poll_url") or f"/api/v1/agent/runs/{run_id}",
    }
    if response is not None:
        response.status_code = 202
    return ok(request, data)


@router.post("/due-diligences/{dd_id}/actions/save-draft")
def post_due_diligence_save_draft(
    dd_id: str,
    request: Request,
    payload: DueDiligenceDraft | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    data = dd_service.save_draft(db, actor, dd_id, payload or DueDiligenceDraft())
    return ok(request, data)


@router.post("/due-diligences/{dd_id}/actions/submit")
def post_due_diligence_submit(
    dd_id: str,
    request: Request,
    payload: DueDiligenceAction | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    data = dd_service.submit_dd(db, actor, dd_id, payload or DueDiligenceAction())
    return ok(request, data)


@router.post("/due-diligences/{dd_id}/actions/return-to-candidate")
def post_due_diligence_return_to_candidate(
    dd_id: str,
    request: Request,
    payload: ReturnToCandidateRequest | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    data = dd_service.return_to_candidate(
        db, actor, dd_id, payload or ReturnToCandidateRequest()
    )
    return ok(request, data)


@router.post("/due-diligences/{dd_id}/actions/save-to-library")
def post_due_diligence_save_to_library(
    dd_id: str,
    request: Request,
    payload: SaveToLibraryRequest | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    data = dd_service.save_to_library(db, actor, dd_id, payload or SaveToLibraryRequest())
    return ok(request, data)


@router.post("/due-diligences/{dd_id}/actions/adopt-suggested-price")
def post_due_diligence_adopt_suggested_price(
    dd_id: str,
    request: Request,
    payload: DueDiligenceAction | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:dd")),
):
    data = dd_service.adopt_suggested_price(db, actor, dd_id, payload or DueDiligenceAction())
    return ok(request, data)


@router.get("/due-diligences/{dd_id}/evidence")
def get_due_diligence_evidence(
    dd_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    return ok(request, dd_service.evidence(db, actor, dd_id))
