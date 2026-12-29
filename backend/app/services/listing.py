from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.adapters.platform import platform_stub
from app.auth import ActorContext, ensure_site_access
from app.database import SessionLocal
from app.envelope import dt_str, page_result
from app.errors import DomainError, business_error, not_found, validation_error
from app.models import (
    Asset,
    ContentDraft,
    EventInbox,
    Listing,
    ListingPublishRecord,
    ProductAsset,
    Spu,
    TimelineEvent,
)
from app.schemas import ListingActionRequest, ListingPublishRequest
from app.services.common import add_timeline, emit_event, get_or_404, new_id, utcnow


def _spu_brief(spu: Spu) -> dict[str, Any]:
    try:
        from app.services.catalog import spu_brief

        return spu_brief(spu)
    except Exception:  # pragma: no cover - fallback while parallel modules load
        return {
            "id": spu.id,
            "code": getattr(spu, "code", None),
            "name": getattr(spu, "name", None),
            "status": getattr(spu, "status", None),
            "category": getattr(spu, "category", None),
        }


def _resolve_spu(db: Session, spu_id: str) -> Spu:
    spu = db.get(Spu, spu_id) if spu_id else None
    if spu is None and spu_id:
        spu = db.query(Spu).filter(Spu.code == spu_id).first()
    if spu is None:
        raise not_found("PRODUCT_PRODUCT_NOT_FOUND", "商品不存在")
    return spu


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


def record_to_dict(record: ListingPublishRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "listing_id": record.listing_id,
        "action": record.action,
        "attempt_no": record.attempt_no,
        "idempotency_key": record.idempotency_key,
        "status": record.status,
        "request_summary": record.request_summary or {},
        "response_summary": record.response_summary or {},
        "error_code": record.error_code,
        "error_message": record.error_message,
        "approval_id": record.approval_id,
        "agent_run_id": record.agent_run_id,
        "operator_id": record.operator_id,
        "started_at": dt_str(record.started_at),
        "finished_at": dt_str(record.finished_at),
        "created_at": dt_str(record.created_at),
    }


def listing_to_dict(db: Session, listing: Listing, detail: bool = False) -> dict[str, Any]:
    store = platform_stub.get_store(listing.store_id)
    data: dict[str, Any] = {
        "id": listing.id,
        "spu_id": listing.spu_id,
        "sku_id": listing.sku_id,
        "store_id": listing.store_id,
        "store_code": store.get("store_code", ""),
        "content_draft_id": listing.content_draft_id,
        "status": listing.status,
        "previous_status": listing.previous_status,
        "platform": listing.platform,
        "platform_product_id": listing.platform_product_id,
        "platform_handle": listing.platform_handle,
        "platform_admin_url": listing.platform_admin_url,
        "failure_code": listing.failure_code,
        "failure_message": listing.failure_message,
        "last_published_at": dt_str(listing.last_published_at),
        "last_synced_at": dt_str(listing.last_synced_at),
        "published_by": listing.published_by,
        "created_at": dt_str(listing.created_at),
        "updated_at": dt_str(listing.updated_at),
        "version": listing.version,
    }
    if detail:
        records = (
            db.query(ListingPublishRecord)
            .filter(ListingPublishRecord.listing_id == listing.id)
            .order_by(ListingPublishRecord.attempt_no.desc(), ListingPublishRecord.created_at.desc())
            .all()
        )
        timeline = (
            db.query(TimelineEvent)
            .filter(TimelineEvent.entity_type == "listing", TimelineEvent.entity_id == listing.id)
            .order_by(TimelineEvent.created_at.asc(), TimelineEvent.id.asc())
            .all()
        )
        data["records"] = [record_to_dict(r) for r in records]
        data["timeline"] = [_timeline_to_dict(e) for e in timeline]
    return data


