from __future__ import annotations

import hashlib
import re

from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import utcnow
from app.envelope import dt_str
from app.errors import DomainError, conflict, not_found
from app.shared.models import DictionaryItem, DictionaryType
from app.shared.services.audit import write_audit
from app.shared.services.outbox import emit_event

_TYPE_CODE_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_ITEM_CODE_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$")


def _validation(field: str, reason: str, message: str) -> DomainError:
    return DomainError(
        "VALIDATION_ERROR",
        message,
        400,
        [{"field": field, "reason": reason, "message": message}],
    )


def _iso(value) -> str:
    if value is None:
        return ""
    return value.isoformat()


def item_to_dict(item: DictionaryItem) -> dict:
    return {
        "id": item.id,
        "code": item.code,
        "label": item.label,
        "label_en": item.label_en,
        "sort": item.sort,
        "ext": item.ext or {},
        "status": item.status,
        "version": item.version,
        "created_at": dt_str(item.created_at),
        "updated_at": dt_str(item.updated_at),
    }


def type_to_dict(type_row: DictionaryType, *, item_count: int | None = None) -> dict:
    data = {
        "code": type_row.code,
        "name": type_row.name,
        "description": type_row.description,
        "is_system": type_row.is_system,
        "status": type_row.status,
        "updated_at": dt_str(type_row.updated_at),
    }
    if item_count is not None:
        data["item_count"] = item_count
    return data


def dictionary_revision(type_row: DictionaryType, items: list[DictionaryItem]) -> int:
    parts = [
        f"{_iso(type_row.updated_at)}:{type_row.version}:{len(items)}:"
        + ",".join(
            f"{item.id}:{item.version}:{_iso(item.updated_at)}:{item.status}"
            for item in sorted(items, key=lambda x: x.code)
        )
    ]
    digest = hashlib.sha256(parts[0].encode("utf-8")).hexdigest()[:8]
    return int(digest, 16)


def dictionary_etag(type_code: str, revision: int) -> str:
    return f'"shared:dict:{type_code}:{revision}"'


def _get_type(db: Session, type_code: str) -> DictionaryType:
    row = db.query(DictionaryType).filter(DictionaryType.code == type_code).first()
    if row is None:
        raise not_found("SHARED_DICTIONARY_NOT_FOUND", f"字典类型不存在: {type_code}")
    return row


def _items_for_type(db: Session, type_id: str) -> list[DictionaryItem]:
    return (
        db.query(DictionaryItem)
        .filter(DictionaryItem.type_id == type_id)
        .order_by(DictionaryItem.sort.asc(), DictionaryItem.code.asc())
        .all()
    )


def list_types(db: Session, *, status: str | None = None) -> list[dict]:
    query = db.query(DictionaryType)
    if status:
        query = query.filter(DictionaryType.status == status)
    rows = query.order_by(DictionaryType.name.asc(), DictionaryType.code.asc()).all()
    result = []
    for row in rows:
        count = db.query(DictionaryItem).filter(DictionaryItem.type_id == row.id).count()
        result.append(type_to_dict(row, item_count=count))
    return result


def list_items(db: Session, type_code: str, *, status: str = "active", q: str | None = None) -> dict:
    if status not in {"active", "disabled", "all"}:
        raise _validation("status", "invalid", "status 仅支持 active/disabled/all")
    type_row = _get_type(db, type_code)
    all_items = _items_for_type(db, type_row.id)
    revision = dictionary_revision(type_row, all_items)
    items = all_items
    if status != "all":
        items = [item for item in items if item.status == status]
    if q:
        needle = q.strip().lower()
        if needle:
            items = [
                item
                for item in items
                if needle in (item.code or "").lower()
                or needle in (item.label or "").lower()
                or needle in (item.label_en or "").lower()
            ]
    return {
        "type": {"code": type_row.code, "name": type_row.name, "revision": revision},
        "items": [item_to_dict(item) for item in items],
    }


def _emit_dictionary_updated(
    db: Session,
    *,
    actor: ActorContext,
    type_row: DictionaryType,
    items: list[DictionaryItem],
    action: str,
    item_id: str | None,
) -> None:
    revision = dictionary_revision(type_row, items)
    emit_event(
        db,
        event_type="shared.dictionary.updated",
        producer="shared",
        aggregate_type="dictionary_type",
        aggregate_id=type_row.id,
        version=revision,
        payload={
            "type_code": type_row.code,
            "revision": revision,
            "action": action,
            "item_id": item_id,
            "updated_at": dt_str(utcnow()),
        },
        idempotency_key=f"shared.dictionary.updated:{type_row.code}:{revision}:{action}:{item_id or 'type'}",
        trace_id=actor.trace_id or None,
    )


