from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.crawl import ADAPTERS, get_adapter
from app.auth import ActorContext, ensure_site_access
from app.config import settings
from app.database import SessionLocal
from app.envelope import dec_str, dt_str, page_result
from app.errors import DomainError, not_found
from app.models import (
    Candidate,
    CandidateDedupeLog,
    CandidateSource,
    CrawlArtifact,
    CrawlPreviewItem,
    CrawlTask,
    CrawlTemplate,
    TimelineEvent,
)
from app.schemas import CrawlConfirmRequest, CrawlTaskCreate, CrawlTemplateCreate
from app.services.common import (
    add_timeline,
    emit_event,
    get_or_404,
    make_dedupe_key,
    next_code,
    normalize_url,
    sha256_json,
    to_jsonable,
    utcnow,
)

TERMINAL_TASK_STATUSES = {"succeeded", "failed", "cancelled"}


def _validate_source_and_query(source_type: str, query: dict[str, Any] | None) -> dict[str, Any]:
    if source_type not in ADAPTERS:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", f"不支持的来源类型：{source_type}", 400)
    if not isinstance(query, dict):
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query 必须为对象", 400)
    if source_type in {"single_url", "competitor_list_page"}:
        urls = query.get("urls")
        if not isinstance(urls, list) or not urls:
            raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query.urls 必须为非空数组", 400)
        for url in urls:
            parsed = urlparse(str(url))
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "URL 必须为合法的 http/https 地址", 400)
    else:
        keyword = str(query.get("keyword") or "").strip()
        category = str(query.get("category") or "").strip()
        if not keyword and not category:
            raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query 需提供 keyword 或 category", 400)
    return query


def _template_to_dict(tpl: CrawlTemplate) -> dict[str, Any]:
    return {
        "id": tpl.id,
        "name": tpl.name,
        "source_type": tpl.source_type,
        "query": tpl.query or {},
        "max_items": tpl.max_items,
        "dedupe_scope": tpl.dedupe_scope,
        "low_confidence_threshold": dec_str(tpl.low_confidence_threshold),
        "duplicate_policy": tpl.duplicate_policy,
        "target_store_id": tpl.target_store_id,
        "owner_id": tpl.owner_id,
        "created_at": dt_str(tpl.created_at),
        "updated_at": dt_str(tpl.updated_at),
        "version": tpl.version,
    }


def _task_steps(task: CrawlTask) -> list[dict[str, Any]]:
    order = [
        ("parsing", "解析"),
        ("deduping", "去重"),
        ("preview_ready", "生成预览"),
        ("awaiting_confirm", "待确认"),
        ("completed", "完成"),
    ]
    current_index = next((i for i, (key, _) in enumerate(order) if key == task.stage), 0)
    steps: list[dict[str, Any]] = []
    for idx, (key, label) in enumerate(order):
        if task.status in {"failed", "cancelled"}:
            if idx < current_index:
                status = "done"
            elif idx == current_index:
                status = task.status
            else:
                status = "pending"
        elif task.stage == "completed" or task.status == "succeeded":
            status = "done"
        elif idx < current_index:
            status = "done"
        elif idx == current_index:
            status = "running" if task.status == "running" else "pending"
        else:
            status = "pending"
        steps.append({"key": key, "stage": key, "label": label, "status": status})
    return steps


def _task_to_dict(
    task: CrawlTask,
    *,
    preview_count: int | None = None,
    steps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": task.id,
        "task_id": task.id,
        "code": task.code,
        "source_type": task.source_type,
        "query": task.query or {},
        "query_hash": task.query_hash,
        "max_items": task.max_items,
        "duplicate_policy": task.duplicate_policy,
        "dedupe_scope": task.dedupe_scope,
        "low_confidence_threshold": dec_str(task.low_confidence_threshold),
        "target_store_id": task.target_store_id,
        "status": task.status,
        "stage": task.stage,
        "progress": task.progress,
        "stats": task.stats or {},
        "error_code": task.error_code,
        "error_message": task.error_message,
        "agent_run_id": task.agent_run_id,
        "created_by": task.created_by,
        "started_at": dt_str(task.started_at),
        "finished_at": dt_str(task.finished_at),
        "created_at": dt_str(task.created_at),
        "updated_at": dt_str(task.updated_at),
        "version": task.version,
        "poll_url": f"/api/v1/product/crawl-tasks/{task.id}",
    }
    if preview_count is not None:
        data["preview_count"] = preview_count
    if steps is not None:
        data["steps"] = steps
    return data


