from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

from fastapi import Depends, Header, Request

from app.config import settings
from app.envelope import request_id_ctx, trace_id_ctx
from app.errors import DomainError, forbidden

ALL_PERMISSIONS = frozenset(
    {
        "product:read",
        "product:write",
        "product:dd",
        "product:catalog",
        "product:publish",
        "product:asset_select",
        "product:listing",
        "agent:use",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": ALL_PERMISSIONS,
    "platform_admin": ALL_PERMISSIONS,
    "operator": frozenset(
        {
            "product:read",
            "product:write",
            "product:dd",
            "product:catalog",
            "product:publish",
            "product:asset_select",
            "product:listing",
            "agent:use",
        }
    ),
    "product_dev": frozenset(
        {"product:read", "product:write", "product:dd", "product:catalog", "agent:use"}
    ),
    "viewer": frozenset({"product:read", "agent:use"}),
}

DEV_USER_ID = "00000000-0000-0000-0000-000000000001"


@dataclass(frozen=True)
class ActorContext:
    user_id: str
    roles: frozenset[str] = field(default_factory=lambda: frozenset({"admin"}))
    site_ids: frozenset[str] | None = None
    permissions: frozenset[str] = field(default_factory=lambda: ALL_PERMISSIONS)
    source: Literal["user", "agent", "system"] = "user"
    request_id: str = ""
    trace_id: str = ""
    agent_run_id: str | None = None

    def require(self, permission: str) -> None:
        if permission not in self.permissions:
            raise forbidden("FORBIDDEN", f"缺少权限 {permission}")

    def can_access_site(self, store_id: str | None) -> bool:
        if store_id is None or self.site_ids is None:
            return True
        return store_id in self.site_ids


def ensure_site_access(actor: ActorContext, store_id: str | None) -> None:
    if not actor.can_access_site(store_id):
        raise DomainError("SITE_SCOPE_DENIED", "无权访问目标站点", 403)


def _split_header(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def permissions_for_roles(roles: set[str]) -> frozenset[str]:
    permissions: set[str] = set()
    for role in roles:
        permissions.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return frozenset(permissions)


def get_actor(
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_roles: str | None = Header(default=None, alias="X-Roles"),
    x_site_ids: str | None = Header(default=None, alias="X-Site-Ids"),
    x_permissions: str | None = Header(default=None, alias="X-Permissions"),
    x_actor_source: str | None = Header(default=None, alias="X-Actor-Source"),
) -> ActorContext:
    roles = set(_split_header(x_roles)) or {"admin"}
    permissions = (
        frozenset(_split_header(x_permissions)) if x_permissions else permissions_for_roles(roles)
    )
    sites = _split_header(x_site_ids)
    site_ids: frozenset[str] | None
    if sites:
        site_ids = frozenset(sites)
    elif settings.default_site_ids:
        site_ids = frozenset(_split_header(settings.default_site_ids))
    else:
        site_ids = None
    source = x_actor_source if x_actor_source in {"user", "agent", "system"} else "user"
    return ActorContext(
        user_id=x_user_id or DEV_USER_ID,
        roles=frozenset(roles),
        site_ids=site_ids,
        permissions=permissions,
        source=source,  # type: ignore[arg-type]
        request_id=getattr(request.state, "request_id", request_id_ctx.get()),
        trace_id=getattr(request.state, "trace_id", trace_id_ctx.get()),
    )


def require_perm(permission: str):
    def _dep(actor: ActorContext = Depends(get_actor)) -> ActorContext:
        actor.require(permission)
        return actor

    return _dep


def system_actor(agent_run_id: str | None = None, site_ids: frozenset[str] | None = None) -> ActorContext:
    return ActorContext(
        user_id=DEV_USER_ID,
        roles=frozenset({"admin"}),
        site_ids=site_ids,
        permissions=ALL_PERMISSIONS,
        source="system",
        agent_run_id=agent_run_id,
    )


def new_user_id() -> str:
    return str(uuid.uuid4())
