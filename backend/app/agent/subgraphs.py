from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import select

from app.adapters import llm as llm_adapter
from app.agent.router import PAGE_TO_SUBGRAPH  # noqa: F401
from app.errors import DomainError, validation_error
from app.models import Candidate, DueDiligence
from app.schemas import ContentDraftCreate, ListingPublishRequest, MediaTaskCreate
from app.tools.context import ToolContext
from app.tools.registry import invoke_tool


def _json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def run_discovery(
    db: Any,
    actor: Any,
    payload: dict[str, Any],
    *,
    idempotency_key: str | None = None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    ctx = ToolContext(
        actor=actor,
        db=db,
        idempotency_key=idempotency_key,
        agent_run_id=agent_run_id,
    )
    task = invoke_tool("product.create_crawl_task", ctx, payload)
    status = task.get("status") if isinstance(task, dict) else getattr(task, "status", None)
    return {"subgraph": "discovery", "task": task, "status": status}


def _find_due_diligence(db: Any, due_diligence_id: Any) -> DueDiligence | None:
    if due_diligence_id is None:
        return None
    dd: DueDiligence | None = None
    try:
        dd = db.get(DueDiligence, due_diligence_id)
    except Exception:
        dd = None
    if dd is None:
        try:
            dd = db.scalar(select(DueDiligence).where(DueDiligence.code == str(due_diligence_id)))
        except Exception:
            dd = None
    return dd


def run_due_diligence_suggestion(
    db: Any,
    actor: Any,
    *,
    due_diligence_id: Any,
    force: bool = False,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    from app.services import due_diligence as dd_service

    dd = _find_due_diligence(db, due_diligence_id)
    if dd is None:
        raise DomainError(
            "PRODUCT_DD_NOT_FOUND",
            f"尽调不存在: {due_diligence_id}",
            404,
        )

    existing = getattr(dd, "ai_suggestion", None)
    if (
        isinstance(existing, dict)
        and existing.get("status") == "generated"
        and not force
    ):
        return {
            "subgraph": "due_diligence",
            "due_diligence_id": str(dd.id),
            "status": "generated",
            "ai_suggestion": existing,
        }

    candidate = db.get(Candidate, dd.candidate_id)
    if candidate is None:
        raise DomainError(
            "PRODUCT_CANDIDATE_NOT_FOUND",
            f"候选不存在: {dd.candidate_id}",
            404,
        )

    suggestion = llm_adapter.suggest_due_diligence(candidate, dd)
    saved = dd_service.save_ai_suggestion(
        db,
        actor,
        dd,
        suggestion,
        agent_run_id=agent_run_id,
    )

    ai_suggestion = getattr(dd, "ai_suggestion", None)
    if ai_suggestion is None:
        if isinstance(saved, dict):
            ai_suggestion = saved.get("ai_suggestion", saved)
        else:
            ai_suggestion = getattr(saved, "ai_suggestion", None)

    return {
        "subgraph": "due_diligence",
        "due_diligence_id": str(dd.id),
        "status": "generated",
        "ai_suggestion": ai_suggestion,
    }


def run_content_draft(
    db: Any,
    actor: Any,
    payload: dict[str, Any],
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    from app.services import content as content_service

    data = dict(payload or {})
    product_id = data.pop("product_id", None) or data.pop("spu_id", None)
    if not product_id:
        raise validation_error("缺少 product_id")
    req = ContentDraftCreate.model_validate(data)
    draft = content_service.generate_draft(
        db,
        actor,
        product_id,
        req,
        agent_run_id=agent_run_id,
    )
    return {"subgraph": "content_draft", "content": draft}


def run_asset_generation(
    db: Any,
    actor: Any,
    payload: dict[str, Any],
    *,
    idempotency_key: str | None = None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    from app.services import media as media_service

    req = MediaTaskCreate.model_validate(payload or {})
    result = media_service.create_task(
        db,
        actor,
        req,
        idempotency_key=idempotency_key,
        agent_run_id=agent_run_id,
    )
    if isinstance(result, tuple) and len(result) == 2:
        task, created = result
    else:
        task, created = result, False
    return {"subgraph": "asset_generation", "task": task, "created": created}


def run_listing_publish(
    db: Any,
    actor: Any,
    payload: dict[str, Any],
    *,
    idempotency_key: str | None = None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    from app.services import listing as listing_service

    req = ListingPublishRequest.model_validate(payload or {})
    if req.items and len(req.items) > 1:
        raise validation_error("Agent 上架仅支持单店铺；批量请由页面 API 发起")
    result = listing_service.publish_listings(
        db,
        actor,
        req,
        idempotency_key=idempotency_key or f"agent:{agent_run_id}",
    )
    return {"subgraph": "listing_publish", "result": result}


def execute_subgraph(
    db: Any,
    actor: Any,
    subgraph: str,
    input_data: dict[str, Any] | None,
    *,
    agent_run_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    data = dict(input_data or {})
    if subgraph == "discovery":
        return run_discovery(
            db,
            actor,
            data,
            idempotency_key=idempotency_key,
            agent_run_id=agent_run_id,
        )
    if subgraph == "due_diligence":
        due_diligence_id = data.get("due_diligence_id") or data.get("dd_id") or data.get("id")
        return run_due_diligence_suggestion(
            db,
            actor,
            due_diligence_id=due_diligence_id,
            force=bool(data.get("force", False)),
            agent_run_id=agent_run_id,
        )
    if subgraph == "content_draft":
        return run_content_draft(db, actor, data, agent_run_id=agent_run_id)
    if subgraph == "asset_generation":
        return run_asset_generation(
            db,
            actor,
            data,
            idempotency_key=idempotency_key,
            agent_run_id=agent_run_id,
        )
    if subgraph == "listing_publish":
        return run_listing_publish(
            db,
            actor,
            data,
            idempotency_key=idempotency_key,
            agent_run_id=agent_run_id,
        )
    raise DomainError("AGENT_SUBGRAPH_NOT_FOUND", f"未知子图: {subgraph}", 404)
