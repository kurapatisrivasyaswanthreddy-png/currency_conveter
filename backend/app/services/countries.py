"""Country -> currency reference data.

Reads the snapshot in app/data/country_currencies.json, which is generated from
ISO 4217 (SIX Group) and ISO 3166-1 by scripts/build_country_data.py.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "country_currencies.json"


@lru_cache
def load_country_data() -> dict[str, Any]:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


@lru_cache
def iso_minor_units() -> dict[str, int]:
    """{currency: decimal places} from the SIX ISO 4217 list (null 'N.A.' entries skipped)."""
    out: dict[str, int] = {}
    for c in load_country_data()["countries"]:
        for cur in c["currencies"]:
            if cur.get("minor_units") is not None:
                out[cur["code"]] = int(cur["minor_units"])
    return out


def pick_rate_currency(currencies: list[dict], supported: set[str]) -> str | None:
    """First of the country's ISO 4217 currencies that the rate provider covers."""
    for c in currencies:
        if c["code"] in supported:
            return c["code"]
    return None
