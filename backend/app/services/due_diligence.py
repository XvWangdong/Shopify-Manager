from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import ActorContext, ensure_site_access
from app.envelope import dec_str, dt_str, page_result
from app.errors import DomainError
from app.models import (
    Candidate,
    CatalogProvenance,
    DueDiligence,
    Sku,
    Spu,
    TimelineEvent,
)
from app.schemas import (
    DueDiligenceAction,
    DueDiligenceCreate,
    DueDiligenceDraft,
    DueDiligencePatch,
    ReturnToCandidateRequest,
    SaveToLibraryRequest,
)
from app.services.calc import calculate_dd
from app.services.common import (
    add_timeline,
    emit_event,
    get_or_404,
    next_code,
    to_decimal,
    to_jsonable,
    utcnow,
)

DD_SORT_FIELDS = {
    "updated_at": DueDiligence.updated_at,
    "created_at": DueDiligence.created_at,
    "potential_score": DueDiligence.potential_score,
    "code": DueDiligence.code,
    "status": DueDiligence.status,
    "sale_price": DueDiligence.sale_price,
    "net_margin": DueDiligence.net_margin,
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


def _candidate_brief(candidate: Candidate) -> dict[str, Any]:
    return {
        "id": candidate.id,
        "code": candidate.code,
        "title": candidate.title,
        "brand": candidate.brand,
        "category": candidate.category,
        "source_type": candidate.source_type,
        "source_url": candidate.source_url,
        "source_item_id": candidate.source_item_id,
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
        "target_store_id": candidate.target_store_id,
        "crawl_task_id": candidate.crawl_task_id,
        "transferred_dd_id": candidate.transferred_dd_id,
    }


def _dd_fields(dd: DueDiligence) -> dict[str, Any]:
    ai = dd.ai_suggestion or {}
    ops = dd.ops_suggestion or {}
    return {
        "id": dd.id,
        "code": dd.code,
        "candidate_id": dd.candidate_id,
        "target_store_id": dd.target_store_id,
        "revision": dd.revision,
        "is_latest": dd.is_latest,
        "status": dd.status,
        "product_cost": dec_str(dd.product_cost),
        "logistics_cost": dec_str(dd.logistics_cost),
        "sale_price": dec_str(dd.sale_price),
        "target_roas": dec_str(dd.target_roas),
        "platform_fee_pct": dec_str(dd.platform_fee_pct),
        "refund_rate_pct": dec_str(dd.refund_rate_pct),
        "currency": dd.currency,
        "gross_profit": dec_str(dd.gross_profit),
        "unit_net_profit": dec_str(dd.unit_net_profit),
        "net_margin": dec_str(dd.net_margin),
        "breakeven_roas": dec_str(dd.breakeven_roas),
        "ad_cost_per_unit": dec_str(dd.ad_cost_per_unit),
        "potential_score": dd.potential_score,
        "risk_checks": dd.risk_checks or [],
        "ai_suggestion": ai,
        "ops_suggestion": ops,
        "ai_conclusion": ai.get("conclusion") if isinstance(ai, dict) else None,
        "ops_conclusion": ops.get("conclusion") if isinstance(ops, dict) else None,
        "saved_to_spu_id": dd.saved_to_spu_id,
        "agent_run_id": dd.agent_run_id,
        "created_by": dd.created_by,
        "updated_by": dd.updated_by,
        "created_at": dt_str(dd.created_at),
        "updated_at": dt_str(dd.updated_at),
        "version": dd.version,
    }


def dd_to_dict(db: Session | None, dd: DueDiligence, detail: bool = False) -> dict[str, Any]:
    data = _dd_fields(dd)
    if detail:
        candidate = None
        if db is not None:
            candidate = db.get(Candidate, dd.candidate_id)
        data["candidate"] = _candidate_brief(candidate) if candidate is not None else None
        if db is not None:
            timeline = (
                db.query(TimelineEvent)
                .filter(TimelineEvent.entity_type == "due_diligence", TimelineEvent.entity_id == dd.id)
                .order_by(TimelineEvent.created_at.asc(), TimelineEvent.id.asc())
                .all()
            )
            data["timeline"] = [_timeline_to_dict(e) for e in timeline]
        else:
            data["timeline"] = []
        data["risk_checks"] = dd.risk_checks or []
        data["ai_suggestion"] = dd.ai_suggestion or {}
        data["ops_suggestion"] = dd.ops_suggestion or {}
    return data


def resolve_dd(db: Session, actor: ActorContext, dd_id: str) -> DueDiligence:
    dd = get_or_404(db, DueDiligence, dd_id, "PRODUCT_DD_NOT_FOUND", "尽调")
    ensure_site_access(actor, dd.target_store_id)
    return dd


def _check_version(dd: DueDiligence, version: int | None) -> None:
    if version is not None and int(version) != int(dd.version):
        raise DomainError("VERSION_CONFLICT", "版本冲突，请刷新后重试", 409)


def _recalculate(dd: DueDiligence) -> None:
    result = calculate_dd(
        {
            "product_cost": dd.product_cost,
            "logistics_cost": dd.logistics_cost,
            "sale_price": dd.sale_price,
            "target_roas": dd.target_roas,
            "platform_fee_pct": dd.platform_fee_pct,
            "refund_rate_pct": dd.refund_rate_pct,
        }
    )
    dd.gross_profit = result["gross_profit"]
    dd.unit_net_profit = result["unit_net_profit"]
    dd.net_margin = result["net_margin"]
    dd.breakeven_roas = result["breakeven_roas"]
    dd.ad_cost_per_unit = result["ad_cost_per_unit"]


def _merge_ops(existing: dict[str, Any] | None, patch: dict[str, Any], actor: ActorContext) -> dict[str, Any]:
    merged = dict(existing or {})
    merged.update(to_jsonable(patch))
    merged["updated_by"] = actor.user_id
    merged["updated_at"] = dt_str(utcnow())
    return merged


def create_from_candidate(
    db: Session,
    actor: ActorContext,
    candidate: Candidate,
    target_store_id: str | None = None,
) -> DueDiligence:
    actor.require("product:dd")
    if candidate.status in {"duplicate", "rejected"}:
        raise DomainError("PRODUCT_CANDIDATE_INVALID_STATE", "候选当前状态不允许创建尽调", 422)
    if target_store_id is not None:
        ensure_site_access(actor, target_store_id)

    latest = (
        db.query(DueDiligence)
        .filter(DueDiligence.candidate_id == candidate.id, DueDiligence.is_latest.is_(True))
        .order_by(DueDiligence.revision.desc())
        .first()
    )
    if latest is not None and latest.status in {"draft", "pending_confirm"}:
        ensure_site_access(actor, latest.target_store_id)
        changed = False
        if candidate.status != "transferred" or candidate.transferred_dd_id != latest.id:
            candidate.status = "transferred"
            candidate.transferred_dd_id = latest.id
            candidate.version = (candidate.version or 1) + 1
            changed = True
        if changed:
            add_timeline(
                db,
                "candidate",
                candidate.id,
                "candidate.transferred_to_dd",
                f"候选 {candidate.code} 关联到尽调 {latest.code}",
                actor,
                store_id=latest.target_store_id,
                payload={"due_diligence_id": latest.id, "code": latest.code},
            )
            db.commit()
        return latest

    old_versions = (
        db.query(DueDiligence)
        .filter(DueDiligence.candidate_id == candidate.id, DueDiligence.is_latest.is_(True))
        .all()
    )
    for old in old_versions:
        old.is_latest = False

    max_revision = (
        db.query(DueDiligence.revision)
        .filter(DueDiligence.candidate_id == candidate.id)
        .order_by(DueDiligence.revision.desc())
        .first()
    )
    revision = (int(max_revision[0]) if max_revision else 0) + 1
    code = next_code(db, DueDiligence.code, "DD-", start=2001, pad=4)
    dd = DueDiligence(
        code=code,
        candidate_id=candidate.id,
        target_store_id=target_store_id,
        revision=revision,
        is_latest=True,
        status="draft",
        currency=candidate.currency or "USD",
        risk_checks=[],
        ai_suggestion={},
        ops_suggestion={},
        created_by=actor.user_id,
        updated_by=None,
    )
    db.add(dd)
    db.flush()

    candidate.status = "transferred"
    candidate.transferred_dd_id = dd.id
    candidate.version = (candidate.version or 1) + 1

    add_timeline(
        db,
        "due_diligence",
        dd.id,
        "dd.created",
        f"从候选 {candidate.code} 创建尽调 {dd.code}",
        actor,
        store_id=dd.target_store_id,
        payload={"candidate_id": candidate.id, "revision": revision},
    )
    add_timeline(
        db,
        "candidate",
        candidate.id,
        "candidate.transferred_to_dd",
        f"候选 {candidate.code} 转入尽调 {dd.code}",
        actor,
        store_id=dd.target_store_id,
        payload={"due_diligence_id": dd.id, "code": dd.code},
    )
    db.commit()
    return dd


def create_dd(
    db: Session,
    actor: ActorContext,
    payload: DueDiligenceCreate,
    idempotency_key: str | None = None,
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:dd")
    candidate = get_or_404(
        db, Candidate, payload.candidate_id, "PRODUCT_CANDIDATE_NOT_FOUND", "候选"
    )
    ensure_site_access(actor, candidate.target_store_id)
    if payload.target_store_id:
        ensure_site_access(actor, payload.target_store_id)
    dd = create_from_candidate(db, actor, candidate, target_store_id=payload.target_store_id)
    return dd_to_dict(db, dd, detail=True)


def list_dd(
    db: Session,
    actor: ActorContext,
    status: str | None = None,
    candidate_id: str | None = None,
    q: str | None = None,
    sort: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(DueDiligence, Candidate).join(Candidate, DueDiligence.candidate_id == Candidate.id)
    if status:
        query = query.filter(DueDiligence.status == status)
    if candidate_id:
        query = query.filter(
            or_(DueDiligence.candidate_id == candidate_id, Candidate.code == candidate_id)
        )
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                DueDiligence.code.ilike(like),
                Candidate.title.ilike(like),
                Candidate.code.ilike(like),
            )
        )
    if actor.site_ids is not None:
        sites = list(actor.site_ids)
        query = query.filter(
            or_(DueDiligence.target_store_id.is_(None), DueDiligence.target_store_id.in_(sites))
        )
    total = query.count()
    sort_key = (sort or "-updated_at").split(",")[0].strip()
    descending = sort_key.startswith("-")
    field_name = sort_key[1:] if descending else sort_key
    column = DD_SORT_FIELDS.get(field_name, DueDiligence.updated_at)
    order_col = column.desc() if descending else column.asc()
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    rows = query.order_by(order_col).offset((page - 1) * page_size).limit(page_size).all()
    items: list[dict[str, Any]] = []
    for dd, candidate in rows:
        item = _dd_fields(dd)
        item.update(
            {
                "candidate": _candidate_brief(candidate),
                "candidate_title": candidate.title,
                "candidate_code": candidate.code,
                "candidate_source_type": candidate.source_type,
                "candidate_thumbnail_url": candidate.thumbnail_url,
                "candidate_status": candidate.status,
            }
        )
        items.append(item)
    return page_result(items, page, page_size, total)


def summary_dd(db: Session, actor: ActorContext, q: str | None = None) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(DueDiligence.status).join(Candidate, DueDiligence.candidate_id == Candidate.id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                DueDiligence.code.ilike(like),
                Candidate.title.ilike(like),
                Candidate.code.ilike(like),
            )
        )
    if actor.site_ids is not None:
        sites = list(actor.site_ids)
        query = query.filter(
            or_(DueDiligence.target_store_id.is_(None), DueDiligence.target_store_id.in_(sites))
        )
    counts: dict[str, int] = {}
    for (status,) in query.all():
        counts[str(status)] = counts.get(str(status), 0) + 1
    return {
        "all": sum(counts.values()),
        "draft": counts.get("draft", 0),
        "pending_confirm": counts.get("pending_confirm", 0),
        "in_library": counts.get("in_library", 0),
        "returned": counts.get("returned", 0),
    }


