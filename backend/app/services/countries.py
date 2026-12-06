"""Country -> currency data, read from the GlobeTax database.

The data (ISO 4217 from SIX Group, ISO 3166-1) is seeded from
app/data/country_currencies.json, which scripts/build_country_data.py generates.
"""

from typing import Any


def _ref():
    from app.db.reference import current

    return current()


def load_country_data() -> dict[str, Any]:
    """{"countries": [{code, name, iso_name, currencies: [{code, name, minor_units}]}], "meta": {...}}"""
    ref = _ref()
    return {"countries": ref.countries, "meta": ref.country_meta}


def find_country(code: str) -> dict[str, Any] | None:
    code = code.strip().upper()
    return next((c for c in _ref().countries if c["code"] == code), None)


def iso_minor_units() -> dict[str, int]:
    """{currency: decimal places} from the SIX ISO 4217 list ('N.A.' entries skipped)."""
    return _ref().minor_units


def pick_rate_currency(currencies: list[dict], supported: set[str]) -> str | None:
    """First of the country's ISO 4217 currencies that the rate provider covers."""
    for c in currencies:
        if c["code"] in supported:
            return c["code"]
    return None
