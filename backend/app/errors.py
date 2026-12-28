from __future__ import annotations

from typing import Any


class DomainError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        http_status: int = 400,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details


def validation_error(message: str, details: Any | None = None) -> DomainError:
    return DomainError("VALIDATION_ERROR", message, 400, details)


def not_found(code: str, message: str) -> DomainError:
    return DomainError(code, message, 404)


def forbidden(code: str, message: str) -> DomainError:
    return DomainError(code, message, 403)


def conflict(code: str, message: str, details: Any | None = None) -> DomainError:
    return DomainError(code, message, 409, details)


def business_error(code: str, message: str, details: Any | None = None) -> DomainError:
    return DomainError(code, message, 422, details)
