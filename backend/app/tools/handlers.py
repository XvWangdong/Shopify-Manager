from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from typing import Any

from app.database import SessionLocal
from app.errors import DomainError
from app.schemas import (
    ContentDraftCreate,
    ContentPublishRequest,
    CrawlConfirmRequest,
    CrawlTaskCreate,
    DueDiligenceAction,
    DueDiligenceCreate,
    ListingActionRequest,
    ListingPublishRequest,
    MediaSelectRequest,
    MediaSuggestRequest,
    MediaTaskCreate,
    SaveToLibraryRequest,
)
from app.tools.context import ToolContext
from app.tools.registry import product_tool


@contextmanager
def _db(ctx: ToolContext) -> Iterator[Any]:
    if ctx.db is not None:
        yield ctx.db
        return
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _pick(payload: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in payload and payload[key] is not None:
            return payload[key]
    return None


def _without(payload: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if k not in keys}


def _json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


def _unwrap_task(result: Any) -> Any:
    if isinstance(result, tuple) and result:
        return result[0]
    return result


def _resolve_dd(db: Any, due_diligence_id: Any) -> Any:
    from sqlalchemy import select

    from app.models import DueDiligence

    dd = None
    try:
        dd = db.get(DueDiligence, due_diligence_id)
    except Exception:
        dd = None
    if dd is None and due_diligence_id is not None:
        dd = db.scalar(select(DueDiligence).where(DueDiligence.code == str(due_diligence_id)))
    if dd is None:
        raise DomainError("PRODUCT_DD_NOT_FOUND", f"尽调不存在: {due_diligence_id}", 404)
    return dd


# ---- R0 read tools ----


@product_tool("product.search_candidates")
def search_candidates_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import candidates as candidates_service

    with _db(ctx) as db:
        return candidates_service.list_candidates(db, ctx.actor, **payload)


@product_tool("product.get_candidate")
def get_candidate_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import candidates as candidates_service

    candidate_id = _pick(payload, "candidate_id", "id")
    with _db(ctx) as db:
        return candidates_service.get_candidate(db, ctx.actor, candidate_id)


@product_tool("product.get_crawl_task")
def get_crawl_task_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import crawl as crawl_service

    task_id = _pick(payload, "task_id", "crawl_task_id", "id")
    with _db(ctx) as db:
        return crawl_service.get_task(db, ctx.actor, task_id)


@product_tool("product.list_crawl_preview")
def list_crawl_preview_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import crawl as crawl_service

    task_id = _pick(payload, "task_id", "crawl_task_id", "id")
    kwargs = _without(payload, "task_id", "crawl_task_id", "id")
    with _db(ctx) as db:
        return crawl_service.list_preview(db, ctx.actor, task_id, **kwargs)


@product_tool("product.search_due_diligences")
def search_due_diligences_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import due_diligence as dd_service

    with _db(ctx) as db:
        return dd_service.list_dd(db, ctx.actor, **payload)


@product_tool("product.get_due_diligence")
def get_due_diligence_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import due_diligence as dd_service

    due_diligence_id = _pick(payload, "due_diligence_id", "dd_id", "id")
    with _db(ctx) as db:
        return dd_service.get_dd(db, ctx.actor, due_diligence_id)


@product_tool("product.calculate_due_diligence")
def calculate_due_diligence_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import calc

    result = calc.calculate_dd(payload or {})
    return _json_safe(result)


@product_tool("product.get_dd_evidence")
def get_dd_evidence_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import due_diligence as dd_service

    due_diligence_id = _pick(payload, "due_diligence_id", "dd_id", "id")
    with _db(ctx) as db:
        return dd_service.evidence(db, ctx.actor, due_diligence_id)


@product_tool("product.search_products")
def search_products_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import catalog as catalog_service

    with _db(ctx) as db:
        return catalog_service.list_products(db, ctx.actor, **payload)


@product_tool("product.get_product")
def get_product_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import catalog as catalog_service

    spu_id = _pick(payload, "product_id", "spu_id", "id")
    with _db(ctx) as db:
        return catalog_service.get_product(db, ctx.actor, spu_id)


@product_tool("product.get_site_seo")
def get_site_seo_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import catalog as catalog_service

    store_id = _pick(payload, "store_id")
    with _db(ctx) as db:
        return catalog_service.get_site_seo(db, ctx.actor, store_id)


@product_tool("product.get_content")
def get_content_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import content as content_service

    content_id = _pick(payload, "content_id", "content_draft_id", "id")
    with _db(ctx) as db:
        return content_service.get_content(db, ctx.actor, content_id)


@product_tool("product.search_assets")
def search_assets_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import media as media_service

    with _db(ctx) as db:
        return media_service.list_assets(db, ctx.actor, **payload)


@product_tool("product.get_media_task")
def get_media_task_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import media as media_service

    task_id = _pick(payload, "task_id", "media_task_id", "id")
    with _db(ctx) as db:
        return media_service.get_task(db, ctx.actor, task_id)


@product_tool("product.precheck_listing_publish")
def precheck_listing_publish_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import listing as listing_service

    with _db(ctx) as db:
        return listing_service.precheck_listing(db, ctx.actor, payload)


@product_tool("product.get_listing")
def get_listing_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import listing as listing_service

    listing_id = _pick(payload, "listing_id", "id")
    with _db(ctx) as db:
        return listing_service.get_listing(db, ctx.actor, listing_id)


# ---- R1 auto tools ----


@product_tool("product.create_crawl_task")
def create_crawl_task_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import crawl as crawl_service

    req = CrawlTaskCreate.model_validate(payload)
    with _db(ctx) as db:
        result = crawl_service.create_task(
            db,
            ctx.actor,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )
        return _unwrap_task(result)


@product_tool("product.create_due_diligence")
def create_due_diligence_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import due_diligence as dd_service

    req = DueDiligenceCreate.model_validate(payload)
    with _db(ctx) as db:
        return dd_service.create_dd(
            db,
            ctx.actor,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.save_due_diligence_suggestion")
def save_due_diligence_suggestion_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import due_diligence as dd_service

    due_diligence_id = _pick(payload, "due_diligence_id", "dd_id", "id")
    suggestion = payload.get("suggestion") or {}
    agent_run_id = payload.get("agent_run_id") or ctx.agent_run_id
    with _db(ctx) as db:
        dd = _resolve_dd(db, due_diligence_id)
        return dd_service.save_ai_suggestion(
            db,
            ctx.actor,
            dd,
            suggestion,
            agent_run_id=agent_run_id,
        )


@product_tool("product.generate_content_draft")
def generate_content_draft_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import content as content_service

    product_id = _pick(payload, "product_id", "spu_id")
    req = ContentDraftCreate.model_validate(_without(payload, "product_id", "spu_id"))
    with _db(ctx) as db:
        return content_service.generate_draft(
            db,
            ctx.actor,
            product_id,
            req,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.check_content_draft")
def check_content_draft_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import content as content_service

    content_id = _pick(payload, "content_id", "content_draft_id", "id")
    with _db(ctx) as db:
        return content_service.check_content(db, ctx.actor, content_id)


@product_tool("product.suggest_media_params")
def suggest_media_params_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import media as media_service

    req = MediaSuggestRequest.model_validate(payload)
    with _db(ctx) as db:
        return media_service.ai_suggest(db, ctx.actor, req)


@product_tool("product.submit_media_gen_task")
def submit_media_gen_task_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import media as media_service

    req = MediaTaskCreate.model_validate(payload)
    with _db(ctx) as db:
        result = media_service.create_task(
            db,
            ctx.actor,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )
        return _unwrap_task(result)


@product_tool("product.cancel_crawl_task")
def cancel_crawl_task_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import crawl as crawl_service

    task_id = _pick(payload, "task_id", "crawl_task_id", "id")
    with _db(ctx) as db:
        return crawl_service.cancel_task(
            db,
            ctx.actor,
            task_id,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.cancel_media_task")
def cancel_media_task_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import media as media_service

    task_id = _pick(payload, "task_id", "media_task_id", "id")
    with _db(ctx) as db:
        return media_service.cancel_task(
            db,
            ctx.actor,
            task_id,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


# ---- R2 human_confirm tools ----


@product_tool("product.confirm_crawl_import")
def confirm_crawl_import_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import crawl as crawl_service

    task_id = _pick(payload, "task_id", "crawl_task_id", "id")
    req = CrawlConfirmRequest.model_validate(_without(payload, "task_id", "crawl_task_id", "id"))
    with _db(ctx) as db:
        return crawl_service.confirm_task(
            db,
            ctx.actor,
            task_id,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.save_due_diligence_to_library")
def save_due_diligence_to_library_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import due_diligence as dd_service

    due_diligence_id = _pick(payload, "due_diligence_id", "dd_id", "id")
    req = SaveToLibraryRequest.model_validate(_without(payload, "due_diligence_id", "dd_id", "id"))
    with _db(ctx) as db:
        return dd_service.save_to_library(
            db,
            ctx.actor,
            due_diligence_id,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.submit_due_diligence")
def submit_due_diligence_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import due_diligence as dd_service

    due_diligence_id = _pick(payload, "due_diligence_id", "dd_id", "id")
    req = DueDiligenceAction.model_validate(_without(payload, "due_diligence_id", "dd_id", "id"))
    with _db(ctx) as db:
        return dd_service.submit_dd(
            db,
            ctx.actor,
            due_diligence_id,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.publish_content")
def publish_content_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import content as content_service

    content_id = _pick(payload, "content_id", "content_draft_id", "id")
    req = ContentPublishRequest.model_validate(_without(payload, "content_id", "content_draft_id", "id"))
    with _db(ctx) as db:
        return content_service.publish_content(
            db,
            ctx.actor,
            content_id,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.select_media_candidate")
def select_media_candidate_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import media as media_service

    candidate_id = _pick(payload, "candidate_id", "media_candidate_id", "id")
    req = MediaSelectRequest.model_validate(
        _without(payload, "candidate_id", "media_candidate_id", "id")
    )
    with _db(ctx) as db:
        return media_service.select_candidate(
            db,
            ctx.actor,
            candidate_id,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.retry_listing_publish")
def retry_listing_publish_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import listing as listing_service

    listing_id = _pick(payload, "listing_id", "id")
    req = ListingActionRequest.model_validate(_without(payload, "listing_id", "id"))
    with _db(ctx) as db:
        return listing_service.retry_listing(
            db,
            ctx.actor,
            listing_id,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


@product_tool("product.request_unpublish_listing")
def request_unpublish_listing_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import listing as listing_service

    listing_id = _pick(payload, "listing_id", "id")
    req = ListingActionRequest.model_validate(_without(payload, "listing_id", "id"))
    with _db(ctx) as db:
        return listing_service.unpublish_listing(
            db,
            ctx.actor,
            listing_id,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )


# ---- R2 platform_approval tool ----


@product_tool("product.submit_listing_publish")
def submit_listing_publish_tool(ctx: ToolContext, payload: dict[str, Any]) -> Any:
    from app.services import listing as listing_service

    req = ListingPublishRequest.model_validate(payload)
    with _db(ctx) as db:
        return listing_service.publish_listings(
            db,
            ctx.actor,
            req,
            idempotency_key=ctx.idempotency_key,
            agent_run_id=ctx.agent_run_id,
        )
