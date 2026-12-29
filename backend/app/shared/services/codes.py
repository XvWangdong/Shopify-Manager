from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import utcnow
from app.errors import DomainError
from app.shared.models import CodeSequence, CodeSequenceCounter, Store

_TEMPLATE_VALUE_RE = re.compile(r"\{value(?::0?(\d+)d)?\}")


@dataclass(frozen=True)
class CodeResult:
    domain: str
    code_type: str
    scope_key: str
    value: int
    formatted: str


def _scope_error(message: str) -> DomainError:
    return DomainError(
        "SHARED_CODE_SCOPE_INVALID",
        message,
        400,
        [{"field": "scope_key", "reason": "invalid", "message": message}],
    )


def _resolve_tz(timezone_name: str | None):
    try:
        return ZoneInfo(timezone_name or "UTC")
    except Exception:  # noqa: BLE001
        return timezone.utc


def resolve_scope_key(
    definition: CodeSequence,
    *,
    store_id: str | None = None,
    scope_key: str | None = None,
    now: datetime | None = None,
    timezone: str = "UTC",
) -> str:
    current = now or utcnow()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    policy = definition.scope_policy
    if policy == "none":
        if (scope_key or "").strip():
            raise _scope_error("scope_policy=none 不接受 scope_key")
        return ""
    if policy == "store":
        if not store_id:
            raise _scope_error("scope_policy=store 需要 store_id")
        return store_id
    if policy in {"daily", "monthly", "yearly"}:
        local = current.astimezone(_resolve_tz(timezone))
        if policy == "daily":
            return local.strftime("%Y%m%d")
        if policy == "monthly":
            return local.strftime("%Y%m")
        return local.strftime("%Y")
    if policy == "custom":
        value = (scope_key or "").strip()
        if not value or len(value) > 64:
            raise _scope_error("scope_policy=custom 需要非空 scope_key（≤64）")
        return value
    raise _scope_error(f"未知 scope_policy: {policy}")


def _render(definition: CodeSequence, scope_key: str, value: int) -> str:
    width = definition.width if definition.width and definition.width > 0 else 4

    def replace_value(match: re.Match[str]) -> str:
        pad = int(match.group(1)) if match.group(1) else width
        return str(value).zfill(pad)

    template = definition.code_template or "{prefix}{value}"
    rendered = _TEMPLATE_VALUE_RE.sub(replace_value, template)
    rendered = rendered.replace("{prefix}", definition.prefix or "")
    rendered = rendered.replace("{scope_key}", scope_key)
    return rendered


def reserve_code(
    db: Session,
    domain: str,
    code_type: str,
    *,
    store_id: str | None = None,
    scope_key: str | None = None,
    count: int = 1,
    now: datetime | None = None,
) -> list[CodeResult]:
    if isinstance(count, bool) or not isinstance(count, int) or count < 1 or count > 100:
        raise DomainError(
            "VALIDATION_ERROR",
            "count 必须为 1–100 的整数",
            400,
            [{"field": "count", "reason": "invalid", "message": "count 必须为 1–100 的整数"}],
        )
    definition = (
        db.query(CodeSequence)
        .filter(CodeSequence.domain == domain, CodeSequence.code_type == code_type)
        .first()
    )
    if definition is None:
        raise DomainError("SHARED_CODE_TYPE_UNKNOWN", f"未定义的编号类型: {domain}/{code_type}", 422)
    if definition.status != "active":
        raise DomainError("SHARED_CODE_SEQUENCE_DISABLED", f"编号序列已停用: {domain}/{code_type}", 422)

    tz_name = "UTC"
    if store_id:
        store = db.get(Store, store_id)
        if store is not None and store.timezone:
            tz_name = store.timezone
    scope = resolve_scope_key(
        definition, store_id=store_id, scope_key=scope_key, now=now, timezone=tz_name
    )
    step = definition.step or 1
    current = now or utcnow()
    is_pg = db.get_bind().dialect.name == "postgresql"

    def _locked_counter() -> CodeSequenceCounter | None:
        query = db.query(CodeSequenceCounter).filter(
            CodeSequenceCounter.sequence_id == definition.id,
            CodeSequenceCounter.scope_key == scope,
        )
        if is_pg:
            query = query.with_for_update()
        return query.first()

    counter = _locked_counter()
    if counter is None:
        try:
            with db.begin_nested():
                counter = CodeSequenceCounter(
                    sequence_id=definition.id,
                    scope_key=scope,
                    next_value=1 + count * step,
                    created_at=current,
                    updated_at=current,
                    version=1,
                )
                db.add(counter)
                db.flush()
            start = 1
        except IntegrityError:
            counter = _locked_counter()
            if counter is None:
                raise
            start = counter.next_value
            counter.next_value = start + count * step
            counter.updated_at = current
            counter.version = (counter.version or 1) + 1
            db.flush()
    else:
        start = counter.next_value
        counter.next_value = start + count * step
        counter.updated_at = current
        counter.version = (counter.version or 1) + 1
        db.flush()

    values = [start + i * step for i in range(count)]
    return [
        CodeResult(
            domain=definition.domain,
            code_type=definition.code_type,
            scope_key=scope,
            value=value,
            formatted=_render(definition, scope, value),
        )
        for value in values
    ]
