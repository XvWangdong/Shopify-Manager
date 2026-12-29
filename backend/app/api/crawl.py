from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from app.auth import ActorContext, require_perm
from app.database import get_db
from app.envelope import ok
from app.schemas import CrawlConfirmRequest, CrawlTaskCreate, CrawlTemplateCreate
from app.services import crawl as crawl_service
from app.workers.tasks import enqueue_process

router = APIRouter(prefix="/api/v1/product", tags=["product-crawl"])


def process_crawl_task(task_id: str) -> None:
    crawl_service.process_task(task_id)


@router.get("/crawl-templates")
def get_crawl_templates(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    source_type: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    data = crawl_service.list_templates(
        db, actor, source_type=source_type, q=q, page=page, page_size=page_size
    )
    return ok(request, data)


@router.post("/crawl-templates", status_code=201)
def post_crawl_template(
    request: Request,
    payload: CrawlTemplateCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    return ok(request, crawl_service.create_template(db, actor, payload))


@router.delete("/crawl-templates/{template_id}")
def delete_crawl_template(
    template_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    crawl_service.delete_template(db, actor, template_id)
    return Response(status_code=204)


@router.post("/crawl-tasks", status_code=202)
def post_crawl_task(
    request: Request,
    payload: CrawlTaskCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    task, created = crawl_service.create_task(
        db, actor, payload, idempotency_key=idempotency_key, agent_run_id=actor.agent_run_id
    )
    if created:
        enqueue_process("crawl", task["id"], background_tasks)
    data = {
        "task_id": task["id"],
        "id": task["id"],
        "code": task["code"],
        "status": task["status"],
        "stage": task.get("stage"),
        "poll_url": task.get("poll_url") or f"/api/v1/product/crawl-tasks/{task['id']}",
    }
    return ok(request, data)


@router.get("/crawl-tasks")
def get_crawl_tasks(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    source_type: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    data = crawl_service.list_tasks(
        db, actor, source_type=source_type, status=status, page=page, page_size=page_size
    )
    return ok(request, data)


@router.get("/crawl-tasks/{task_id}")
def get_crawl_task(
    task_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    return ok(request, crawl_service.get_task(db, actor, task_id))


@router.get("/crawl-tasks/{task_id}/preview")
def get_crawl_task_preview(
    task_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    decision: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    data = crawl_service.list_preview(
        db, actor, task_id, decision=decision, page=page, page_size=page_size
    )
    return ok(request, data)


@router.post("/crawl-tasks/{task_id}/actions/confirm")
def post_crawl_task_confirm(
    task_id: str,
    request: Request,
    payload: CrawlConfirmRequest | None = None,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    data = crawl_service.confirm_task(
        db, actor, task_id, payload or CrawlConfirmRequest(), idempotency_key=idempotency_key
    )
    return ok(request, data)


@router.post("/crawl-tasks/{task_id}/actions/cancel")
def post_crawl_task_cancel(
    task_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    return ok(request, crawl_service.cancel_task(db, actor, task_id))


@router.post("/crawl-tasks/{task_id}/actions/discard")
def post_crawl_task_discard(
    task_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    return ok(request, crawl_service.discard_task(db, actor, task_id))


@router.get("/crawl-tasks/{task_id}/raw-artifacts")
def get_crawl_task_raw_artifacts(
    task_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    artifacts = crawl_service.list_raw_artifacts(db, actor, task_id)
    return ok(request, {"items": artifacts, "artifacts": artifacts})
