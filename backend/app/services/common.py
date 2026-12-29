from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import ActorContext, ensure_site_access
from app.errors import DomainError, not_found
from app.models import OutboxEvent, TimelineEvent


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


def store_code_for(db: Session | None, store_id: str | None) -> str:
    if not store_id:
        return ""
    if db is not None:
        try:
            from app.shared.models import Store

            store = db.get(Store, store_id)
            if store is not None and store.code:
                return store.code
        except Exception:
            pass
    from app.adapters.platform import platform_stub

    return platform_stub.get_store(store_id).get("store_code", "")


def next_code(db: Session, column, prefix: str, start: int = 1, pad: int = 4) -> str:
    rows = db.query(column).filter(column.like(f"{prefix}%")).all()
    max_n = start - 1
    for (code,) in rows:
        suffix = str(code)[len(prefix):]
        if suffix.isdigit():
            max_n = max(max_n, int(suffix))
    return f"{prefix}{max_n + 1:0{pad}d}"


def get_or_404(db: Session, model, object_id: str, code: str, label: str):
    obj = db.get(model, object_id)
    if obj is None and hasattr(model, "code"):
        obj = db.query(model).filter(model.code == object_id).first()
    if obj is None:
        raise not_found(code, f"{label}不存在")
    return obj


def add_timeline(
    db: Session,
    entity_type: str,
    entity_id: str,
    event_type: str,
    summary: str,
    actor: ActorContext | None = None,
    store_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> TimelineEvent:
    event = TimelineEvent(
        entity_type=entity_type,
        entity_id=entity_id,
        event_type=event_type,
        summary=(summary or "")[:512],
        payload=payload or {},
        actor_type=actor.source if actor else "system",
        actor_id=(actor.agent_run_id or actor.user_id) if actor else None,
        store_id=store_id,
    )
    db.add(event)
    return event


def emit_event(
    db: Session,
    event_type: str,
    aggregate_type: str,
    aggregate_id: str,
    payload: dict[str, Any] | None = None,
    *,
    actor: ActorContext | None = None,
    store_id: str | None = None,
    idempotency_key: str | None = None,
) -> OutboxEvent:
    event_id = "evt_" + uuid.uuid4().hex
    key = idempotency_key or f"{event_type}:{aggregate_id}:{uuid.uuid4().hex}"
    event = OutboxEvent(
        event_id=event_id,
        event_type=event_type,
        occurred_at=utcnow(),
        producer="product",
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        store_id=store_id,
        version=1,
        idempotency_key=key,
        trace_id=actor.trace_id if actor else None,
        payload=payload or {},
    )
    db.add(event)
    return event


_TRACKING_QUERY_KEYS = frozenset(
    {
        "spm",
        "xxc",
        "pricetid",
        "utparam",
        "loginbonus",
        "ali_refid",
        "ali_trackid",
        "mi_id",
        "mm_sceneid",
        "scm",
        "pvid",
        "refer",
        "ref",
        "from",
    }
)


def normalize_url(url: str) -> str:
    raw = (url or "").strip()
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    path = re.sub(r"/+$", "", parsed.path or "")
    kept: list[tuple[str, str]] = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=False):
        key_lower = key.lower()
        if key_lower in _TRACKING_QUERY_KEYS or key_lower.startswith(("utm_", "ali_", "mi_", "mm_")):
            continue
        kept.append((key, value))
    kept.sort()
    query = urlencode(kept)
    return urlunparse((scheme, netloc, path, "", query, ""))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_json(data: Any) -> str:
    return sha256_text(json.dumps(data, sort_keys=True, default=str, ensure_ascii=False))


def make_dedupe_key(
    source_type: str,
    source_item_id: str | None,
    source_url: str,
    title: str = "",
    brand: str | None = None,
    price: Any | None = None,
) -> str:
    if source_item_id:
        return f"{source_type}:{source_item_id}"[:128]
    if source_url:
        return f"{source_type}:url:{normalize_url(source_url)}"[:128]
    raw = f"{(title or '').strip().lower()}|{(brand or '').strip().lower()}|{price or ''}"
    return f"{source_type}:hash:{sha256_text(raw)}"[:128]


def ensure_store(actor: ActorContext, store_id: str | None) -> None:
    ensure_site_access(actor, store_id)


def require_fields(payload: dict[str, Any], fields: list[str], *, message: str = "请求参数校验失败") -> None:
    missing = [
        {"field": field, "reason": "required", "message": f"{field} 必填"}
        for field in fields
        if payload.get(field) in (None, "")
    ]
    if missing:
        raise DomainError("VALIDATION_ERROR", message, 400, missing)


def to_decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    return value if isinstance(value, Decimal) else Decimal(str(value))


def to_jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc).isoformat() if value.tzinfo is None else value.astimezone(timezone.utc).isoformat()
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(v) for v in value]
    if hasattr(value, "model_dump"):
        return to_jsonable(value.model_dump())
    return str(value)


def count_by_status(db: Session, column) -> dict[str, int]:
    rows = db.query(column, func.count()).group_by(column).all()
    return {str(k): int(v) for k, v in rows}
