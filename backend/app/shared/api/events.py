from __future__ import annotations

from datetime import datetime, time, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import get_db, utcnow
from app.envelope import ok, page_result
from app.errors import DomainError, not_found
from app.shared.api.common import complete_idempotency, start_idempotency
from app.shared.context import (
    apply_rls_context,
    require_idempotency_key,
    require_shared_permission,
)
from app.shared.models import InboxEvent, OutboxEvent
from app.shared.schemas import EventContractAction, EventContractCreate, OutboxRetryRequest
from app.shared.services.audit import write_audit
from app.shared.services.contracts import (
    contract_to_dict,
    create_contract,
    list_contracts,
    transition_contract,
)
from app.shared.services.inbox import inbox_to_dict
from app.shared.services.outbox import outbox_to_dict

router = APIRouter(tags=["shared"])


def _parse_filter_dt(value: str, field: str, *, end: bool) -> datetime:
    raw = (value or "").strip()
    try:
        if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
            day = datetime.strptime(raw, "%Y-%m-%d").date()
            if end:
                return datetime.combine(day, time(23, 59, 59, 999999), tzinfo=timezone.utc)
            return datetime.combine(day, time.min, tzinfo=timezone.utc)
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError as exc:
        raise DomainError(
            "VALIDATION_ERROR",
            f"{field} 时间格式非法",
            400,
            [{"field": field, "reason": "invalid_datetime", "message": "应为 YYYY-MM-DD 或 ISO 8601 时间"}],
        ) from exc