def _preview_to_dict(item: CrawlPreviewItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "task_id": item.task_id,
        "artifact_id": item.artifact_id,
        "source_type": item.source_type,
        "source_item_id": item.source_item_id,
        "source_url": item.source_url,
        "title": item.title,
        "price_amount": dec_str(item.price_amount),
        "currency": item.currency,
        "category": item.category,
        "brand": item.brand,
        "images": item.images or [],
        "normalized_fields": item.normalized_fields or {},
        "field_confidence": item.field_confidence or {},
        "confidence": dec_str(item.confidence),
        "dedupe_key": item.dedupe_key,
        "dedupe_status": item.dedupe_status,
        "matched_candidate_id": item.matched_candidate_id,
        "decision": item.decision,
        "raw_artifact_ref": item.raw_artifact_ref,
        "created_at": dt_str(item.created_at),
    }


def _candidate_brief(candidate: Candidate) -> dict[str, Any]:
    return {
        "id": candidate.id,
        "code": candidate.code,
        "title": candidate.title,
        "status": candidate.status,
        "confidence": dec_str(candidate.confidence),
        "source_type": candidate.source_type,
        "source_url": candidate.source_url,
        "dedupe_key": candidate.dedupe_key,
    }


def _artifact_to_dict(artifact: CrawlArtifact) -> dict[str, Any]:
    return {
        "id": artifact.id,
        "task_id": artifact.task_id,
        "source_type": artifact.source_type,
        "source_url": artifact.source_url,
        "artifact_type": artifact.artifact_type,
        "object_ref": artifact.object_ref,
        "sha256": artifact.sha256,
        "mime_type": artifact.mime_type,
        "size_bytes": artifact.size_bytes,
        "fetched_at": dt_str(artifact.fetched_at),
        "http_status": artifact.http_status,
        "request_meta": artifact.request_meta or {},
        "replayable": artifact.replayable,
    }


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------


