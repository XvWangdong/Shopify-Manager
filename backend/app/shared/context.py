from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import Depends, Header, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import ActorContext, get_actor
from app.config import settings
from app.errors import DomainError

logger = logging.getLogger(__name__)


def ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def apply_rls_context(db: Session, actor: ActorContext, *, domain: str | None = None) -> None:
    bind = db.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return
    site_scope = "*" if actor.site_ids is None else ",".join(sorted(actor.site_ids))
    role = ",".join(sorted(actor.roles))
    db.execute(text("SELECT set_config('app.user_id', :v, true)"), {"v": actor.user_id or ""})
    db.execute(text("SELECT set_config('app.role', :v, true)"), {"v": role})
    db.execute(text("SELECT set_config('app.site_scope', :v, true)"), {"v": site_scope})
    db.execute(text("SELECT set_config('app.domain', :v, true)"), {"v": domain or ""})


def actor_key(actor: ActorContext) -> str:
    if actor.source == "agent":
        return f"agent:{actor.agent_run_id or actor.user_id}"
    if actor.source == "system":
        return f"service:{actor.user_id or 'system'}"
    return f"user:{actor.user_id}"


def require_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str:
    key = (idempotency_key or "").strip()
    if not key:
        raise DomainError(
            "VALIDATION_ERROR",
            "Idempotency-Key 必填",
            400,
            [{"field": "Idempotency-Key", "reason": "required", "message": "Idempotency-Key 必填"}],
        )
    if len(key) > 128:
        raise DomainError(
            "VALIDATION_ERROR",
            "Idempotency-Key 过长",
            400,
            [{"field": "Idempotency-Key", "reason": "too_long", "message": "Idempotency-Key 最长 128 字符"}],
        )
    return key


def service_actor(service_name: str) -> ActorContext:
    return ActorContext(
        user_id=service_name,
        roles=frozenset({"service"}),
        permissions=frozenset(),
        source="system",
    )


def get_internal_service(
    x_service_name: str | None = Header(default=None, alias="X-Service-Name"),
    x_service_token: str | None = Header(default=None, alias="X-Service-Token"),
) -> str:
    name = (x_service_name or "").strip()
    if not name or len(name) > 64:
        raise DomainError("UNAUTHENTICATED", "内部服务名称缺失或非法", 401)
    configured = settings.shared_internal_token
    if configured:
        if (x_service_token or "") != configured:
            raise DomainError("FORBIDDEN", "内部服务令牌无效", 403)
    elif not settings.dev_auth:
        raise DomainError("UNAUTHENTICATED", "内部服务令牌未配置", 401)
    return name


def _request_meta(request: Request | None, actor: ActorContext) -> tuple[str | None, str | None]:
    request_id = None
    trace_id = None
    if request is not None:
        request_id = getattr(request.state, "request_id", None)
        trace_id = getattr(request.state, "trace_id", None)
    return request_id or actor.request_id or None, trace_id or actor.trace_id or None


def require_shared_permission(permission: str):
    def _dep(request: Request, actor: ActorContext = Depends(get_actor)) -> ActorContext:
        if permission not in actor.permissions:
            from app.shared.services.audit import write_denied_audit

            request_id, trace_id = _request_meta(request, actor)
            write_denied_audit(
                actor=actor,
                action="shared.access.denied",
                resource_type="shared_endpoint",
                resource_id=f"{request.method} {request.url.path}",
                reason_code="FORBIDDEN",
                request_id=request_id,
                trace_id=trace_id,
                ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
            raise DomainError("FORBIDDEN", f"缺少权限 {permission}", 403)
        return actor

    return _dep


def ensure_shared_site_access(
    actor: ActorContext,
    store_id: str | None,
    *,
    action: str = "shared.access.denied",
    resource_type: str = "shared_endpoint",
    resource_id: str = "",
    request: Request | None = None,
) -> None:
    if store_id is None or actor.site_ids is None or store_id in actor.site_ids:
        return
    from app.shared.services.audit import write_denied_audit

    request_id, trace_id = _request_meta(request, actor)
    write_denied_audit(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        store_id=store_id,
        reason_code="SITE_SCOPE_DENIED",
        request_id=request_id,
        trace_id=trace_id,
    )
    raise DomainError("SITE_SCOPE_DENIED", "无权访问目标站点", 403)