def get_dd(db: Session, actor: ActorContext, dd_id: str) -> dict[str, Any]:
    actor.require("product:read")
    dd = resolve_dd(db, actor, dd_id)
    return dd_to_dict(db, dd, detail=True)


def patch_dd(
    db: Session, actor: ActorContext, dd_id: str, payload: DueDiligencePatch
) -> dict[str, Any]:
    actor.require("product:dd")
    dd = resolve_dd(db, actor, dd_id)
    if dd.status not in {"draft", "pending_confirm"}:
        raise DomainError("PRODUCT_DD_INVALID_STATE", "尽调当前状态不允许编辑", 422)
    _check_version(dd, payload.version)

    fields_set = payload.model_fields_set
    for field in (
        "product_cost",
        "logistics_cost",
        "sale_price",
        "target_roas",
        "platform_fee_pct",
        "refund_rate_pct",
    ):
        if field in fields_set:
            setattr(dd, field, getattr(payload, field))
    if "ops_suggestion" in fields_set and payload.ops_suggestion is not None:
        dd.ops_suggestion = _merge_ops(dd.ops_suggestion, payload.ops_suggestion, actor)

    _recalculate(dd)
    dd.updated_by = actor.user_id
    dd.version = (dd.version or 1) + 1
    add_timeline(
        db,
        "due_diligence",
        dd.id,
        "dd.updated",
        f"尽调 {dd.code} 更新输入",
        actor,
        store_id=dd.target_store_id,
        payload={"version": dd.version},
    )
    db.commit()
    return dd_to_dict(db, dd, detail=True)