def list_templates(
    db: Session,
    actor: ActorContext,
    source_type: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(CrawlTemplate)
    if source_type:
        query = query.filter(CrawlTemplate.source_type == source_type)
    if q:
        query = query.filter(CrawlTemplate.name.ilike(f"%{q.strip()}%"))
    total = query.count()
    rows = (
        query.order_by(CrawlTemplate.created_at.desc())
        .offset(max(page - 1, 0) * page_size)
        .limit(page_size)
        .all()
    )
    return page_result([_template_to_dict(t) for t in rows], page, page_size, total)


def create_template(db: Session, actor: ActorContext, payload: CrawlTemplateCreate) -> dict[str, Any]:
    actor.require("product:write")
    _validate_source_and_query(payload.source_type, payload.query)
    if payload.target_store_id:
        ensure_site_access(actor, payload.target_store_id)
    tpl = CrawlTemplate(
        name=payload.name,
        source_type=payload.source_type,
        query=to_jsonable(payload.query),
        max_items=payload.max_items,
        dedupe_scope=payload.dedupe_scope,
        low_confidence_threshold=payload.low_confidence_threshold,
        duplicate_policy=payload.duplicate_policy,
        target_store_id=payload.target_store_id,
        owner_id=actor.user_id,
    )
    db.add(tpl)
    db.commit()
    return _template_to_dict(tpl)


def delete_template(db: Session, actor: ActorContext, template_id: str) -> None:
    actor.require("product:write")
    tpl = get_or_404(db, CrawlTemplate, template_id, "PRODUCT_CRAWL_TEMPLATE_NOT_FOUND", "抓取模板")
    if tpl.owner_id != actor.user_id and "admin" not in actor.roles and "operator" not in actor.roles:
        raise DomainError("FORBIDDEN", "无权删除他人模板", 403)
    db.delete(tpl)
    db.commit()


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------


def _find_task(db: Session, actor: ActorContext, task_id: str) -> CrawlTask:
    task = get_or_404(db, CrawlTask, task_id, "PRODUCT_CRAWL_TASK_NOT_FOUND", "抓取任务")
    ensure_site_access(actor, task.target_store_id)
    return task


def create_task(
    db: Session,
    actor: ActorContext,
    payload: CrawlTaskCreate,
    idempotency_key: str | None = None,
    *,
    agent_run_id: str | None = None,
) -> tuple[dict[str, Any], bool]:
    actor.require("product:write")

    if idempotency_key:
        existing = db.query(CrawlTask).filter(CrawlTask.idempotency_key == idempotency_key).first()
        if existing is not None:
            ensure_site_access(actor, existing.target_store_id)
            return _task_to_dict(existing), False

    resolved: dict[str, Any] = {
        "source_type": payload.source_type,
        "query": payload.query,
        "max_items": payload.max_items,
        "dedupe_scope": payload.dedupe_scope,
        "low_confidence_threshold": payload.low_confidence_threshold,
        "duplicate_policy": payload.duplicate_policy,
        "target_store_id": payload.target_store_id,
    }
    template: CrawlTemplate | None = None
    if payload.template_id:
        template = get_or_404(db, CrawlTemplate, payload.template_id, "PRODUCT_CRAWL_TEMPLATE_NOT_FOUND", "抓取模板")
        for field in (
            "source_type",
            "query",
            "max_items",
            "dedupe_scope",
            "low_confidence_threshold",
            "duplicate_policy",
            "target_store_id",
        ):
            if field not in payload.model_fields_set:
                resolved[field] = getattr(template, field)
        if not payload.source_type:
            resolved["source_type"] = template.source_type

    source_type = resolved["source_type"]
    query = _validate_source_and_query(source_type, resolved["query"])
    if resolved["target_store_id"]:
        ensure_site_access(actor, resolved["target_store_id"])

    code = next_code(db, CrawlTask.code, f"CR-{utcnow():%Y%m%d}-", start=1, pad=3)
    task = CrawlTask(
        code=code,
        source_type=source_type,
        query=to_jsonable(query),
        query_hash=sha256_json(query),
        max_items=resolved["max_items"],
        duplicate_policy=resolved["duplicate_policy"],
        dedupe_scope=resolved["dedupe_scope"],
        low_confidence_threshold=resolved["low_confidence_threshold"],
        target_store_id=resolved["target_store_id"],
        status="queued",
        stage="parsing",
        progress=0,
        stats={},
        idempotency_key=idempotency_key or None,
        agent_run_id=agent_run_id or actor.agent_run_id,
        created_by=actor.user_id,
    )
    db.add(task)

    if payload.save_as_template:
        tpl_name = (payload.template_name or f"{source_type}-{code}")[:128]
        db.add(
            CrawlTemplate(
                name=tpl_name,
                source_type=source_type,
                query=to_jsonable(query),
                max_items=resolved["max_items"],
                dedupe_scope=resolved["dedupe_scope"],
                low_confidence_threshold=resolved["low_confidence_threshold"],
                duplicate_policy=resolved["duplicate_policy"],
                target_store_id=resolved["target_store_id"],
                owner_id=actor.user_id,
            )
        )

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        if idempotency_key:
            existing = db.query(CrawlTask).filter(CrawlTask.idempotency_key == idempotency_key).first()
            if existing is not None:
                ensure_site_access(actor, existing.target_store_id)
                return _task_to_dict(existing), False
        raise DomainError("PRODUCT_CRAWL_TASK_CONFLICT", "抓取任务创建冲突", 409)

    add_timeline(
        db,
        "crawl_task",
        task.id,
        "crawl_task.created",
        f"创建抓取任务 {task.code}",
        actor,
        store_id=task.target_store_id,
        payload={"source_type": task.source_type, "code": task.code},
    )
    emit_event(
        db,
        "product.crawl.requested",
        "crawl_task",
        task.id,
        {
            "task_id": task.id,
            "code": task.code,
            "source_type": task.source_type,
            "max_items": task.max_items,
            "target_store_id": task.target_store_id,
            "agent_run_id": task.agent_run_id,
        },
        actor=actor,
        store_id=task.target_store_id,
        idempotency_key=f"product.crawl.requested:{task.id}",
    )
    db.commit()
    return _task_to_dict(task), True


def process_task(task_id: str) -> None:
    db = SessionLocal()
    try:
        task = db.get(CrawlTask, task_id)
        if task is None:
            return
        if task.status not in {"queued", "running"}:
            return
        if task.stage in {"preview_ready", "awaiting_confirm", "completed"}:
            return

        db.query(CrawlPreviewItem).filter(CrawlPreviewItem.task_id == task.id).delete(synchronize_session=False)
        db.query(CrawlArtifact).filter(CrawlArtifact.task_id == task.id).delete(synchronize_session=False)
        task.status = "running"
        task.stage = "parsing"
        task.progress = 10
        task.started_at = task.started_at or utcnow()
        task.error_code = None
        task.error_message = None
        task.finished_at = None
        db.commit()

        adapter = get_adapter(task.source_type)
        try:
            items = adapter(task.query or {}, task.max_items, settings.crawler_timeout_s)
        except DomainError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise DomainError("PRODUCT_CRAWL_FETCH_FAILED", f"抓取失败：{exc}", 422) from exc

        if task.source_type == "meta_ad_library" and not items:
            raise DomainError("PRODUCT_META_EMPTY_SUSPECTED", "Meta 广告库返回空结果，需人工确认非无广告", 422)

        task.stage = "deduping"
        task.progress = 50
        db.commit()

        threshold = task.low_confidence_threshold
        previews: list[CrawlPreviewItem] = []
        seen_urls: set[str] = set()
        low_confidence = 0
        duplicates_skipped = 0

        for idx, item in enumerate(items):
            if item.source_url in seen_urls:
                continue
            seen_urls.add(item.source_url)
            raw = item.raw if isinstance(item.raw, dict) else {}
            if not raw:
                raw = {
                    "title": item.title,
                    "source_url": item.source_url,
                    "source_item_id": item.source_item_id,
                    "price_amount": str(item.price_amount) if item.price_amount is not None else None,
                }
            raw_json = json.dumps(raw, ensure_ascii=False, sort_keys=True, default=str)
            object_ref = f"s3://product-artifacts/{task.id}/{idx}.json"
            artifact = CrawlArtifact(
                task_id=task.id,
                source_type=task.source_type,
                source_url=item.source_url,
                artifact_type="api_json",
                object_ref=object_ref,
                sha256=sha256_json(raw),
                mime_type="application/json",
                size_bytes=len(raw_json.encode("utf-8")),
                fetched_at=utcnow(),
                http_status=None,
                request_meta={},
                replayable=True,
            )
            db.add(artifact)
            db.flush()

            dedupe_key = make_dedupe_key(
                task.source_type,
                item.source_item_id,
                item.source_url,
                item.title,
                item.brand,
                item.price_amount,
            )
            matched = (
                db.query(Candidate)
                .filter(Candidate.dedupe_key == dedupe_key, Candidate.status != "duplicate")
                .order_by(Candidate.created_at.asc())
                .first()
            )
            matched_candidate_id: str | None = None
            if matched is not None:
                dedupe_status = "duplicate"
                matched_candidate_id = matched.id
                decision = "needs_review" if task.duplicate_policy == "review" else "skip"
                duplicates_skipped += 1
            elif item.confidence is not None and item.confidence < threshold:
                dedupe_status = "new"
                decision = "needs_review"
                low_confidence += 1
            else:
                dedupe_status = "new"
                decision = "selectable"

            preview = CrawlPreviewItem(
                task_id=task.id,
                artifact_id=artifact.id,
                source_type=task.source_type,
                source_item_id=item.source_item_id,
                source_url=item.source_url,
                title=item.title[:512],
                price_amount=item.price_amount,
                currency=item.currency or "USD",
                category=item.category,
                brand=item.brand,
                images=to_jsonable(item.images or []),
                normalized_fields=to_jsonable(item.normalized_fields or {}),
                field_confidence=to_jsonable(item.field_confidence or {}),
                confidence=item.confidence,
                dedupe_key=dedupe_key,
                dedupe_status=dedupe_status,
                matched_candidate_id=matched_candidate_id,
                decision=decision,
                raw_artifact_ref=artifact.id,
            )
            db.add(preview)
            previews.append(preview)

        db.flush()
        pending_confirm = sum(1 for p in previews if p.decision != "skip")
        stats = {
            "fetched": len(items),
            "parsed_ok": len(items),
            "low_confidence": low_confidence,
            "duplicates_skipped": duplicates_skipped,
            "failed": 0,
            "pending_confirm": pending_confirm,
        }
        task.stats = stats
        task.stage = "awaiting_confirm"
        task.status = "running"
        task.progress = 100
        add_timeline(
            db,
            "crawl_task",
            task.id,
            "crawl_task.preview_ready",
            f"抓取任务 {task.code} 预览已生成",
            None,
            store_id=task.target_store_id,
            payload={"stats": stats, "preview_count": len(previews)},
        )
        emit_event(
            db,
            "product.crawl.preview_ready",
            "crawl_task",
            task.id,
            {
                "task_id": task.id,
                "source_type": task.source_type,
                "stats": stats,
                "preview_count": len(previews),
                "agent_run_id": task.agent_run_id,
            },
            store_id=task.target_store_id,
            idempotency_key=f"product.crawl.preview_ready:{task.id}",
        )
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        task = db.get(CrawlTask, task_id)
        if task is None:
            return
        code = exc.code if isinstance(exc, DomainError) else "PRODUCT_CRAWL_FETCH_FAILED"
        message = exc.message if isinstance(exc, DomainError) else (str(exc) or "抓取失败")
        task.status = "failed"
        task.error_code = code
        task.error_message = message[:1000]
        task.finished_at = utcnow()
        stats = dict(task.stats or {})
        if code == "PRODUCT_META_EMPTY_SUSPECTED":
            stats["empty_suspected"] = True
        task.stats = stats
        add_timeline(
            db,
            "crawl_task",
            task.id,
            "crawl_task.failed",
            f"抓取任务失败：{code}",
            None,
            store_id=task.target_store_id,
            payload={"error_code": code, "error_message": message[:500]},
        )
        emit_event(
            db,
            "product.crawl.failed",
            "crawl_task",
            task.id,
            {
                "task_id": task.id,
                "status": "failed",
                "error_code": code,
                "error_message": message[:500],
                "agent_run_id": task.agent_run_id,
            },
            store_id=task.target_store_id,
            idempotency_key=f"product.crawl.failed:{task.id}",
        )
        db.commit()
    finally:
        db.close()


def list_tasks(
    db: Session,
    actor: ActorContext,
    source_type: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(CrawlTask)
    if source_type:
        query = query.filter(CrawlTask.source_type == source_type)
    if status:
        query = query.filter(CrawlTask.status == status)
    if actor.site_ids is not None:
        sites = list(actor.site_ids)
        query = query.filter(or_(CrawlTask.target_store_id.is_(None), CrawlTask.target_store_id.in_(sites)))
    total = query.count()
    rows = (
        query.order_by(CrawlTask.created_at.desc())
        .offset(max(page - 1, 0) * page_size)
        .limit(page_size)
        .all()
    )
    return page_result([_task_to_dict(t) for t in rows], page, page_size, total)


def get_task(db: Session, actor: ActorContext, task_id: str) -> dict[str, Any]:
    actor.require("product:read")
    task = _find_task(db, actor, task_id)
    preview_count = db.query(CrawlPreviewItem).filter(CrawlPreviewItem.task_id == task.id).count()
    return _task_to_dict(task, preview_count=preview_count, steps=_task_steps(task))


def list_preview(
    db: Session,
    actor: ActorContext,
    task_id: str,
    decision: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    task = _find_task(db, actor, task_id)
    query = db.query(CrawlPreviewItem).filter(CrawlPreviewItem.task_id == task.id)
    if decision:
        query = query.filter(CrawlPreviewItem.decision == decision)
    total = query.count()
    rows = (
        query.order_by(CrawlPreviewItem.created_at.asc())
        .offset(max(page - 1, 0) * page_size)
        .limit(page_size)
        .all()
    )
    return page_result([_preview_to_dict(p) for p in rows], page, page_size, total)


def _confirm_result_from_task(db: Session, task: CrawlTask) -> dict[str, Any]:
    stats = task.stats or {}
    candidates = (
        db.query(Candidate)
        .filter(Candidate.crawl_task_id == task.id)
        .order_by(Candidate.created_at.asc())
        .all()
    )
    return {
        "task_id": task.id,
        "status": task.status,
        "stage": task.stage,
        "imported_count": int(stats.get("imported_count", 0) or 0),
        "needs_review_count": int(stats.get("needs_review_count", 0) or 0),
        "skipped_duplicate_count": int(stats.get("skipped_duplicate_count", 0) or 0),
        "candidates": [_candidate_brief(c) for c in candidates],
    }


def confirm_task(
    db: Session,
    actor: ActorContext,
    task_id: str,
    payload: CrawlConfirmRequest | None = None,
    idempotency_key: str | None = None,
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    task = _find_task(db, actor, task_id)
    payload = payload or CrawlConfirmRequest()

    if task.status == "succeeded":
        return _confirm_result_from_task(db, task)
    if task.status != "running" or task.stage not in {"preview_ready", "awaiting_confirm"}:
        raise DomainError("PRODUCT_CRAWL_TASK_INVALID_STATE", "任务当前状态不允许确认", 422)

    items = (
        db.query(CrawlPreviewItem)
        .filter(CrawlPreviewItem.task_id == task.id)
        .order_by(CrawlPreviewItem.created_at.asc())
        .all()
    )
    if payload.preview_item_ids is not None:
        wanted = set(payload.preview_item_ids)
        items = [it for it in items if it.id in wanted]

    decisions = payload.decisions or {}
    imported_count = 0
    needs_review_count = 0
    skipped_duplicate_count = 0
    created_candidates: list[dict[str, Any]] = []
    task_db_id = task.id

    try:
        for item in items:
            effective = decisions.get(item.id)
            if effective is None:
                if item.decision == "skip":
                    effective = "skip"
                elif item.decision == "needs_review":
                    effective = "needs_review"
                else:
                    effective = "import"
            if effective == "skip":
                item.decision = "skip"
                continue
            target_status = "needs_review" if effective == "needs_review" else "pending"

            dedupe_key = item.dedupe_key or make_dedupe_key(
                item.source_type,
                item.source_item_id,
                item.source_url,
                item.title,
                item.brand,
                item.price_amount,
            )
            existing = (
                db.query(Candidate)
                .filter(Candidate.dedupe_key == dedupe_key, Candidate.status != "duplicate")
                .order_by(Candidate.created_at.asc())
                .first()
            )
            if existing is not None:
                skipped_duplicate_count += 1
                db.add(
                    CandidateDedupeLog(
                        task_id=task.id,
                        preview_item_id=item.id,
                        dedupe_key=dedupe_key,
                        source_type=item.source_type,
                        source_url=item.source_url,
                        matched_candidate_id=existing.id,
                        outcome="skipped_duplicate",
                    )
                )
                item.dedupe_status = "duplicate"
                item.matched_candidate_id = existing.id
                item.decision = "skip"
                emit_event(
                    db,
                    "product.candidate.duplicate_skipped",
                    "candidate",
                    existing.id,
                    {
                        "task_id": task.id,
                        "dedupe_key": dedupe_key,
                        "source_type": item.source_type,
                        "source_url": item.source_url,
                        "matched_candidate_id": existing.id,
                    },
                    actor=actor,
                    store_id=task.target_store_id,
                    idempotency_key=f"product.candidate.duplicate_skipped:{task.id}:{item.id}",
                )
                continue

            code = next_code(db, Candidate.code, "C-", start=1001, pad=4)
            images = item.images or []
            candidate = Candidate(
                code=code,
                title=item.title,
                brand=item.brand,
                category=item.category,
                source_type=item.source_type,
                source_url=item.source_url,
                source_item_id=item.source_item_id,
                thumbnail_url=images[0] if images else None,
                images=images,
                price_amount=item.price_amount,
                currency=item.currency or "USD",
                confidence=item.confidence,
                field_confidence=item.field_confidence or {},
                parsed_fields=item.normalized_fields or {},
                status=target_status,
                dedupe_key=dedupe_key,
                dedupe_status="new",
                matched_candidate_id=None,
                target_store_id=task.target_store_id,
                crawl_task_id=task.id,
                raw_artifact_id=item.artifact_id or item.raw_artifact_ref,
                review_note=None,
                created_by=actor.user_id,
            )
            db.add(candidate)
            db.flush()

            db.add(
                CandidateSource(
                    candidate_id=candidate.id,
                    source_type=item.source_type,
                    source_url=item.source_url,
                    source_item_id=item.source_item_id,
                    crawl_task_id=task.id,
                    raw_artifact_id=item.artifact_id or item.raw_artifact_ref,
                    extra={"task_code": task.code},
                )
            )
            db.add(
                CandidateDedupeLog(
                    task_id=task.id,
                    preview_item_id=item.id,
                    dedupe_key=dedupe_key,
                    source_type=item.source_type,
                    source_url=item.source_url,
                    matched_candidate_id=None,
                    outcome="needs_review" if target_status == "needs_review" else "imported",
                )
            )
            emit_event(
                db,
                "product.candidate.imported",
                "candidate",
                candidate.id,
                {
                    "candidate_id": candidate.id,
                    "code": candidate.code,
                    "source_type": candidate.source_type,
                    "confidence": dec_str(candidate.confidence),
                    "dedupe_key": candidate.dedupe_key,
                },
                actor=actor,
                store_id=candidate.target_store_id,
                idempotency_key=f"product.candidate.imported:{candidate.id}",
            )
            add_timeline(
                db,
                "candidate",
                candidate.id,
                "candidate.imported",
                f"候选 {candidate.code} 从抓取任务导入",
                actor,
                store_id=candidate.target_store_id,
                payload={"task_id": task.id, "status": candidate.status},
            )
            if target_status == "needs_review":
                needs_review_count += 1
                item.decision = "needs_review"
            else:
                imported_count += 1
                item.decision = "selectable"
            item.dedupe_status = "new"
            created_candidates.append(_candidate_brief(candidate))

        stats = dict(task.stats or {})
        stats.update(
            {
                "imported_count": imported_count,
                "needs_review_count": needs_review_count,
                "skipped_duplicate_count": skipped_duplicate_count,
                "pending_confirm": 0,
            }
        )
        task.status = "succeeded"
        task.stage = "completed"
        task.progress = 100
        task.finished_at = utcnow()
        task.stats = stats
        add_timeline(
            db,
            "crawl_task",
            task.id,
            "crawl_task.confirmed",
            f"抓取任务 {task.code} 已确认入库",
            actor,
            store_id=task.target_store_id,
            payload=stats,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        task = db.get(CrawlTask, task_db_id)
        if task is not None and task.status == "succeeded":
            return _confirm_result_from_task(db, task)
        raise DomainError("PRODUCT_CRAWL_TASK_INVALID_STATE", "确认入库发生并发冲突，请重试", 409)

    return {
        "task_id": task_db_id,
        "status": task.status,
        "stage": task.stage,
        "imported_count": imported_count,
        "needs_review_count": needs_review_count,
        "skipped_duplicate_count": skipped_duplicate_count,
        "candidates": created_candidates,
    }


def cancel_task(
    db: Session,
    actor: ActorContext,
    task_id: str,
    idempotency_key: str | None = None,
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    task = _find_task(db, actor, task_id)
    if task.status in TERMINAL_TASK_STATUSES:
        return _task_to_dict(task)
    task.status = "cancelled"
    task.stage = "completed"
    task.finished_at = utcnow()
    add_timeline(
        db,
        "crawl_task",
        task.id,
        "crawl_task.cancelled",
        f"抓取任务 {task.code} 已取消",
        actor,
        store_id=task.target_store_id,
    )
    emit_event(
        db,
        "product.crawl.failed",
        "crawl_task",
        task.id,
        {
            "task_id": task.id,
            "status": "cancelled",
            "error_code": "PRODUCT_CRAWL_CANCELLED",
            "agent_run_id": task.agent_run_id,
        },
        actor=actor,
        store_id=task.target_store_id,
        idempotency_key=f"product.crawl.failed:{task.id}",
    )
    db.commit()
    return _task_to_dict(task)


def discard_task(
    db: Session,
    actor: ActorContext,
    task_id: str,
    idempotency_key: str | None = None,
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    task = _find_task(db, actor, task_id)
    if task.status in TERMINAL_TASK_STATUSES:
        return _task_to_dict(task)
    task.status = "cancelled"
    task.stage = "completed"
    task.finished_at = utcnow()
    db.query(CrawlPreviewItem).filter(CrawlPreviewItem.task_id == task.id).update(
        {CrawlPreviewItem.decision: "skip"}, synchronize_session=False
    )
    add_timeline(
        db,
        "crawl_task",
        task.id,
        "crawl_task.discarded",
        f"抓取任务 {task.code} 预览已放弃",
        actor,
        store_id=task.target_store_id,
    )
    emit_event(
        db,
        "product.crawl.failed",
        "crawl_task",
        task.id,
        {
            "task_id": task.id,
            "status": "cancelled",
            "error_code": "PRODUCT_CRAWL_CANCELLED",
            "agent_run_id": task.agent_run_id,
        },
        actor=actor,
        store_id=task.target_store_id,
        idempotency_key=f"product.crawl.failed:{task.id}",
    )
    db.commit()
    return _task_to_dict(task)


def list_raw_artifacts(
    db: Session,
    actor: ActorContext,
    task_or_candidate: str,
    *,
    by_candidate: bool = False,
) -> list[dict[str, Any]]:
    actor.require("product:read")
    artifacts: list[CrawlArtifact] = []
    if by_candidate:
        candidate = get_or_404(
            db, Candidate, task_or_candidate, "PRODUCT_CANDIDATE_NOT_FOUND", "候选"
        )
        ensure_site_access(actor, candidate.target_store_id)
        artifact_ids: list[str] = []
        if candidate.raw_artifact_id:
            artifact_ids.append(candidate.raw_artifact_id)
        sources = db.query(CandidateSource).filter(CandidateSource.candidate_id == candidate.id).all()
        for source in sources:
            if source.raw_artifact_id and source.raw_artifact_id not in artifact_ids:
                artifact_ids.append(source.raw_artifact_id)
        if artifact_ids:
            rows = db.query(CrawlArtifact).filter(CrawlArtifact.id.in_(artifact_ids)).all()
            by_id = {a.id: a for a in rows}
            artifacts = [by_id[i] for i in artifact_ids if i in by_id]
    else:
        task = _find_task(db, actor, task_or_candidate)
        artifacts = (
            db.query(CrawlArtifact)
            .filter(CrawlArtifact.task_id == task.id)
            .order_by(CrawlArtifact.fetched_at.asc())
            .all()
        )
    return [_artifact_to_dict(a) for a in artifacts]
