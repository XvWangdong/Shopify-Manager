from __future__ import annotations

import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")
trace_id_ctx: ContextVar[str] = ContextVar("trace_id", default="")


def new_request_id() -> str:
    return "req_" + uuid.uuid4().hex


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or new_request_id()
        trace_id = request.headers.get("traceparent") or uuid.uuid4().hex
        request.state.request_id = request_id
        request.state.trace_id = trace_id
        rid_token = request_id_ctx.set(request_id)
        tid_token = trace_id_ctx.set(trace_id)
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(rid_token)
            trace_id_ctx.reset(tid_token)
        response.headers["X-Request-Id"] = request_id
        response.headers["X-API-Version"] = "1"
        return response


def ok(request: Request, data: Any = None, *, code: str = "OK", message: str = "success") -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "data": data,
        "request_id": getattr(request.state, "request_id", request_id_ctx.get()),
        "trace_id": getattr(request.state, "trace_id", trace_id_ctx.get()),
    }


def error_envelope(request: Request, code: str, message: str, details: Any | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": getattr(request.state, "request_id", request_id_ctx.get()),
        "trace_id": getattr(request.state, "trace_id", trace_id_ctx.get()),
    }
    if details is not None:
        body["details"] = details
    return body


def page_result(items: list[Any], page: int, page_size: int, total: int) -> dict[str, Any]:
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


def dec_str(value: Decimal | float | int | str | None) -> str | None:
    if value is None:
        return None
    d = value if isinstance(value, Decimal) else Decimal(str(value))
    return format(d, "f")


def money_str(value: Decimal | float | int | str | None) -> str | None:
    return dec_str(value)


def rate_str(value: Decimal | float | int | str | None) -> str | None:
    return dec_str(value)


def dt_str(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