def _normalize_items(payload: ListingPublishRequest) -> list[dict[str, str | None]]:
    if payload.items:
        return [{"store_id": item.store_id, "content_draft_id": item.content_draft_id} for item in payload.items]
    if payload.store_id:
        return [{"store_id": payload.store_id, "content_draft_id": payload.content_draft_id}]
    raise validation_error("store_id 或 items 至少提供一个", [{"field": "items", "reason": "required", "message": "缺少目标店铺"}])


def precheck_listing(db: Session, actor: ActorContext, payload: ListingPublishRequest | dict[str, Any]) -> dict[str, Any]:
    if isinstance(payload, dict):
        payload = ListingPublishRequest.model_validate(payload)
    spu = _resolve_spu(db, payload.spu_id)
    raw_items = _normalize_items(payload)

    checked: list[dict[str, Any]] = []
    for item in raw_items:
        store_id = item["store_id"]
        assert store_id is not None
        ensure_site_access(actor, store_id)

        connection = platform_stub.get_store_connection(store_id)
        if not connection.get("connected"):
            raise business_error("PRODUCT_STORE_NOT_CONNECTED", "店铺未授权或连接异常")

        content_draft_id = item.get("content_draft_id")
        if content_draft_id:
            draft = db.get(ContentDraft, content_draft_id)
            if (
                draft is None
                or draft.spu_id != spu.id
                or draft.store_id != store_id
                or draft.status != "published"
            ):
                raise business_error("PRODUCT_LISTING_CONTENT_REQUIRED", "缺少已发布详情页或详情页与商品/站点不匹配")
        else:
            draft = (
                db.query(ContentDraft)
                .filter(
                    ContentDraft.spu_id == spu.id,
                    ContentDraft.store_id == store_id,
                    ContentDraft.status == "published",
                )
                .order_by(ContentDraft.published_at.desc(), ContentDraft.revision.desc())
                .first()
            )
            if draft is None:
                raise business_error("PRODUCT_LISTING_CONTENT_REQUIRED", "缺少已发布详情页，请先生成并发布详情页")

        has_asset = (
            db.query(ProductAsset.id)
            .join(Asset, Asset.id == ProductAsset.asset_id)
            .filter(
                ProductAsset.spu_id == spu.id,
                Asset.status == "active",
                Asset.compliance_status == "passed",
            )
            .first()
        )
        if has_asset is None:
            raise business_error("PRODUCT_LISTING_CONTENT_REQUIRED", "缺少可用素材，请先选用入库素材")

        existing = (
            db.query(Listing)
            .filter(Listing.spu_id == spu.id, Listing.store_id == store_id)
            .first()
        )
        store = platform_stub.get_store(store_id)
        mode = "update" if existing is not None else payload.mode
        checked.append(
            {
                "store_id": store_id,
                "store_code": store.get("store_code", ""),
                "content_draft_id": draft.id,
                "content_revision": draft.revision,
                "listing_id": existing.id if existing else None,
                "listing_status": existing.status if existing else None,
                "mode": mode,
                "action": "update" if existing is not None else "publish",
            }
        )

    needs_approval = len(checked) > 1 or actor.source == "agent"
    parts = [
        f"{'更新' if it['mode'] == 'update' else '发布'} {it['store_code']}（详情页 rev{it['content_revision']}）"
        for it in checked
    ]
    impact = f"将对 {spu.name} 执行上架：{'；'.join(parts)}；仅创建/更新商品 Listing，不涉及广告、价格或库存变更。"

    return {
        "spu": _spu_brief(spu),
        "items": checked,
        "needs_approval": needs_approval,
        "impact": impact,
    }


def _next_attempt_no(db: Session, listing_id: str) -> int:
    max_no = (
        db.query(func.max(ListingPublishRecord.attempt_no))
        .filter(ListingPublishRecord.listing_id == listing_id)
        .scalar()
    )
    return int(max_no or 0) + 1


