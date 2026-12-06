"""Stored, source-backed national VAT/GST rules (app/data/tax_rules.json).

Used for destination countries that have no live official tax API.
Each rule carries its official source, effective date and the date GlobeTax
verified it; rules not re-verified within `review_after_days` are flagged stale.
"""

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "tax_rules.json"


@dataclass(frozen=True)
class TaxRule:
    country: str
    tax_name: str
    kind: str  # "standard" | "none"
    rate: Decimal | None
    effective_from: date | None
    coverage: str  # "complete" | "partial"
    note: str
    source_name: str
    source_url: str
    verified_on: date
    valid_until: date | None = None  # for temporary rates (e.g. Thailand's reduced 7%)


@lru_cache
def _load() -> tuple[dict[str, TaxRule], int]:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    rules: dict[str, TaxRule] = {}
    for r in raw["rules"]:
        rules[r["country"]] = TaxRule(
            country=r["country"],
            tax_name=r["tax_name"],
            kind=r["kind"],
            rate=Decimal(r["rate"]) if r["rate"] is not None else None,
            effective_from=date.fromisoformat(r["effective_from"]) if r["effective_from"] else None,
            coverage=r["coverage"],
            note=r["note"],
            source_name=r["source_name"],
            source_url=r["source_url"],
            verified_on=date.fromisoformat(r["verified_on"]),
            valid_until=date.fromisoformat(r["valid_until"]) if r.get("valid_until") else None,
        )
    return rules, int(raw["meta"]["review_after_days"])


def get_rule(country: str) -> TaxRule | None:
    return _load()[0].get(country.upper())


def review_after_days() -> int:
    return _load()[1]


def is_stale(rule: TaxRule, today: date) -> bool:
    """True if the rule has not been re-checked within the review period."""
    return (today - rule.verified_on).days > review_after_days()


def standard_rule_count() -> int:
    return sum(1 for r in _load()[0].values() if r.kind == "standard")
