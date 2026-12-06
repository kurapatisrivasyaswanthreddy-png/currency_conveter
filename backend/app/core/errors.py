"""Application errors and the handlers that turn them into JSON responses.

Every error the API returns has the same shape:

    {"error": {"code": "invalid_currency", "message": "...", "details": {...}}}

so the frontend can show a clear message without guessing.
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("globetax.errors")


class GlobeTaxError(Exception):
    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class InvalidRequestError(GlobeTaxError):
    status_code = 400
    code = "invalid_request"


class InvalidCurrencyError(GlobeTaxError):
    status_code = 400
    code = "invalid_currency"


class NotFoundError(GlobeTaxError):
    status_code = 404
    code = "not_found"


class RateNotFoundError(GlobeTaxError):
    status_code = 404
    code = "rate_not_found"


class UpstreamUnavailableError(GlobeTaxError):
    """The exchange-rate provider could not be reached or returned an error."""

    status_code = 502
    code = "upstream_unavailable"


class UpstreamDataError(GlobeTaxError):
    """The provider answered, but with data we cannot trust or parse."""

    status_code = 502
    code = "upstream_bad_response"


class UpstreamTimeoutError(GlobeTaxError):
    status_code = 504
    code = "upstream_timeout"


def _error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(GlobeTaxError)
    async def _globetax_error(_: Request, exc: GlobeTaxError) -> JSONResponse:
        log = logger.warning if exc.status_code < 500 else logger.error
        log("%s (%s): %s", exc.code, exc.status_code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        problems = [
            {
                "field": ".".join(str(p) for p in err.get("loc", []) if p not in ("query", "body")),
                "message": err.get("msg", "Invalid value"),
            }
            for err in exc.errors()
        ]
        message = "; ".join(f"{p['field']}: {p['message']}" for p in problems) or "Invalid request"
        return JSONResponse(
            status_code=422,
            content=_error_body("validation_error", message, {"problems": problems}),
        )

    @app.exception_handler(Exception)
    async def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_error_body("internal_error", "An unexpected server error occurred."),
        )
