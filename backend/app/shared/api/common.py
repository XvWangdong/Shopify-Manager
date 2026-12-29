from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.envelope import ok
from app.shared.context import actor_key as make_actor_key
from app.shared.models import IdempotencyRecord
from app.shared.services.idempotency import (
    idempotency_begin,
    idempotency_complete,
    request_fingerprint,
)


def start_idempotency(
    request: Request,
    db: Session,
    actor: ActorContext,
    body: dict,
    *,
    key: str,
    ttl_hours: int = 24,
) -> tuple[IdempotencyRecord, JSONResponse | None]:
    operation = f"shared:{request.method.upper()}:{request.url.path}"
    store_id = body.get("store_id") if isinstance(body, dict) else None
    fingerprint = request_fingerprint(request.method, request.url.path, body, store_id)
    record, cached = idempotency_begin(
        db,
        operation=operation,
        actor_key=make_actor_key(actor),
        key=key,
        request_hash=fingerprint,
        ttl_hours=ttl_hours,
    )
    if cached is not None:
        response = JSONResponse(
            status_code=cached["response_status"],
            content=ok(request, cached["data"]),
            headers={"Idempotent-Replayed": "true"},
        )
        return record, response
    return record, None


def complete_idempotency(
    db: Session,
    record: IdempotencyRecord,
    *,
    response_status: int,
    data: object,
    resource_type: str | None = None,
    resource_id: str | None = None,
) -> None:
    idempotency_complete(
        db,
        record,
        response_status=response_status,
        data=data,
        resource_type=resource_type,
        resource_id=resource_id,
    )
