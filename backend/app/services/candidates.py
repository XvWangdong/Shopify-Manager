from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import ActorContext, ensure_site_access
from app.envelope import dec_str, dt_str, page_result
from app.errors import DomainError
from app.models import (
    Candidate,
    CandidateDedupeLog,
    CandidateSource,
    DueDiligence,
    TimelineEvent,
)
from app.schemas import (
    BatchIdsRequest,
    CandidateTransferRequest,
    ManualReviewRequest,
    MarkDuplicateRequest,
)
from app.services.common import add_timeline, get_or_404, to_decimal

SOURCE_LABELS = {
    "meta_ad_library": "Meta 广告库",
    "sellersprite": "卖家精灵",
    "single_url": "单链接",
    "competitor_list_page": "竞品列表页",
}
SORT_FIELDS = {
    "created_at": Candidate.created_at,
    "updated_at": Candidate.updated_at,
    "confidence": Candidate.confidence,
    "price_amount": Candidate.price_amount,
    "title": Candidate.title,
    "code": Candidate.code,
    "status": Candidate.status,
}


def candidate_to_dict(candidate: Candidate) -> dict[str, Any]:
    return {
        "id": candidate.id,
        "code": candidate.code,
        "title": candidate.title,
        "brand": candidate.brand,
        "category": candidate.category,
        "source_type": candidate.source_type,
        "source_label": SOURCE_LABELS.get(candidate.source_type, candidate.source_type),
        "frame_label": candidate.source_type,
        "thumbnail_url": candidate.thumbnail_url,
        "images": candidate.images or [],
        "price_amount": dec_str(candidate.price_amount),
        "currency": candidate.currency,
        "confidence": dec_str(candidate.confidence),
        "field_confidence": candidate.field_confidence or {},
        "parsed_fields": candidate.parsed_fields or {},
        "status": candidate.status,
        "dedupe_key": candidate.dedupe_key,
        "dedupe_status": candidate.dedupe_status,
        "dedupe_group_key": candidate.dedupe_group_key,
        "matched_candidate_id": candidate.matched_candidate_id,
        "source_url": candidate.source_url,
        "source_item_id": candidate.source_item_id,
        "target_store_id": candidate.target_store_id,
        "crawl_task_id": candidate.crawl_task_id,
        "raw_artifact_id": candidate.raw_artifact_id,
        "review_note": candidate.review_note,
        "transferred_dd_id": candidate.transferred_dd_id,
        "created_by": candidate.created_by,
        "created_at": dt_str(candidate.created_at),
        "updated_at": dt_str(candidate.updated_at),
        "version": candidate.version,
    }


def _timeline_to_dict(event: TimelineEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "entity_type": event.entity_type,
        "entity_id": event.entity_id,
        "event_type": event.event_type,
        "summary": event.summary,
        "payload": event.payload or {},
        "actor_type": event.actor_type,
        "actor_id": event.actor_id,
        "store_id": event.store_id,
        "created_at": dt_str(event.created_at),
    }


def _find_candidate(db: Session, actor: ActorContext, candidate_id: str) -> Candidate:
    candidate = get_or_404(db, Candidate, candidate_id, "PRODUCT_CANDIDATE_NOT_FOUND", "候选")
    ensure_site_access(actor, candidate.target_store_id)
    return candidate


def _apply_filters(
    query,
    actor: ActorContext,
    *,
    source_type: str | None = None,
    category: str | None = None,
    confidence_min: Decimal | None = None,
    confidence_max: Decimal | None = None,
    q: str | None = None,
):
    if source_type:
        query = query.filter(Candidate.source_type == source_type)
    if category:
        query = query.filter(Candidate.category == category)
    cmin = to_decimal(confidence_min)
    cmax = to_decimal(confidence_max)
    if cmin is not None:
        query = query.filter(Candidate.confidence >= cmin)
    if cmax is not None:
        query = query.filter(Candidate.confidence <= cmax)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Candidate.title.ilike(like),
                Candidate.brand.ilike(like),
                Candidate.category.ilike(like),
                Candidate.code.ilike(like),
            )
        )
    if actor.site_ids is not None:
        sites = list(actor.site_ids)
        query = query.filter(
            or_(Candidate.target_store_id.is_(None), Candidate.target_store_id.in_(sites))
        )
    return query


