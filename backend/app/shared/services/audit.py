from __future__ import annotations

import logging
from datetime import datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import SessionLocal, utcnow
from app.envelope import dt_str
from app.errors import DomainError
from app.shared.models import AuditLog

logger = logging.getLogger(__name__)

SENSITIVE_KEY_PARTS = (
    "password",
    "token",
    "secret",
    "authorization",
    "api_key",
    "access_key",
    "private_key",
)


def _sanitize(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            key_lower = str(key).lower()
            if any(part in key_lower for part in SENSITIVE_KEY_PARTS):
                result[key] = "[REDACTED]"
            else:
                result[key] = _sanitize(item)
        return result
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    return value


def sanitize_diff(diff: dict | None) -> dict | None:
    if diff is None:
        return None
    return _sanitize(diff)


def write_audit(
    db: Session,
    *,
    actor: ActorContext,
    action: str,
    resource_type: str,
    resource_id: str,
    store_id: str | None = None,
    result: str = "success",
    reason_code: str | None = None,
    diff: dict | None = None,
    actor_name: str | None = None,
    request_id: str | None = None,
    trace_id: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    agent_run_id: str | None = None,
) -> AuditLog:
    actor_type = actor.source if actor.source in {"user", "agent", "system"} else "user"
    resolved_actor_id = None if actor_type == "system" else (actor.user_id or None)
    resolved_actor_name = actor_name or (actor.user_id if actor_type == "system" else None)
    row = AuditLog(
        actor_type=actor_type,
        actor_id=resolved_actor_id,
        actor_name=resolved_actor_name,
        agent_run_id=agent_run_id or actor.agent_run_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        store_id=store_id,
        result=result,
        reason_code=reason_code,
        diff=sanitize_diff(diff),
        ip=ip,
        user_agent=user_agent,
        request_id=request_id or actor.request_id or None,
        trace_id=trace_id or actor.trace_id or None,
        created_at=utcnow(),
    )
    db.add(row)
    db.flush()
    return row


def write_denied_audit(
    *,
    actor: ActorContext,
    action: str,
    resource_type: str,
    resource_id: str,
    store_id: str | None = None,
    reason_code: str | None = None,
    diff: dict | None = None,
    request_id: str | None = None,
    trace_id: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
) -> AuditLog | None:
    db = SessionLocal()
    try:
        row = write_audit(
            db,
            actor=actor,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            store_id=store_id,
            result="denied",
            reason_code=reason_code,
            diff=diff,
            request_id=request_id,
            trace_id=trace_id,
            ip=ip,
            user_agent=user_agent,
        )
        db.commit()
        return row
    except Exception:  # noqa: BLE001
        logger.exception("failed to write denied audit")
        db.rollback()
        return None
    finally:
        db.close()


def audit_to_dict(row: AuditLog) -> dict:
    return {
        "id": row.id,
        "actor_type": row.actor_type,
        "actor_id": row.actor_id,
        "actor_name": row.actor_name,
        "agent_run_id": row.agent_run_id,
        "action": row.action,
        "resource_type": row.resource_type,
        "resource_id": row.resource_id,
        "store_id": row.store_id,
        "result": row.result,
        "reason_code": row.reason_code,
        "diff": row.diff,
        "ip": row.ip,
        "user_agent": row.user_agent,
        "request_id": row.request_id,
        "trace_id": row.trace_id,
        "created_at": dt_str(row.created_at),
    }


def _parse_datetime(value: str, *, end: bool, field: str) -> datetime:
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


def list_audit_logs(
    db: Session,
    actor: ActorContext,
    *,
    actor_id: str | None = None,
    actor_type: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    store_id: str | None = None,
    result: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[AuditLog], int]:
    query = db.query(AuditLog)
    if actor.site_ids is not None:
        scope = set(actor.site_ids)
        if store_id is not None and store_id not in scope:
            raise DomainError("SITE_SCOPE_DENIED", "无权访问目标站点", 403)
        if not scope:
            return [], 0
        query = query.filter(AuditLog.store_id.in_(sorted(scope)))
    if store_id is not None:
        query = query.filter(AuditLog.store_id == store_id)
    if actor_id:
        query = query.filter(AuditLog.actor_id == actor_id)
    if actor_type:
        query = query.filter(AuditLog.actor_type == actor_type)
    if action:
        query = query.filter(AuditLog.action == action)
    if resource_type:
        query = query.filter(AuditLog.resource_type == resource_type)
    if resource_id:
        query = query.filter(AuditLog.resource_id == resource_id)
    if result:
        query = query.filter(AuditLog.result == result)

    if date_from is None and date_to is None:
        end = utcnow()
        start = end - timedelta(days=7)
    else:
        start = _parse_datetime(date_from, end=False, field="date_from") if date_from else None
        end = _parse_datetime(date_to, end=True, field="date_to") if date_to else None
    if start is not None:
        query = query.filter(AuditLog.created_at >= start)
    if end is not None:
        query = query.filter(AuditLog.created_at <= end)

    page = max(1, int(page or 1))
    page_size = min(100, max(1, int(page_size or 20)))
    total = query.count()
    rows = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return rows, total
