from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import utcnow
from app.envelope import dt_str
from app.errors import DomainError, conflict, not_found
from app.shared.context import ensure_shared_site_access
from app.shared.models import Store
from app.shared.services.audit import write_audit
from app.shared.services.outbox import emit_event

_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,15}$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")

DEFAULT_BOOTSTRAP_DICTIONARY_TYPES = ("currency", "country", "timezone", "unit", "platform")

STATUS_TRANSITIONS = {
    "disable": ("active", "disabled"),
    "enable": ("disabled", "active"),
    "archive": ("disabled", "archived"),
}


def _validation(field: str, reason: str, message: str) -> DomainError:
    return DomainError(
        "VALIDATION_ERROR",
        message,
        400,
        [{"field": field, "reason": reason, "message": message}],
    )


def store_to_dict(store: Store) -> dict:
    return {
        "id": store.id,
        "code": store.code,
        "name": store.name,
        "platform": store.platform,
        "primary_domain": store.primary_domain,
        "timezone": store.timezone,
        "currency": store.currency,
        "locale": store.locale,
        "status": store.status,
        "settings": store.settings or {},
        "onboarded_at": dt_str(store.onboarded_at),
        "created_at": dt_str(store.created_at),
        "updated_at": dt_str(store.updated_at),
        "created_by": store.created_by,
        "updated_by": store.updated_by,
        "version": store.version,
    }


def _ensure_scope(actor: ActorContext, store_id: str, *, action: str = "shared.store.read") -> None:
    ensure_shared_site_access(actor, store_id, action=action, resource_type="store", resource_id=store_id)


def _get_store(db: Session, actor: ActorContext, store_id: str, *, action: str = "shared.store.read") -> Store:
    store = db.get(Store, store_id)
    if store is None:
        raise not_found("SHARED_STORE_NOT_FOUND", "站点不存在")
    _ensure_scope(actor, store.id, action=action)
    return store