def create_type(db: Session, actor: ActorContext, data: dict) -> DictionaryType:
    code = str(data.get("code") or "").strip()
    if not code or not _TYPE_CODE_RE.match(code):
        raise _validation("code", "invalid", "字典类型 code 格式非法")
    name = str(data.get("name") or "").strip()
    if not name or len(name) > 128:
        raise _validation("name", "invalid", "name 必填且 ≤128")
    description = data.get("description")
    if description is not None and len(str(description)) > 256:
        raise _validation("description", "too_long", "description 超过 256 字符")
    if db.query(DictionaryType).filter(DictionaryType.code == code).first() is not None:
        raise conflict("SHARED_DICTIONARY_DUPLICATE", f"字典类型已存在: {code}")
    now = utcnow()
    row = DictionaryType(
        code=code,
        name=name,
        description=description,
        is_system=False,
        status="active",
        created_by=actor.user_id,
        created_at=now,
        updated_by=actor.user_id,
        updated_at=now,
        version=1,
    )
    db.add(row)
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.dictionary.type.create",
        resource_type="dictionary_type",
        resource_id=row.id,
        diff={"code": row.code, "name": row.name},
    )
    _emit_dictionary_updated(db, actor=actor, type_row=row, items=[], action="type_created", item_id=None)
    return row


def _validate_item_fields(data: dict, *, creating: bool) -> dict:
    cleaned: dict = {}
    if creating or "code" in data:
        code = str(data.get("code") or "").strip()
        if not code or not _ITEM_CODE_RE.match(code):
            raise _validation("code", "invalid", "字典项 code 格式非法")
        cleaned["code"] = code
    if creating or "label" in data:
        label = str(data.get("label") or "").strip()
        if not label or len(label) > 128:
            raise _validation("label", "invalid", "label 必填且 ≤128")
        cleaned["label"] = label
    if "label_en" in data:
        label_en = data.get("label_en")
        if label_en is not None:
            label_en = str(label_en).strip()
            if len(label_en) > 128:
                raise _validation("label_en", "too_long", "label_en 超过 128 字符")
        cleaned["label_en"] = label_en
    if "sort" in data or creating:
        sort = data.get("sort", 0)
        if sort is None:
            sort = 0
        if isinstance(sort, bool) or not isinstance(sort, int):
            raise _validation("sort", "invalid", "sort 必须为整数")
        cleaned["sort"] = sort
    if "ext" in data or creating:
        ext = data.get("ext", {})
        if ext is None:
            ext = {}
        if not isinstance(ext, dict):
            raise _validation("ext", "invalid", "ext 必须为对象")
        cleaned["ext"] = ext
    if "status" in data or creating:
        status = data.get("status", "active")
        if status not in {"active", "disabled"}:
            raise _validation("status", "invalid", "status 仅支持 active/disabled")
        cleaned["status"] = status
    return cleaned


def create_item(db: Session, actor: ActorContext, type_code: str, data: dict) -> DictionaryItem:
    type_row = _get_type(db, type_code)
    cleaned = _validate_item_fields(data, creating=True)
    if (
        db.query(DictionaryItem)
        .filter(DictionaryItem.type_id == type_row.id, DictionaryItem.code == cleaned["code"])
        .first()
        is not None
    ):
        raise conflict("SHARED_DICTIONARY_ITEM_DUPLICATE", f"字典项已存在: {cleaned['code']}")
    now = utcnow()
    item = DictionaryItem(
        type_id=type_row.id,
        code=cleaned["code"],
        label=cleaned["label"],
        label_en=cleaned.get("label_en"),
        sort=cleaned["sort"],
        ext=cleaned.get("ext") or {},
        status=cleaned["status"],
        created_by=actor.user_id,
        created_at=now,
        updated_by=actor.user_id,
        updated_at=now,
        version=1,
    )
    db.add(item)
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.dictionary.item.create",
        resource_type="dictionary_item",
        resource_id=item.id,
        diff={"type_code": type_row.code, "code": item.code, "label": item.label},
    )
    items = _items_for_type(db, type_row.id)
    _emit_dictionary_updated(db, actor=actor, type_row=type_row, items=items, action="item_created", item_id=item.id)
    return item


def update_item(db: Session, actor: ActorContext, type_code: str, item_id: str, data: dict) -> DictionaryItem:
    type_row = _get_type(db, type_code)
    item = (
        db.query(DictionaryItem)
        .filter(DictionaryItem.id == item_id, DictionaryItem.type_id == type_row.id)
        .first()
    )
    if item is None:
        raise not_found("SHARED_DICTIONARY_ITEM_NOT_FOUND", "字典项不存在")
    version = data.get("version")
    if version is None or int(version) != item.version:
        raise conflict("VERSION_CONFLICT", "字典项版本不一致，请刷新后重试")
    if "code" in data and data["code"] is not None:
        new_code = str(data["code"]).strip()
        if new_code != item.code:
            raise DomainError("SHARED_DICTIONARY_ITEM_IMMUTABLE", "字典项 code 不可修改", 422)
    cleaned = _validate_item_fields(data, creating=False)
    mutable = ("label", "label_en", "sort", "ext", "status")
    before: dict = {}
    after: dict = {}
    for field in mutable:
        if field not in cleaned:
            continue
        old = getattr(item, field)
        new = cleaned[field]
        if field == "ext" and new is None:
            new = {}
        if old != new:
            before[field] = old
            after[field] = new
            setattr(item, field, new)
    item.updated_by = actor.user_id
    item.updated_at = utcnow()
    item.version = (item.version or 1) + 1
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.dictionary.item.update",
        resource_type="dictionary_item",
        resource_id=item.id,
        diff={"before": before, "after": after},
    )
    items = _items_for_type(db, type_row.id)
    _emit_dictionary_updated(db, actor=actor, type_row=type_row, items=items, action="item_updated", item_id=item.id)
    return item