def list_candidates(
    db: Session,
    actor: ActorContext,
    status: str | None = None,
    source_type: str | None = None,
    category: str | None = None,
    confidence_min: Decimal | None = None,
    confidence_max: Decimal | None = None,
    q: str | None = None,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(Candidate)
    if status:
        query = query.filter(Candidate.status == status)
    query = _apply_filters(
        query,
        actor,
        source_type=source_type,
        category=category,
        confidence_min=confidence_min,
        confidence_max=confidence_max,
        q=q,
    )
    total = query.count()
    sort_key = (sort or "-created_at").split(",")[0].strip()
    descending = sort_key.startswith("-")
    field_name = sort_key[1:] if descending else sort_key
    column = SORT_FIELDS.get(field_name, Candidate.created_at)
    order_col = column.desc() if descending else column.asc()
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    rows = query.order_by(order_col).offset((page - 1) * page_size).limit(page_size).all()
    return page_result([candidate_to_dict(c) for c in rows], page, page_size, total)


def summary(
    db: Session,
    actor: ActorContext,
    source_type: str | None = None,
    category: str | None = None,
    confidence_min: Decimal | None = None,
    confidence_max: Decimal | None = None,
    q: str | None = None,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(Candidate.status)
    query = _apply_filters(
        query,
        actor,
        source_type=source_type,
        category=category,
        confidence_min=confidence_min,
        confidence_max=confidence_max,
        q=q,
    )
    rows = query.order_by(None).all()
    counts: dict[str, int] = {}
    for (status,) in rows:
        counts[str(status)] = counts.get(str(status), 0) + 1
    result: dict[str, Any] = {
        "all": sum(counts.values()),
        "pending": counts.get("pending", 0),
        "needs_review": counts.get("needs_review", 0),
        "transferred": counts.get("transferred", 0),
        "duplicate": counts.get("duplicate", 0),
    }
    if counts.get("rejected", 0):
        result["rejected"] = counts.get("rejected", 0)
    return result


def _dd_brief(dd: DueDiligence) -> dict[str, Any]:
    return {
        "id": dd.id,
        "code": dd.code,
        "candidate_id": dd.candidate_id,
        "revision": dd.revision,
        "is_latest": dd.is_latest,
        "status": dd.status,
        "target_store_id": dd.target_store_id,
        "potential_score": dd.potential_score,
        "saved_to_spu_id": dd.saved_to_spu_id,
        "updated_at": dt_str(dd.updated_at),
        "created_at": dt_str(dd.created_at),
    }


def get_candidate(db: Session, actor: ActorContext, candidate_id: str) -> dict[str, Any]:
    actor.require("product:read")
    candidate = _find_candidate(db, actor, candidate_id)
    data = candidate_to_dict(candidate)

    sources = (
        db.query(CandidateSource)
        .filter(CandidateSource.candidate_id == candidate.id)
        .order_by(CandidateSource.first_seen_at.asc())
        .all()
    )
    data["sources"] = [
        {
            "id": s.id,
            "candidate_id": s.candidate_id,
            "source_type": s.source_type,
            "source_url": s.source_url,
            "source_item_id": s.source_item_id,
            "crawl_task_id": s.crawl_task_id,
            "raw_artifact_id": s.raw_artifact_id,
            "first_seen_at": dt_str(s.first_seen_at),
            "last_seen_at": dt_str(s.last_seen_at),
            "extra": s.extra or {},
        }
        for s in sources
    ]

    related = (
        db.query(DueDiligence)
        .filter(DueDiligence.candidate_id == candidate.id)
        .order_by(DueDiligence.revision.desc())
        .all()
    )
    data["related_dd"] = [_dd_brief(dd) for dd in related]

    logs = (
        db.query(CandidateDedupeLog)
        .filter(
            or_(
                CandidateDedupeLog.dedupe_key == candidate.dedupe_key,
                CandidateDedupeLog.matched_candidate_id == candidate.id,
            )
        )
        .order_by(CandidateDedupeLog.created_at.desc())
        .all()
    )
    data["dedupe"] = {
        "dedupe_key": candidate.dedupe_key,
        "dedupe_status": candidate.dedupe_status,
        "dedupe_group_key": candidate.dedupe_group_key,
        "matched_candidate_id": candidate.matched_candidate_id,
        "logs": [
            {
                "id": log.id,
                "task_id": log.task_id,
                "preview_item_id": log.preview_item_id,
                "dedupe_key": log.dedupe_key,
                "source_type": log.source_type,
                "source_url": log.source_url,
                "matched_candidate_id": log.matched_candidate_id,
                "outcome": log.outcome,
                "created_at": dt_str(log.created_at),
            }
            for log in logs
        ],
    }

    timeline = (
        db.query(TimelineEvent)
        .filter(TimelineEvent.entity_type == "candidate", TimelineEvent.entity_id == candidate.id)
        .order_by(TimelineEvent.created_at.asc(), TimelineEvent.id.asc())
        .all()
    )
    data["timeline"] = [_timeline_to_dict(e) for e in timeline]
    return data


def transfer_to_dd(
    db: Session,
    actor: ActorContext,
    candidate_id: str,
    payload: CandidateTransferRequest | None = None,
) -> dict[str, Any]:
    actor.require("product:dd")
    candidate = _find_candidate(db, actor, candidate_id)
    payload = payload or CandidateTransferRequest()
    if candidate.status in {"duplicate", "rejected"}:
        raise DomainError("PRODUCT_CANDIDATE_INVALID_STATE", "候选当前状态不允许转尽调", 422)
    target_store_id = payload.target_store_id
    if target_store_id is None:
        target_store_id = candidate.target_store_id
    if target_store_id:
        ensure_site_access(actor, target_store_id)

    from app.services import due_diligence as dd_service

    dd = dd_service.create_from_candidate(db, actor, candidate, target_store_id=target_store_id)
    return {
        "candidate": candidate_to_dict(candidate),
        "due_diligence": dd_service.dd_to_dict(db, dd, detail=True),
    }


def request_manual_review(
    db: Session,
    actor: ActorContext,
    candidate_id: str,
    payload: ManualReviewRequest | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    candidate = _find_candidate(db, actor, candidate_id)
    payload = payload or ManualReviewRequest()
    if candidate.status in {"duplicate", "rejected", "transferred"}:
        raise DomainError("PRODUCT_CANDIDATE_INVALID_STATE", "候选当前状态不允许转人工复核", 422)
    candidate.status = "needs_review"
    if payload.note is not None:
        candidate.review_note = payload.note
    candidate.version = (candidate.version or 1) + 1
    add_timeline(
        db,
        "candidate",
        candidate.id,
        "candidate.manual_review_requested",
        f"候选 {candidate.code} 转人工复核",
        actor,
        store_id=candidate.target_store_id,
        payload={"note": payload.note},
    )
    db.commit()
    return candidate_to_dict(candidate)


def mark_duplicate(
    db: Session,
    actor: ActorContext,
    candidate_id: str,
    payload: MarkDuplicateRequest | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    candidate = _find_candidate(db, actor, candidate_id)
    payload = payload or MarkDuplicateRequest()
    if candidate.status == "duplicate":
        return candidate_to_dict(candidate)
    if candidate.status == "transferred":
        raise DomainError("PRODUCT_CANDIDATE_INVALID_STATE", "候选已转尽调，不允许标记重复", 422)
    matched_id = payload.matched_candidate_id
    if matched_id:
        matched = db.get(Candidate, matched_id)
        if matched is None:
            matched = db.query(Candidate).filter(Candidate.code == matched_id).first()
        if matched is None:
            raise DomainError("PRODUCT_CANDIDATE_NOT_FOUND", "匹配的候选不存在", 404)
        matched_id = matched.id
    candidate.status = "duplicate"
    candidate.matched_candidate_id = matched_id
    candidate.dedupe_status = "duplicate"
    if payload.note is not None:
        candidate.review_note = payload.note
    candidate.version = (candidate.version or 1) + 1
    add_timeline(
        db,
        "candidate",
        candidate.id,
        "candidate.marked_duplicate",
        f"候选 {candidate.code} 标记为重复",
        actor,
        store_id=candidate.target_store_id,
        payload={"matched_candidate_id": matched_id, "note": payload.note},
    )
    db.commit()
    return candidate_to_dict(candidate)


def batch_transfer_to_dd(
    db: Session, actor: ActorContext, payload: BatchIdsRequest
) -> list[dict[str, Any]]:
    actor.require("product:dd")
    results: list[dict[str, Any]] = []
    for item_id in payload.ids:
        try:
            result = transfer_to_dd(db, actor, item_id, CandidateTransferRequest())
            dd = result["due_diligence"]
            results.append(
                {
                    "id": item_id,
                    "ok": True,
                    "candidate_id": result["candidate"]["id"],
                    "due_diligence_id": dd["id"],
                    "due_diligence_code": dd["code"],
                }
            )
        except DomainError as exc:
            db.rollback()
            results.append({"id": item_id, "ok": False, "code": exc.code, "message": exc.message})
    return results


def batch_mark_duplicate(
    db: Session,
    actor: ActorContext,
    payload: BatchIdsRequest,
    note: str | None = None,
) -> list[dict[str, Any]]:
    actor.require("product:write")
    results: list[dict[str, Any]] = []
    for item_id in payload.ids:
        try:
            result = mark_duplicate(db, actor, item_id, MarkDuplicateRequest(note=note))
            results.append(
                {
                    "id": item_id,
                    "ok": True,
                    "candidate_id": result["id"],
                    "status": result["status"],
                }
            )
        except DomainError as exc:
            db.rollback()
            results.append({"id": item_id, "ok": False, "code": exc.code, "message": exc.message})
    return results


def raw_artifacts(db: Session, actor: ActorContext, candidate_id: str) -> list[dict[str, Any]]:
    actor.require("product:read")
    _find_candidate(db, actor, candidate_id)
    from app.services import crawl as crawl_service

    return crawl_service.list_raw_artifacts(db, actor, candidate_id, by_candidate=True)
