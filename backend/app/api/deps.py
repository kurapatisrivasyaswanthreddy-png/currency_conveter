"""Shared FastAPI dependencies and request-parameter helpers."""

import re

from fastapi import Request

from app.core.errors import InvalidCurrencyError
from app.services.frankfurter import FrankfurterClient

_CODE_RE = re.compile(r"^[A-Z]{3}$")


def get_frankfurter(request: Request) -> FrankfurterClient:
    """The single shared client, created at startup in app.main.lifespan."""
    return request.app.state.frankfurter


def normalize_code(raw: str, field: str) -> str:
    """Trim + uppercase a currency code and check it looks like ISO 4217 (3 letters)."""
    code = raw.strip().upper()
    if not _CODE_RE.match(code):
        raise InvalidCurrencyError(
            f"'{raw}' is not a valid currency code for '{field}'. Use 3 letters, e.g. USD.",
            details={"field": field, "value": raw},
        )
    return code