def list_stores(
    db: Session,
    actor: ActorContext,
    *,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Store], int]:
    query = db.query(Store)
    if actor.site_ids is not None:
        if not actor.site_ids:
            return [], 0
        query = query.filter(Store.id.in_(sorted(actor.site_ids)))
    if status:
        query = query.filter(Store.status == status)
    total = query.count()
    page = max(1, int(page or 1))
    page_size = min(100, max(1, int(page_size or 20)))
    rows = (
        query.order_by(Store.code.asc(), Store.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return rows, total


def get_store(db: Session, actor: ActorContext, store_id: str) -> Store:
    return _get_store(db, actor, store_id)


def _validate_common(title: str, value: str | None, *, max_len: int, required: bool = False) -> str | None:
    if value is None:
        if required:
            raise _validation(title, "required", f"{title} 必填")
        return None
    text = str(value).strip()
    if required and not text:
        raise _validation(title, "required", f"{title} 必填")
    if len(text) > max_len:
        raise _validation(title, "too_long", f"{title} 超过 {max_len} 字符")
    return text


def _validate_store_payload(data: dict, *, creating: bool) -> dict:
    cleaned: dict = {}
    if creating or "code" in data:
        code = data.get("code") if "code" in data else None
        if creating and not code:
            raise _validation("code", "required", "站点短码必填")
        if code is not None:
            code = str(code).strip()
            if not _CODE_RE.match(code):
                raise _validation("code", "invalid", "站点短码格式非法")
            cleaned["code"] = code
    if creating or "name" in data:
        name = data.get("name") if "name" in data else None
        if creating and not name:
            raise _validation("name", "required", "站点名必填")
        if name is not None:
            cleaned["name"] = _validate_common("name", name, max_len=128, required=True)
    if creating or "platform" in data:
        platform = data.get("platform", "shopify") if creating else data.get("platform")
        if platform is not None:
            cleaned["platform"] = _validate_common("platform", platform, max_len=24, required=True) or "shopify"
    if "primary_domain" in data:
        domain = data.get("primary_domain")
        if domain is not None:
            domain = _validate_common("primary_domain", domain, max_len=256)
        cleaned["primary_domain"] = domain
    if creating or "timezone" in data:
        timezone_value = data.get("timezone", "UTC") if creating else data.get("timezone")
        if timezone_value is not None:
            cleaned["timezone"] = _validate_common("timezone", timezone_value, max_len=64, required=True) or "UTC"
    if creating or "currency" in data:
        currency = data.get("currency", "USD") if creating else data.get("currency")
        if currency is not None:
            currency = str(currency).strip().upper()
            if not _CURRENCY_RE.match(currency):
                raise _validation("currency", "invalid", "币种必须为 3 位大写字母")
            cleaned["currency"] = currency
    if "locale" in data:
        locale = data.get("locale")
        if locale is not None:
            locale = _validate_common("locale", locale, max_len=16)
        cleaned["locale"] = locale
    if creating or "settings" in data:
        settings_value = data.get("settings", {}) if creating else data.get("settings")
        if settings_value is None:
            settings_value = {}
        if not isinstance(settings_value, dict):
            raise _validation("settings", "invalid", "settings 必须为对象")
        cleaned["settings"] = settings_value
    if "onboarded_at" in data and data.get("onboarded_at") is not None:
        onboarded = data["onboarded_at"]
        if isinstance(onboarded, datetime):
            parsed = onboarded
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
        else:
            try:
                raw = str(onboarded).strip()
                parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise _validation("onboarded_at", "invalid", "onboarded_at 时间格式非法") from exc
        cleaned["onboarded_at"] = parsed.astimezone(timezone.utc)
    return cleaned


def _check_unique(db: Session, *, code: str | None = None, primary_domain: str | None = None, exclude_id: str | None = None) -> None:
    if code is not None:
        query = db.query(Store).filter(Store.code == code)
        if exclude_id:
            query = query.filter(Store.id != exclude_id)
        if query.first() is not None:
            raise conflict("SHARED_STORE_CODE_DUPLICATE", f"站点短码已存在: {code}")
    if primary_domain:
        query = db.query(Store).filter(Store.primary_domain == primary_domain)
        if exclude_id:
            query = query.filter(Store.id != exclude_id)
        if query.first() is not None:
            raise conflict("SHARED_STORE_DOMAIN_DUPLICATE", f"站点主域名已存在: {primary_domain}")


def create_store(db: Session, actor: ActorContext, data: dict) -> Store:
    cleaned = _validate_store_payload(data, creating=True)
    _check_unique(db, code=cleaned.get("code"), primary_domain=cleaned.get("primary_domain"))
    now = utcnow()
    store = Store(
        code=cleaned["code"],
        name=cleaned["name"],
        platform=cleaned.get("platform", "shopify"),
        primary_domain=cleaned.get("primary_domain"),
        timezone=cleaned.get("timezone", "UTC"),
        currency=cleaned.get("currency", "USD"),
        locale=cleaned.get("locale"),
        status="active",
        settings=cleaned.get("settings") or {},
        onboarded_at=cleaned.get("onboarded_at"),
        created_by=actor.user_id,
        created_at=now,
        updated_by=actor.user_id,
        updated_at=now,
        version=1,
    )
    db.add(store)
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.store.create",
        resource_type="store",
        resource_id=store.id,
        store_id=store.id,
        diff={"code": store.code, "name": store.name, "status": store.status, "primary_domain": store.primary_domain},
    )
    return store


def update_store(db: Session, actor: ActorContext, store_id: str, data: dict) -> Store:
    store = _get_store(db, actor, store_id, action="shared.store.update")
    version = data.get("version")
    if version is None or int(version) != store.version:
        raise conflict("VERSION_CONFLICT", "站点版本不一致，请刷新后重试")
    if "code" in data and data["code"] is not None:
        new_code = str(data["code"]).strip()
        if new_code != store.code:
            raise DomainError("SHARED_STORE_CODE_IMMUTABLE", "站点短码不可修改", 422)
    cleaned = _validate_store_payload(data, creating=False)
    _check_unique(
        db,
        code=None,
        primary_domain=cleaned.get("primary_domain") if "primary_domain" in cleaned else None,
        exclude_id=store.id,
    )
    mutable = ("name", "platform", "primary_domain", "timezone", "currency", "locale", "settings")
    before: dict = {}
    after: dict = {}
    for field in mutable:
        if field not in cleaned:
            continue
        old = getattr(store, field)
        new = cleaned[field]
        if field == "settings" and new is None:
            new = {}
        if old != new:
            before[field] = old
            after[field] = new
            setattr(store, field, new)
    store.updated_by = actor.user_id
    store.updated_at = utcnow()
    store.version = (store.version or 1) + 1
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.store.update",
        resource_type="store",
        resource_id=store.id,
        store_id=store.id,
        diff={"before": before, "after": after},
    )
    return store


