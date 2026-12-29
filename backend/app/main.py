from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import (
    agent,
    candidates,
    catalog,
    content,
    crawl,
    dev_platform,
    due_diligence,
    listing,
    mcp,
    media,
)
from app.database import init_db
from app.envelope import RequestContextMiddleware, error_envelope
from app.errors import DomainError
from app.shared.api import audit as shared_audit
from app.shared.api import codes as shared_codes
from app.shared.api import compat as shared_compat
from app.shared.api import dictionaries as shared_dictionaries
from app.shared.api import events as shared_events
from app.shared.api import files as shared_files
from app.shared.api import stores as shared_stores


def _validation_details(exc: RequestValidationError) -> list[dict[str, str]]:
    details: list[dict[str, str]] = []
    for error in exc.errors():
        loc = [str(part) for part in error.get("loc", ())]
        parts = [part for part in loc if part not in {"body", "query", "path", "header", "cookie"}]
        field = ".".join(parts) or ".".join(loc) or "request"
        details.append(
            {
                "field": field,
                "reason": str(error.get("type") or "invalid"),
                "message": str(error.get("msg") or "参数不合法"),
            }
        )
    return details


def create_app() -> FastAPI:
    app = FastAPI(title="Shopify Manager Product API", version="1.0.0")
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(shared_compat.DeprecationMiddleware)

    @app.exception_handler(DomainError)
    async def _domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status,
            content=error_envelope(request, exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=error_envelope(
                request,
                "VALIDATION_ERROR",
                "请求参数校验失败",
                _validation_details(exc),
            ),
        )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=error_envelope(request, "INTERNAL_ERROR", "服务内部错误"),
        )

    app.include_router(crawl.router)
    app.include_router(candidates.router)
    app.include_router(due_diligence.router)
    app.include_router(catalog.router)
    app.include_router(content.router)
    app.include_router(media.router)
    app.include_router(listing.router)
    app.include_router(mcp.router)
    app.include_router(dev_platform.router)
    app.include_router(agent.router)

    app.include_router(shared_codes.router, prefix="/api/v1/shared")
    app.include_router(shared_codes.internal_router, prefix="/api/v1/shared")
    app.include_router(shared_audit.router, prefix="/api/v1/shared")
    app.include_router(shared_audit.internal_router, prefix="/api/v1/shared")
    app.include_router(shared_stores.router, prefix="/api/v1/shared")
    app.include_router(shared_dictionaries.router, prefix="/api/v1/shared")
    app.include_router(shared_files.router, prefix="/api/v1/shared")
    app.include_router(shared_files.internal_router, prefix="/api/v1/shared")
    app.include_router(shared_events.router, prefix="/api/v1/shared")

    # Transitional aliases for legacy platform paths (deprecated; see DeprecationMiddleware).
    app.include_router(shared_files.router, prefix="/api/v1/platform", include_in_schema=False)
    app.include_router(shared_audit.router, prefix="/api/v1/platform", include_in_schema=False)
    app.include_router(shared_compat.router, prefix="/api/v1/platform", include_in_schema=False)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "product"}

    init_db()
    return app


app = create_app()