def publish_listings(
    db: Session,
    actor: ActorContext,
    payload: ListingPublishRequest | dict[str, Any],
    *,
    idempotency_key: str | None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:listing")
    if isinstance(payload, dict):
        payload = ListingPublishRequest.model_validate(payload)
    run_id = agent_run_id or actor.agent_run_id
    if not idempotency_key:
        raise validation_error(
            "缺少 Idempotency-Key",
            [{"field": "Idempotency-Key", "reason": "required", "message": "Idempotency-Key 必填"}],
        )

    pre = precheck_listing(db, actor, payload)
    spu_id = pre["spu"]["id"]
    spu_name = pre["spu"].get("name") or spu_id
    needs_approval = bool(pre["needs_approval"])
    impact = pre["impact"]

    results: list[dict[str, Any]] = []
    approval_ids: list[str] = []

    for item in pre["items"]:
        store_id = item["store_id"]
        store_code = item["store_code"]
        record_key = f"{idempotency_key}:{spu_id}:{store_id}"

        existing_record = (
            db.query(ListingPublishRecord)
            .filter(ListingPublishRecord.idempotency_key == record_key)
            .first()
        )
        if existing_record is not None:
            result = {
                "store_id": store_id,
                "store_code": store_code,
                "listing_id": existing_record.listing_id,
                "record_id": existing_record.id,
                "status": existing_record.status,
            }
            if existing_record.approval_id:
                result["approval_id"] = existing_record.approval_id
                if existing_record.approval_id not in approval_ids:
                    approval_ids.append(existing_record.approval_id)
            results.append(result)
            continue

        listing = (
            db.query(Listing)
            .filter(Listing.spu_id == spu_id, Listing.store_id == store_id)
            .first()
        )
        if listing is None:
            listing = Listing(
                id=new_id(),
                spu_id=spu_id,
                store_id=store_id,
                status="not_published",
                previous_status="not_published",
                platform="shopify",
                content_draft_id=item["content_draft_id"],
                created_at=utcnow(),
                updated_at=utcnow(),
                version=1,
            )
            db.add(listing)
            db.flush()
            old_status = "not_published"
        else:
            old_status = listing.status
            listing.content_draft_id = item["content_draft_id"]
            listing.version = (listing.version or 1) + 1
            listing.updated_at = utcnow()

        attempt_no = _next_attempt_no(db, listing.id)
        record_status = "awaiting_approval" if needs_approval else "queued"
        record = ListingPublishRecord(
            id=new_id(),
            listing_id=listing.id,
            action="publish",
            attempt_no=attempt_no,
            idempotency_key=record_key,
            status=record_status,
            request_summary={
                "spu_id": spu_id,
                "store_id": store_id,
                "store_code": store_code,
                "content_draft_id": item["content_draft_id"],
                "content_revision": item["content_revision"],
                "mode": item["mode"],
                "source": actor.source,
            },
            response_summary={},
            approval_id=None,
            agent_run_id=run_id,
            operator_id=actor.user_id,
            created_at=utcnow(),
        )

        if needs_approval:
            listing.previous_status = old_status
            listing.status = "awaiting_approval"
            db.add(record)
            db.flush()
            approval = platform_stub.create_approval(
                object_type="product.listing",
                object_id=listing.id,
                idempotency_key=f"product.listing_publish:{record.id}",
                title=f"上架 {spu_name} → {store_code}",
                risk_level="R2",
                impact=impact,
                reason=f"{actor.source} 发起上架 {spu_name} 到 {store_code}",
                correlation={"record_id": record.id, "agent_run_id": run_id},
                requested_by=actor.user_id,
            )
            record.approval_id = approval["id"]
            add_timeline(
                db,
                "listing",
                listing.id,
                "listing.awaiting_approval",
                f"上架 {spu_name} 到 {store_code} 等待审批",
                actor,
                store_id=store_id,
                payload={
                    "record_id": record.id,
                    "approval_id": approval["id"],
                    "spu_id": spu_id,
                    "content_draft_id": item["content_draft_id"],
                },
            )
            approval_ids.append(approval["id"])
            result = {
                "store_id": store_id,
                "store_code": store_code,
                "listing_id": listing.id,
                "record_id": record.id,
                "status": "awaiting_approval",
                "approval_id": approval["id"],
            }
        else:
            listing.previous_status = old_status
            listing.status = "publishing"
            db.add(record)
            db.flush()
            add_timeline(
                db,
                "listing",
                listing.id,
                "listing.publishing",
                f"上架 {spu_name} 到 {store_code} 已排队",
                actor,
                store_id=store_id,
                payload={
                    "record_id": record.id,
                    "spu_id": spu_id,
                    "content_draft_id": item["content_draft_id"],
                },
            )
            result = {
                "store_id": store_id,
                "store_code": store_code,
                "listing_id": listing.id,
                "record_id": record.id,
                "status": "queued",
            }
        results.append(result)

    db.commit()
    return {"results": results, "approval_ids": approval_ids}


def process_record(record_id: str) -> dict[str, Any] | None:
    db = SessionLocal()
    try:
        record = db.get(ListingPublishRecord, record_id)
        if record is None:
            return None
        if record.status != "queued":
            return record_to_dict(record)

        if record.approval_id:
            approval = platform_stub.get_approval(record.approval_id)
            if approval is None or approval.get("status") != "approved":
                return record_to_dict(record)

        listing = db.get(Listing, record.listing_id)
        if listing is None:
            return record_to_dict(record)

        try:
            record.status = "running"
            record.started_at = utcnow()
            listing.status = "publishing"
            listing.updated_at = utcnow()
            db.commit()

            if record.action == "unpublish":
                result = platform_stub.unpublish_shopify_product(
                    listing.store_id, listing.platform_product_id
                )
                record.status = "succeeded"
                record.response_summary = result or {}
                record.finished_at = utcnow()
                listing.status = "unpublished"
                listing.last_synced_at = utcnow()
                listing.failure_code = None
                listing.failure_message = None
                listing.updated_at = utcnow()
                add_timeline(
                    db,
                    "listing",
                    listing.id,
                    "listing.unpublished",
                    "Listing 已下架",
                    None,
                    store_id=listing.store_id,
                    payload={"record_id": record.id, "spu_id": listing.spu_id},
                )
                db.commit()
            else:
                payload = record.request_summary or {}
                result = platform_stub.upsert_shopify_product(
                    listing.store_id, payload, idempotency_key=record.idempotency_key
                )
                now = utcnow()
                record.status = "succeeded"
                record.response_summary = result
                record.finished_at = now
                listing.status = "published"
                listing.platform_product_id = result.get("platform_product_id")
                listing.platform_handle = result.get("platform_handle")
                listing.platform_admin_url = result.get("platform_admin_url")
                listing.last_published_at = now
                listing.last_synced_at = now
                listing.published_by = record.operator_id
                listing.failure_code = None
                listing.failure_message = None
                listing.updated_at = now
                add_timeline(
                    db,
                    "listing",
                    listing.id,
                    "listing.published",
                    "Listing 发布成功",
                    None,
                    store_id=listing.store_id,
                    payload={
                        "record_id": record.id,
                        "spu_id": listing.spu_id,
                        "platform_product_id": listing.platform_product_id,
                    },
                )
                emit_event(
                    db,
                    "product.listing.published",
                    "listing",
                    listing.id,
                    {
                        "listing_id": listing.id,
                        "spu_id": listing.spu_id,
                        "store_id": listing.store_id,
                        "platform_product_id": listing.platform_product_id,
                        "record_id": record.id,
                        "agent_run_id": record.agent_run_id,
                    },
                    store_id=listing.store_id,
                    idempotency_key=f"listing.published:{record.id}",
                )
                db.commit()
            db.refresh(record)
            return record_to_dict(record)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            record = db.get(ListingPublishRecord, record_id)
            if record is None:
                return None
            listing = db.get(Listing, record.listing_id)
            error_code = getattr(exc, "code", None) or "PRODUCT_LISTING_PUBLISH_FAILED"
            error_message = str(exc)
            record.status = "failed"
            record.error_code = error_code
            record.error_message = error_message
            record.finished_at = utcnow()
            if listing is not None:
                listing.status = "failed"
                listing.failure_code = error_code
                listing.failure_message = error_message
                listing.updated_at = utcnow()
                add_timeline(
                    db,
                    "listing",
                    listing.id,
                    "listing.failed",
                    f"Listing 发布失败：{error_message}",
                    None,
                    store_id=listing.store_id,
                    payload={
                        "record_id": record.id,
                        "spu_id": listing.spu_id,
                        "error_code": error_code,
                    },
                )
                emit_event(
                    db,
                    "product.listing.failed",
                    "listing",
                    listing.id,
                    {
                        "listing_id": listing.id,
                        "spu_id": listing.spu_id,
                        "store_id": listing.store_id,
                        "record_id": record.id,
                        "error_code": error_code,
                        "error_message": error_message,
                        "retryable": True,
                    },
                    store_id=listing.store_id,
                    idempotency_key=f"listing.failed:{record.id}",
                )
            db.commit()
            return record_to_dict(record)
    finally:
        db.close()


def _inbox_event_type(decision: str) -> str:
    if decision in ("approve", "reject"):
        return "platform.approval.decided"
    if decision == "transfer":
        return "platform.approval.transferred"
    return f"platform.approval.{decision}"


def _get_or_create_inbox(db: Session, event_id: str, decision: str) -> EventInbox:
    inbox = db.query(EventInbox).filter(EventInbox.event_id == event_id).first()
    if inbox is None:
        inbox = EventInbox(
            id=new_id(),
            event_id=event_id,
            event_type=_inbox_event_type(decision),
            idempotency_key=event_id,
            status="received",
            received_at=utcnow(),
        )
        db.add(inbox)
    return inbox


def handle_approval_decision(
    db: Session,
    approval_id: str,
    decision: str,
    *,
    event_id: str | None = None,
    note: str | None = None,
    decided_by: str | None = None,
) -> dict[str, Any]:
    event_id = event_id or f"evt_{uuid.uuid4().hex}"
    existing_inbox = db.query(EventInbox).filter(EventInbox.event_id == event_id).first()
    if existing_inbox is not None and existing_inbox.status == "processed":
        return {
            "status": "duplicate",
            "event_id": event_id,
            "processed_at": dt_str(existing_inbox.processed_at),
        }

    record = (
        db.query(ListingPublishRecord)
        .filter(ListingPublishRecord.approval_id == approval_id)
        .first()
    )
    if record is None:
        inbox = _get_or_create_inbox(db, event_id, decision)
        inbox.status = "retry"
        inbox.last_error = f"listing_publish_record not found for approval_id={approval_id}"
        inbox.processed_at = None
        db.commit()
        return {"status": "retry", "approval_id": approval_id, "event_id": event_id}

    listing = db.get(Listing, record.listing_id)
    if listing is None:
        inbox = _get_or_create_inbox(db, event_id, decision)
        inbox.status = "retry"
        inbox.last_error = f"listing not found for record {record.id}"
        inbox.processed_at = None
        db.commit()
        return {"status": "retry", "record_id": record.id, "event_id": event_id}

    inbox = _get_or_create_inbox(db, event_id, decision)

    if decision in ("transferred", "transfer"):
        add_timeline(
            db,
            "listing",
            listing.id,
            "listing.approval_transferred",
            "上架审批已转交",
            None,
            store_id=listing.store_id,
            payload={
                "approval_id": approval_id,
                "record_id": record.id,
                "note": note,
                "decided_by": decided_by,
            },
        )
        inbox.status = "processed"
        inbox.last_error = None
        inbox.processed_at = utcnow()
        db.commit()
        return {"status": "transferred", "record_id": record.id, "listing_id": listing.id}

    if record.status != "awaiting_approval" or listing.status != "awaiting_approval":
        inbox.status = "processed"
        inbox.last_error = None
        inbox.processed_at = utcnow()
        db.commit()
        return {
            "status": "ignored",
            "record_id": record.id,
            "listing_id": listing.id,
            "record_status": record.status,
            "listing_status": listing.status,
        }

    if decision == "approve":
        record.status = "queued"
        record.error_code = None
        record.error_message = None
        listing.status = "publishing"
        listing.updated_at = utcnow()
        add_timeline(
            db,
            "listing",
            listing.id,
            "listing.approval_approved",
            "上架审批通过，进入发布队列",
            None,
            store_id=listing.store_id,
            payload={
                "approval_id": approval_id,
                "record_id": record.id,
                "note": note,
                "decided_by": decided_by,
            },
        )
        inbox.status = "processed"
        inbox.last_error = None
        inbox.processed_at = utcnow()
        db.commit()
        return {"status": "approve", "record_id": record.id, "listing_id": listing.id}

    if decision in ("reject", "cancelled", "expired"):
        now = utcnow()
        record.status = "failed"
        record.error_code = "APPROVAL_REJECTED"
        record.error_message = note or f"审批未通过（{decision}）"
        record.finished_at = now
        restore_status = listing.previous_status or "not_published"
        listing.status = restore_status
        listing.failure_code = "APPROVAL_REJECTED"
        listing.failure_message = note or f"审批未通过（{decision}）"
        listing.updated_at = now
        add_timeline(
            db,
            "listing",
            listing.id,
            "listing.failed",
            f"上架审批未通过（{decision}）",
            None,
            store_id=listing.store_id,
            payload={
                "approval_id": approval_id,
                "record_id": record.id,
                "decision": decision,
                "note": note,
                "decided_by": decided_by,
                "restored_status": restore_status,
            },
        )
        inbox.status = "processed"
        inbox.last_error = None
        inbox.processed_at = now
        db.commit()
        return {"status": decision, "record_id": record.id, "listing_id": listing.id}

    inbox.status = "processed"
    inbox.last_error = None
    inbox.processed_at = utcnow()
    db.commit()
    return {"status": "ignored", "record_id": record.id, "listing_id": listing.id, "decision": decision}


def list_listings(
    db: Session,
    actor: ActorContext,
    *,
    spu_ids: list[str] | str | None = None,
    q: str | None = None,
    store_id: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    if store_id:
        ensure_site_access(actor, store_id)

    query = db.query(Listing, Spu).join(Spu, Spu.id == Listing.spu_id)
    if store_id:
        query = query.filter(Listing.store_id == store_id)
    elif actor.site_ids is not None:
        query = query.filter(Listing.store_id.in_(list(actor.site_ids)))
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        if statuses:
            query = query.filter(Listing.status.in_(statuses))
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(Spu.name.ilike(pattern) | Spu.code.ilike(pattern))
    if spu_ids:
        tokens = [spu_ids] if isinstance(spu_ids, str) else list(spu_ids)
        raw: list[str] = []
        for token in tokens:
            raw.extend([t.strip() for t in str(token).split(",") if t.strip()])
        if raw:
            resolved = (
                db.query(Spu.id)
                .filter((Spu.id.in_(raw)) | (Spu.code.in_(raw)))
                .all()
            )
            resolved_ids = [row[0] for row in resolved]
            if not resolved_ids:
                page = max(1, page or 1)
                page_size = min(100, max(1, page_size or 20))
                return page_result([], page, page_size, 0)
            query = query.filter(Listing.spu_id.in_(resolved_ids))

    rows = query.order_by(Spu.created_at.desc(), Listing.created_at.desc()).all()

    grouped: dict[str, dict[str, Any]] = {}
    for listing, spu in rows:
        if spu.id not in grouped:
            grouped[spu.id] = {"spu": _spu_brief(spu), "listings": []}
        grouped[spu.id]["listings"].append(listing_to_dict(db, listing, detail=False))

    items = list(grouped.values())
    page = max(1, page or 1)
    page_size = min(100, max(1, page_size or 20))
    total = len(items)
    start = (page - 1) * page_size
    return page_result(items[start : start + page_size], page, page_size, total)


def get_listing(db: Session, actor: ActorContext, listing_id: str) -> dict[str, Any]:
    actor.require("product:read")
    listing = get_or_404(db, Listing, listing_id, "PRODUCT_LISTING_NOT_FOUND", "Listing")
    ensure_site_access(actor, listing.store_id)
    return listing_to_dict(db, listing, detail=True)


def list_records(
    db: Session,
    actor: ActorContext,
    listing_id: str,
    *,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    listing = get_or_404(db, Listing, listing_id, "PRODUCT_LISTING_NOT_FOUND", "Listing")
    ensure_site_access(actor, listing.store_id)
    query = db.query(ListingPublishRecord).filter(ListingPublishRecord.listing_id == listing.id)
    page = max(1, page or 1)
    page_size = min(100, max(1, page_size or 20))
    total = query.count()
    rows = (
        query.order_by(ListingPublishRecord.attempt_no.desc(), ListingPublishRecord.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return page_result([record_to_dict(r) for r in rows], page, page_size, total)


def retry_listing(
    db: Session,
    actor: ActorContext,
    listing_id: str,
    payload: ListingActionRequest,
    *,
    idempotency_key: str | None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:listing")
    run_id = agent_run_id or actor.agent_run_id
    listing = get_or_404(db, Listing, listing_id, "PRODUCT_LISTING_NOT_FOUND", "Listing")
    ensure_site_access(actor, listing.store_id)
    if listing.status != "failed":
        raise business_error("PRODUCT_LISTING_INVALID_STATE", "仅失败的 Listing 可重试")

    idem = idempotency_key or f"retry:{uuid.uuid4().hex}"
    key = f"{idem}:{listing.id}"
    existing = (
        db.query(ListingPublishRecord)
        .filter(ListingPublishRecord.idempotency_key == key)
        .first()
    )
    if existing is not None:
        return {
            "listing": listing_to_dict(db, listing, detail=True),
            "record": record_to_dict(existing),
        }

    spu = db.get(Spu, listing.spu_id)
    spu_name = spu.name if spu else listing.spu_id
    store = platform_stub.get_store(listing.store_id)
    store_code = store.get("store_code", "")

    old_status = listing.status
    listing.previous_status = old_status
    listing.version = (listing.version or 1) + 1
    listing.updated_at = utcnow()

    attempt_no = _next_attempt_no(db, listing.id)
    needs_approval = actor.source == "agent"
    record = ListingPublishRecord(
        id=new_id(),
        listing_id=listing.id,
        action="retry",
        attempt_no=attempt_no,
        idempotency_key=key,
        status="awaiting_approval" if needs_approval else "queued",
        request_summary={
            "spu_id": listing.spu_id,
            "store_id": listing.store_id,
            "content_draft_id": listing.content_draft_id,
            "reason": payload.reason if payload else None,
            "mode": "retry",
        },
        response_summary={},
        approval_id=None,
        agent_run_id=run_id,
        operator_id=actor.user_id,
        created_at=utcnow(),
    )
    db.add(record)
    db.flush()

    if needs_approval:
        listing.status = "awaiting_approval"
        approval = platform_stub.create_approval(
            object_type="product.listing",
            object_id=listing.id,
            idempotency_key=f"product.listing_publish:{record.id}",
            title=f"重试上架 {spu_name} → {store_code}",
            risk_level="R2",
            impact=f"重试上架 {spu_name} 到 {store_code}；仅创建/更新商品 Listing，不涉及广告、价格或库存变更。",
            reason=(payload.reason if payload else None) or f"{actor.source} 发起重试上架",
            correlation={"record_id": record.id, "agent_run_id": run_id},
            requested_by=actor.user_id,
        )
        record.approval_id = approval["id"]
        add_timeline(
            db,
            "listing",
            listing.id,
            "listing.awaiting_approval",
            f"重试上架 {spu_name} 到 {store_code} 等待审批",
            actor,
            store_id=listing.store_id,
            payload={"record_id": record.id, "approval_id": approval["id"], "spu_id": listing.spu_id},
        )
    else:
        listing.status = "publishing"
        add_timeline(
            db,
            "listing",
            listing.id,
            "listing.publishing",
            f"重试上架 {spu_name} 到 {store_code} 已排队",
            actor,
            store_id=listing.store_id,
            payload={"record_id": record.id, "spu_id": listing.spu_id},
        )

    db.commit()
    db.refresh(listing)
    db.refresh(record)
    return {
        "listing": listing_to_dict(db, listing, detail=True),
        "record": record_to_dict(record),
    }


def unpublish_listing(
    db: Session,
    actor: ActorContext,
    listing_id: str,
    payload: ListingActionRequest,
    *,
    idempotency_key: str | None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:listing")
    run_id = agent_run_id or actor.agent_run_id
    listing = get_or_404(db, Listing, listing_id, "PRODUCT_LISTING_NOT_FOUND", "Listing")
    ensure_site_access(actor, listing.store_id)
    if not payload or not payload.confirm:
        raise business_error("PRODUCT_LISTING_CONFIRM_REQUIRED", "下架需人工确认")

    idem = idempotency_key or f"unpublish:{uuid.uuid4().hex}"
    key = f"{idem}:{listing.id}"
    existing = (
        db.query(ListingPublishRecord)
        .filter(ListingPublishRecord.idempotency_key == key)
        .first()
    )
    if existing is not None:
        return {
            "listing": listing_to_dict(db, listing, detail=True),
            "record": record_to_dict(existing),
        }

    if listing.status == "unpublished":
        latest = (
            db.query(ListingPublishRecord)
            .filter(
                ListingPublishRecord.listing_id == listing.id,
                ListingPublishRecord.action == "unpublish",
            )
            .order_by(ListingPublishRecord.attempt_no.desc())
            .first()
        )
        return {
            "listing": listing_to_dict(db, listing, detail=True),
            "record": record_to_dict(latest) if latest else None,
        }

    old_status = listing.status
    listing.previous_status = old_status
    listing.status = "publishing"
    listing.version = (listing.version or 1) + 1
    listing.updated_at = utcnow()

    attempt_no = _next_attempt_no(db, listing.id)
    record = ListingPublishRecord(
        id=new_id(),
        listing_id=listing.id,
        action="unpublish",
        attempt_no=attempt_no,
        idempotency_key=key,
        status="queued",
        request_summary={
            "spu_id": listing.spu_id,
            "store_id": listing.store_id,
            "platform_product_id": listing.platform_product_id,
            "reason": payload.reason if payload else None,
        },
        response_summary={},
        approval_id=None,
        agent_run_id=run_id,
        operator_id=actor.user_id,
        created_at=utcnow(),
    )
    db.add(record)
    db.flush()
    add_timeline(
        db,
        "listing",
        listing.id,
        "listing.unpublishing",
        "下架请求已排队",
        actor,
        store_id=listing.store_id,
        payload={"record_id": record.id, "spu_id": listing.spu_id},
    )
    db.commit()
    db.refresh(listing)
    db.refresh(record)
    return {
        "listing": listing_to_dict(db, listing, detail=True),
        "record": record_to_dict(record),
    }


__all__ = [
    "record_to_dict",
    "listing_to_dict",
    "precheck_listing",
    "publish_listings",
    "process_record",
    "handle_approval_decision",
    "list_listings",
    "get_listing",
    "list_records",
    "retry_listing",
    "unpublish_listing",
    "DomainError",
]