def change_store_status(db: Session, actor: ActorContext, store_id: str, action: str, data: dict) -> Store:
    if action not in STATUS_TRANSITIONS:
        raise _validation("action", "invalid", f"未知状态动作: {action}")
    store = _get_store(db, actor, store_id, action="shared.store.status_changed")
    version = data.get("version")
    if version is None or int(version) != store.version:
        raise conflict("VERSION_CONFLICT", "站点版本不一致，请刷新后重试")
    from_status, to_status = STATUS_TRANSITIONS[action]
    if store.status != from_status:
        raise DomainError(
            "SHARED_STORE_INVALID_STATE",
            f"站点当前状态 {store.status} 不允许执行 {action}",
            422,
            {"current_status": store.status, "allowed_statuses": [from_status]},
        )
    reason = data.get("reason")
    if reason is not None and len(str(reason)) > 512:
        raise _validation("reason", "too_long", "reason 超过 512 字符")
    old_status = store.status
    now = utcnow()
    store.status = to_status
    store.updated_by = actor.user_id
    store.updated_at = now
    store.version = (store.version or 1) + 1
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.store.status_changed",
        resource_type="store",
        resource_id=store.id,
        store_id=store.id,
        diff={"from": old_status, "to": to_status, "reason": reason},
    )
    emit_event(
        db,
        event_type="shared.store.status_changed",
        producer="shared",
        aggregate_type="store",
        aggregate_id=store.id,
        store_id=store.id,
        version=store.version,
        payload={
            "store_id": store.id,
            "code": store.code,
            "from": old_status,
            "to": to_status,
            "changed_by": actor.user_id,
            "changed_at": dt_str(now),
        },
        idempotency_key=f"shared.store.status_changed:{store.id}:v{store.version}",
        trace_id=actor.trace_id or None,
    )
    return store


def bootstrap_data(
    db: Session,
    actor: ActorContext,
    *,
    store_id: str | None = None,
    dictionary_types: list[str] | None = None,
) -> dict:
    from app.shared.models import DictionaryItem, DictionaryType

    query = db.query(Store).filter(Store.status == "active")
    if actor.site_ids is not None:
        if not actor.site_ids:
            query = query.filter(Store.id == "__none__")
        else:
            query = query.filter(Store.id.in_(sorted(actor.site_ids)))
    active_stores = query.order_by(Store.code.asc(), Store.id.asc()).all()

    selected_store_id = active_stores[0].id if active_stores else None
    if store_id is not None:
        requested = db.get(Store, store_id)
        if requested is None:
            raise not_found("SHARED_STORE_NOT_FOUND", "站点不存在")
        _ensure_scope(actor, requested.id, action="shared.bootstrap")
        selected_store_id = requested.id if requested.status == "active" else selected_store_id

    types = list(dictionary_types) if dictionary_types is not None else list(DEFAULT_BOOTSTRAP_DICTIONARY_TYPES)
    seen: set[str] = set()
    dictionaries: dict[str, list[dict]] = {}
    for type_code in types:
        if not type_code or type_code in seen:
            continue
        seen.add(type_code)
        type_row = db.query(DictionaryType).filter(DictionaryType.code == type_code).first()
        if type_row is None:
            continue
        items = (
            db.query(DictionaryItem)
            .filter(DictionaryItem.type_id == type_row.id, DictionaryItem.status == "active")
            .order_by(DictionaryItem.sort.asc(), DictionaryItem.code.asc())
            .all()
        )
        dictionaries[type_code] = [
            {
                "code": item.code,
                "label": item.label,
                "label_en": item.label_en,
                "sort": item.sort,
                "ext": item.ext or {},
            }
            for item in items
        ]

    return {
        "server_time": dt_str(utcnow()),
        "selected_store_id": selected_store_id,
        "stores": [
            {
                "id": store.id,
                "code": store.code,
                "name": store.name,
                "timezone": store.timezone,
                "currency": store.currency,
                "status": store.status,
            }
            for store in active_stores
        ],
        "dictionaries": dictionaries,
    }