@router.get("/events/contracts")
def get_event_contracts(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    producer: str | None = None,
    status: str | None = None,
    event_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    rows, total = list_contracts(
        db, producer=producer, status=status, event_type=event_type, page=page, page_size=page_size
    )
    return ok(request, page_result([contract_to_dict(row) for row in rows], page, page_size, total))


@router.post("/events/contracts", status_code=201)
def post_event_contract(
    request: Request,
    payload: EventContractCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, body, key=key)
    if replayed is not None:
        return replayed
    try:
        row = create_contract(db, actor, body)
        data = contract_to_dict(row)
        complete_idempotency(
            db, record, response_status=201, data=data, resource_type="event_contract", resource_id=row.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


def _contract_action(
    contract_id: str,
    action: str,
    payload: EventContractAction,
    request: Request,
    db: Session,
    actor: ActorContext,
    key: str,
):
    apply_rls_context(db, actor)
    body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, body, key=key)
    if replayed is not None:
        return replayed
    try:
        row = transition_contract(db, actor, contract_id, action, body)
        data = contract_to_dict(row)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="event_contract", resource_id=row.id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.post("/events/contracts/{contract_id}/actions/activate")
def post_contract_activate(
    contract_id: str,
    request: Request,
    payload: EventContractAction,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    return _contract_action(contract_id, "activate", payload, request, db, actor, key)


@router.post("/events/contracts/{contract_id}/actions/deprecate")
def post_contract_deprecate(
    contract_id: str,
    request: Request,
    payload: EventContractAction,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    return _contract_action(contract_id, "deprecate", payload, request, db, actor, key)


@router.post("/events/contracts/{contract_id}/actions/retire")
def post_contract_retire(
    contract_id: str,
    request: Request,
    payload: EventContractAction,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    return _contract_action(contract_id, "retire", payload, request, db, actor, key)


@router.get("/events/outbox")
def get_outbox_events(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    producer: str | None = None,
    event_type: str | None = None,
    status: str | None = None,
    store_id: str | None = None,
    aggregate_type: str | None = None,
    aggregate_id: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    include_payload: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    query = db.query(OutboxEvent)
    if producer:
        query = query.filter(OutboxEvent.producer == producer)
    if event_type:
        query = query.filter(OutboxEvent.event_type == event_type)
    if status:
        query = query.filter(OutboxEvent.status == status)
    if store_id:
        query = query.filter(OutboxEvent.store_id == store_id)
    if aggregate_type:
        query = query.filter(OutboxEvent.aggregate_type == aggregate_type)
    if aggregate_id:
        query = query.filter(OutboxEvent.aggregate_id == aggregate_id)
    if date_from:
        query = query.filter(OutboxEvent.created_at >= _parse_filter_dt(date_from, "date_from", end=False))
    if date_to:
        query = query.filter(OutboxEvent.created_at <= _parse_filter_dt(date_to, "date_to", end=True))
    total = query.count()
    rows = (
        query.order_by(OutboxEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [outbox_to_dict(row, include_payload=include_payload) for row in rows]
    return ok(request, page_result(items, page, page_size, total))


@router.get("/events/outbox/{event_id}")
def get_outbox_event_detail(
    event_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
):
    apply_rls_context(db, actor)
    event = db.query(OutboxEvent).filter(OutboxEvent.event_id == event_id).first()
    if event is None:
        raise not_found("SHARED_OUTBOX_EVENT_NOT_FOUND", "Outbox 事件不存在")
    write_audit(
        db,
        actor=actor,
        action="shared.event.outbox.view",
        resource_type="outbox_event",
        resource_id=event.event_id,
        store_id=event.store_id,
        diff={"event_type": event.event_type, "producer": event.producer},
    )
    db.commit()
    return ok(request, outbox_to_dict(event, include_payload=True))


@router.post("/events/outbox/{event_id}/actions/retry")
def post_outbox_retry(
    event_id: str,
    request: Request,
    payload: OutboxRetryRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    key: str = Depends(require_idempotency_key),
):
    apply_rls_context(db, actor)
    body = payload.model_dump(mode="json")
    record, replayed = start_idempotency(request, db, actor, body, key=key)
    if replayed is not None:
        return replayed
    try:
        event = db.query(OutboxEvent).filter(OutboxEvent.event_id == event_id).first()
        if event is None:
            raise not_found("SHARED_OUTBOX_EVENT_NOT_FOUND", "Outbox 事件不存在")
        if event.status not in {"failed", "dead"}:
            raise DomainError(
                "SHARED_OUTBOX_INVALID_STATE",
                f"Outbox 事件状态 {event.status} 不允许重试",
                422,
                {"current_status": event.status, "allowed_statuses": ["failed", "dead"]},
            )
        now = utcnow()
        event.status = "pending"
        event.attempts = 0
        event.next_attempt_at = now
        event.last_error = None
        event.locked_until = None
        event.locked_by = None
        event.published_at = None
        db.flush()
        write_audit(
            db,
            actor=actor,
            action="shared.outbox.retry",
            resource_type="outbox_event",
            resource_id=event.event_id,
            store_id=event.store_id,
            diff={"note": payload.note, "event_type": event.event_type},
        )
        db.flush()
        data = outbox_to_dict(event, include_payload=True)
        complete_idempotency(
            db, record, response_status=200, data=data, resource_type="outbox_event", resource_id=event.event_id
        )
        db.commit()
        return ok(request, data)
    except Exception:
        db.rollback()
        raise


@router.get("/events/inbox")
def get_inbox_events(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
    consumer_domain: str | None = None,
    consumer: str | None = None,
    event_type: str | None = None,
    status: str | None = None,
    store_id: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    query = db.query(InboxEvent)
    if consumer_domain:
        query = query.filter(InboxEvent.consumer_domain == consumer_domain)
    if consumer:
        query = query.filter(InboxEvent.consumer == consumer)
    if event_type:
        query = query.filter(InboxEvent.event_type == event_type)
    if status:
        query = query.filter(InboxEvent.status == status)
    if store_id:
        query = query.filter(InboxEvent.store_id == store_id)
    if date_from:
        query = query.filter(InboxEvent.received_at >= _parse_filter_dt(date_from, "date_from", end=False))
    if date_to:
        query = query.filter(InboxEvent.received_at <= _parse_filter_dt(date_to, "date_to", end=True))
    total = query.count()
    rows = (
        query.order_by(InboxEvent.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    )
    return ok(request, page_result([inbox_to_dict(row) for row in rows], page, page_size, total))


@router.get("/events/inbox/{inbox_id}")
def get_inbox_event_detail(
    inbox_id: int,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_shared_permission("platform:admin")),
):
    apply_rls_context(db, actor)
    row = db.get(InboxEvent, inbox_id)
    if row is None:
        raise not_found("SHARED_INBOX_ENTRY_NOT_FOUND", "Inbox 记录不存在")
    return ok(request, inbox_to_dict(row))