def save_draft(
    db: Session, actor: ActorContext, dd_id: str, payload: DueDiligenceDraft | None = None
) -> dict[str, Any]:
    actor.require("product:dd")
    dd = resolve_dd(db, actor, dd_id)
    if dd.status != "draft":
        raise DomainError("PRODUCT_DD_INVALID_STATE", "仅草稿状态可保存草稿", 422)
    payload = payload or DueDiligenceDraft()
    _check_version(dd, payload.version)
    if payload.ops_suggestion is not None:
        dd.ops_suggestion = _merge_ops(dd.ops_suggestion, payload.ops_suggestion, actor)
    _recalculate(dd)
    dd.updated_by = actor.user_id
    dd.version = (dd.version or 1) + 1
    add_timeline(
        db,
        "due_diligence",
        dd.id,
        "dd.draft_saved",
        f"尽调 {dd.code} 保存草稿",
        actor,
        store_id=dd.target_store_id,
        payload={"version": dd.version},
    )
    db.commit()
    return dd_to_dict(db, dd, detail=True)


def submit_dd(
    db: Session,
    actor: ActorContext,
    dd_id: str,
    payload: DueDiligenceAction | None = None,
    idempotency_key: str | None = None,
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:dd")
    dd = resolve_dd(db, actor, dd_id)
    if dd.status == "pending_confirm":
        return dd_to_dict(db, dd, detail=True)
    if dd.status != "draft":
        raise DomainError("PRODUCT_DD_INVALID_STATE", "尽调当前状态不允许提交", 422)
    payload = payload or DueDiligenceAction()
    _check_version(dd, payload.version)

    missing: list[dict[str, str]] = []
    if dd.product_cost is None:
        missing.append({"field": "product_cost", "reason": "required", "message": "产品成本必填"})
    if dd.logistics_cost is None:
        missing.append({"field": "logistics_cost", "reason": "required", "message": "物流成本必填"})
    if dd.sale_price is None or dd.sale_price <= 0:
        missing.append({"field": "sale_price", "reason": "invalid", "message": "售价必须大于 0"})
    if dd.target_roas is None or dd.target_roas <= 0:
        missing.append({"field": "target_roas", "reason": "invalid", "message": "目标 ROAS 必须大于 0"})
    if missing:
        raise DomainError("PRODUCT_DD_COST_MISSING", "成本/售价/目标 ROAS 必填且需大于 0", 422, missing)

    _recalculate(dd)
    dd.status = "pending_confirm"
    dd.updated_by = actor.user_id
    dd.version = (dd.version or 1) + 1

    ops = dd.ops_suggestion or {}
    ai = dd.ai_suggestion or {}
    conclusion = ops.get("conclusion") or ai.get("conclusion")
    suggested_price = (
        ops.get("suggested_price")
        or ai.get("suggested_price")
        or dec_str(dd.sale_price)
    )
    add_timeline(
        db,
        "due_diligence",
        dd.id,
        "dd.submitted",
        f"尽调 {dd.code} 提交确认",
        actor,
        store_id=dd.target_store_id,
        payload={"conclusion": conclusion, "suggested_price": suggested_price},
    )
    emit_event(
        db,
        "product.due_diligence.completed",
        "due_diligence",
        dd.id,
        {
            "dd_id": dd.id,
            "code": dd.code,
            "candidate_id": dd.candidate_id,
            "status": dd.status,
            "conclusion": conclusion,
            "suggested_price": suggested_price,
        },
        actor=actor,
        store_id=dd.target_store_id,
        idempotency_key=f"product.due_diligence.completed:{dd.id}",
    )
    db.commit()
    return dd_to_dict(db, dd, detail=True)


def return_to_candidate(
    db: Session,
    actor: ActorContext,
    dd_id: str,
    payload: ReturnToCandidateRequest | None = None,
) -> dict[str, Any]:
    actor.require("product:dd")
    dd = resolve_dd(db, actor, dd_id)
    if dd.status == "in_library":
        raise DomainError("PRODUCT_DD_INVALID_STATE", "已入库尽调不允许退回候选", 422)
    if dd.status == "returned":
        return dd_to_dict(db, dd, detail=True)
    payload = payload or ReturnToCandidateRequest()
    _check_version(dd, payload.version)
    dd.status = "returned"
    dd.updated_by = actor.user_id
    dd.version = (dd.version or 1) + 1
    candidate = db.get(Candidate, dd.candidate_id)
    if candidate is not None:
        candidate.status = "pending"
        candidate.transferred_dd_id = None
        candidate.version = (candidate.version or 1) + 1
        add_timeline(
            db,
            "candidate",
            candidate.id,
            "candidate.returned_from_dd",
            f"候选 {candidate.code} 从尽调退回",
            actor,
            store_id=dd.target_store_id,
            payload={"due_diligence_id": dd.id, "reason": payload.reason},
        )
    add_timeline(
        db,
        "due_diligence",
        dd.id,
        "dd.returned",
        f"尽调 {dd.code} 退回候选",
        actor,
        store_id=dd.target_store_id,
        payload={"reason": payload.reason},
    )
    db.commit()
    return dd_to_dict(db, dd, detail=True)


def adopt_suggested_price(
    db: Session,
    actor: ActorContext,
    dd_id: str,
    payload: DueDiligenceAction | None = None,
) -> dict[str, Any]:
    actor.require("product:dd")
    dd = resolve_dd(db, actor, dd_id)
    if dd.status not in {"draft", "pending_confirm"}:
        raise DomainError("PRODUCT_DD_INVALID_STATE", "尽调当前状态不允许采纳建议售价", 422)
    payload = payload or DueDiligenceAction()
    _check_version(dd, payload.version)
    ai = dd.ai_suggestion or {}
    raw_price = ai.get("suggested_price") if isinstance(ai, dict) else None
    if raw_price in (None, ""):
        raise DomainError("PRODUCT_DD_AI_SUGGESTION_MISSING", "缺少 AI 建议售价", 422)
    suggested = to_decimal(raw_price)
    if suggested is None:
        raise DomainError("PRODUCT_DD_AI_SUGGESTION_MISSING", "AI 建议售价无效", 422)
    dd.sale_price = suggested
    _recalculate(dd)
    dd.updated_by = actor.user_id
    dd.version = (dd.version or 1) + 1
    add_timeline(
        db,
        "due_diligence",
        dd.id,
        "dd.adopted_suggested_price",
        f"尽调 {dd.code} 采纳建议售价 {suggested}",
        actor,
        store_id=dd.target_store_id,
        payload={"sale_price": dec_str(suggested)},
    )
    db.commit()
    return dd_to_dict(db, dd, detail=True)


def evidence(db: Session, actor: ActorContext, dd_id: str) -> dict[str, Any]:
    actor.require("product:read")
    dd = resolve_dd(db, actor, dd_id)
    ai = dd.ai_suggestion or {}
    artifacts: list[dict[str, Any]] = []
    candidate = db.get(Candidate, dd.candidate_id)
    if candidate is not None:
        try:
            from app.services import crawl as crawl_service

            artifacts = crawl_service.list_raw_artifacts(db, actor, candidate.id, by_candidate=True)
        except DomainError:
            artifacts = []
    return {
        "evidence": (ai.get("evidence") or []) if isinstance(ai, dict) else [],
        "model_version": ai.get("model_version") if isinstance(ai, dict) else None,
        "prompt_version": ai.get("prompt_version") if isinstance(ai, dict) else None,
        "agent_run_id": dd.agent_run_id or (ai.get("agent_run_id") if isinstance(ai, dict) else None),
        "artifacts": artifacts,
    }


def save_to_library(
    db: Session,
    actor: ActorContext,
    dd_id: str,
    payload: SaveToLibraryRequest | None = None,
    idempotency_key: str | None = None,
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:dd")
    dd = resolve_dd(db, actor, dd_id)
    from app.services import catalog as catalog_service

    if dd.status == "in_library" and dd.saved_to_spu_id:
        spu = db.get(Spu, dd.saved_to_spu_id)
        skus = (
            db.query(Sku).filter(Sku.spu_id == spu.id).order_by(Sku.created_at.asc()).all()
            if spu is not None
            else []
        )
        prov = (
            db.query(CatalogProvenance)
            .filter(
                CatalogProvenance.spu_id == spu.id,
                CatalogProvenance.source_dd_id == dd.id,
            )
            .order_by(CatalogProvenance.created_at.asc())
            .first()
            if spu is not None
            else None
        )
        return {
            "due_diligence": dd_to_dict(db, dd, detail=False),
            "spu": catalog_service.spu_brief(spu) if spu is not None else None,
            "skus": [catalog_service.sku_to_dict(s) for s in skus],
            "provenance": catalog_service.provenance_to_dict(prov) if prov is not None else None,
        }

    locked = db.query(DueDiligence).filter(DueDiligence.id == dd.id).with_for_update().first()
    if locked is not None:
        dd = locked
    payload = payload or SaveToLibraryRequest()
    _check_version(dd, payload.version)

    if dd.status != "pending_confirm":
        raise DomainError("PRODUCT_DD_NOT_COMPLETED", "尽调未完成（需处于 pending_confirm）", 422)
    ops = dd.ops_suggestion or {}
    conclusion = ops.get("conclusion") if isinstance(ops, dict) else None
    if not conclusion:
        raise DomainError("PRODUCT_DD_OPS_CONCLUSION_REQUIRED", "缺少运营结论", 422)
    if conclusion != "shelvable":
        raise DomainError("PRODUCT_DD_NOT_SHELVABLE", "运营结论非可上架", 422)

    candidate = db.get(Candidate, dd.candidate_id)
    spu_name = (candidate.title if candidate is not None else None) or "未命名商品"
    parsed = (candidate.parsed_fields or {}) if candidate is not None else {}
    spu = Spu(
        code=next_code(db, Spu.code, "SPU-", start=1001, pad=4),
        name=spu_name[:512],
        category=(candidate.category if candidate is not None and candidate.category else ""),
        brand=candidate.brand if candidate is not None else None,
        supplier=None,
        source_type="dd_import",
        source_dd_id=dd.id,
        source_candidate_id=dd.candidate_id,
        status="normal",
        cost_price=dd.product_cost if dd.product_cost is not None else Decimal("0"),
        suggested_price=dd.sale_price if dd.sale_price is not None else Decimal("0"),
        currency=dd.currency or "USD",
        core_selling_points=parsed.get("core_selling_points") or [],
        specs=parsed.get("specs") or {},
        images=candidate.images if candidate is not None and candidate.images else [],
        created_by=actor.user_id,
    )
    db.add(spu)
    db.flush()

    sku_inputs = payload.skus if payload.skus else None
    explicit_codes: list[str] = []
    if sku_inputs:
        explicit_codes = [s.code for s in sku_inputs if s.code]
        if len(explicit_codes) != len(set(explicit_codes)):
            raise DomainError("PRODUCT_SKU_DUPLICATE", "SKU 编码重复", 409)
        if explicit_codes:
            conflict = db.query(Sku.id).filter(Sku.code.in_(explicit_codes)).first()
            if conflict is not None:
                raise DomainError("PRODUCT_SKU_DUPLICATE", "SKU 编码重复", 409, {"codes": explicit_codes})

    created_skus: list[Sku] = []
    if sku_inputs:
        for sku_in in sku_inputs:
            code = sku_in.code or next_code(db, Sku.code, "SKU-", start=1, pad=3)
            sku = Sku(
                spu_id=spu.id,
                code=code,
                name=(sku_in.name or spu_name)[:256],
                attributes=to_jsonable(sku_in.attributes or {}),
                cost_baseline=(
                    sku_in.cost_baseline
                    if sku_in.cost_baseline is not None
                    else (dd.product_cost if dd.product_cost is not None else Decimal("0"))
                ),
                suggested_price=(
                    sku_in.suggested_price
                    if sku_in.suggested_price is not None
                    else dd.sale_price
                ),
                status="active",
                created_by=actor.user_id,
            )
            db.add(sku)
            db.flush()
            created_skus.append(sku)
    else:
        sku = Sku(
            spu_id=spu.id,
            code=next_code(db, Sku.code, "SKU-", start=1, pad=3),
            name=spu_name[:256],
            attributes={},
            cost_baseline=dd.product_cost if dd.product_cost is not None else Decimal("0"),
            suggested_price=dd.sale_price,
            status="active",
            created_by=actor.user_id,
        )
        db.add(sku)
        db.flush()
        created_skus.append(sku)

    prov = CatalogProvenance(
        spu_id=spu.id,
        source_type="dd_import",
        source_dd_id=dd.id,
        uploaded_by=actor.user_id,
        uploaded_at=utcnow(),
        reason=(ops.get("note") if isinstance(ops, dict) and ops.get("note") else "尽调通过后入库"),
        files=[],
        snapshot=to_jsonable(
            {
                "candidate_code": candidate.code if candidate is not None else None,
                "dd_code": dd.code,
                "product_cost": dec_str(dd.product_cost),
                "sale_price": dec_str(dd.sale_price),
                "ops_conclusion": conclusion,
            }
        ),
    )
    db.add(prov)
    db.flush()

    dd.status = "in_library"
    dd.saved_to_spu_id = spu.id
    dd.updated_by = actor.user_id
    dd.version = (dd.version or 1) + 1

    sku_codes = [s.code for s in created_skus]
    add_timeline(
        db,
        "spu",
        spu.id,
        "product.created",
        f"从尽调 {dd.code} 创建商品 {spu.code}",
        actor,
        store_id=dd.target_store_id,
        payload={"spu_id": spu.id, "source_dd_id": dd.id, "sku_codes": sku_codes},
    )
    add_timeline(
        db,
        "due_diligence",
        dd.id,
        "dd.saved_to_library",
        f"尽调 {dd.code} 保存到商品库 {spu.code}",
        actor,
        store_id=dd.target_store_id,
        payload={"spu_id": spu.id, "sku_codes": sku_codes},
    )
    emit_event(
        db,
        "product.product.created",
        "spu",
        spu.id,
        {
            "spu_id": spu.id,
            "code": spu.code,
            "source_type": "dd_import",
            "sku_codes": sku_codes,
            "source_dd_id": dd.id,
        },
        actor=actor,
        store_id=dd.target_store_id,
        idempotency_key=f"product.product.created:{spu.id}",
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError("PRODUCT_SKU_DUPLICATE", "SKU 编码重复", 409) from exc

    return {
        "due_diligence": dd_to_dict(db, dd, detail=False),
        "spu": catalog_service.spu_brief(spu),
        "skus": [catalog_service.sku_to_dict(s) for s in created_skus],
        "provenance": catalog_service.provenance_to_dict(prov),
    }


def save_ai_suggestion(
    db: Session,
    actor: ActorContext,
    dd: DueDiligence | str,
    suggestion: Any,
    *,
    agent_run_id: str | None = None,
    commit: bool = True,
) -> dict[str, Any]:
    actor.require("product:dd")
    if isinstance(dd, str):
        dd_obj = resolve_dd(db, actor, dd)
    else:
        dd_obj = dd
        ensure_site_access(actor, dd_obj.target_store_id)
    if hasattr(suggestion, "model_dump"):
        raw = suggestion.model_dump()
    elif isinstance(suggestion, dict):
        raw = dict(suggestion)
    else:
        raw = {"value": suggestion}
    ai = to_jsonable(raw)
    if not isinstance(ai, dict):
        ai = {"value": ai}
    ai.setdefault("status", "generated")
    ai.setdefault("generated_at", dt_str(utcnow()))

    risk = raw.get("risk_checks") if isinstance(raw, dict) else None
    if risk is None and isinstance(raw, dict):
        risk = raw.get("risk_summary")
    risk_list = risk if isinstance(risk, list) else ([] if risk is None else [risk])

    potential = raw.get("potential_score") if isinstance(raw, dict) else None
    if potential is None:
        potential = ai.get("potential_score")
    if potential is not None:
        try:
            dd_obj.potential_score = int(potential)
        except (TypeError, ValueError):
            pass

    run_id = agent_run_id or ai.get("agent_run_id") or actor.agent_run_id
    if run_id:
        dd_obj.agent_run_id = str(run_id)
        ai.setdefault("agent_run_id", str(run_id))

    dd_obj.ai_suggestion = ai
    dd_obj.risk_checks = to_jsonable(risk_list)
    dd_obj.updated_by = actor.user_id
    dd_obj.version = (dd_obj.version or 1) + 1
    add_timeline(
        db,
        "due_diligence",
        dd_obj.id,
        "dd.ai_generated",
        f"尽调 {dd_obj.code} 写入 AI 建议",
        actor,
        store_id=dd_obj.target_store_id,
        payload={"agent_run_id": dd_obj.agent_run_id, "conclusion": ai.get("conclusion")},
    )
    if commit:
        db.commit()
    else:
        db.flush()
    return dd_to_dict(db, dd_obj, detail=False)
