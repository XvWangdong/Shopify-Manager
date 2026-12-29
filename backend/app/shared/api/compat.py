from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware

from app.auth import ActorContext, get_actor
from app.database import get_db
from app.envelope import ok, page_result
from app.shared.context import apply_rls_context
from app.shared.services.stores import list_stores, store_to_dict

router = APIRouter(tags=["shared-compat"])


def _is_deprecated_path(path: str) -> bool:
    if path == "/api/v1/platform/stores" or path.startswith("/api/v1/platform/stores/"):
        return True
    if path == "/api/v1/platform/files" or path.startswith("/api/v1/platform/files/"):
        return True
    if path == "/api/v1/platform/audit-logs" or path.startswith("/api/v1/platform/audit-logs/"):
        return True
    return False


class DeprecationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if _is_deprecated_path(request.url.path):
            response.headers["Deprecation"] = "true"
            response.headers["Link"] = '</api/v1/shared>; rel="successor-version"'
        return response


@router.get("/stores")
def get_legacy_stores(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(get_actor),
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    apply_rls_context(db, actor)
    rows, total = list_stores(db, actor, status=status, page=page, page_size=page_size)
    return ok(request, page_result([store_to_dict(row) for row in rows], page, page_size, total))
