"""National VAT/GST rules from the GlobeTax database (table tax_rules).

Used for destination countries that have no live official tax API. Every stored rule
was checked against an official government / tax-authority publication: there are no
estimates and no third-party reference rates. Each rule carries its source, the date it
took effect, an optional end date (temporary rates) and the date GlobeTax checked it;
rules not re-checked within `review_after_days` are flagged stale.

A country may have several rules (rate history). `get_rule(country, on_date)` returns
the one in force on that date.
"""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal


@dataclass(frozen=True)
class OtherRate:
    """A reduced, zero or higher rate stated by the rule's official source."""

    rate: Decimal
    label: str  # what it applies to, as described by the source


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
    id: int | None = None
    other_rates: tuple[OtherRate, ...] = ()


def _ref():
    from app.db.reference import current

    return current()


def rules_for(country: str) -> tuple[TaxRule, ...]:
    """All stored rules for a country, oldest first."""
    return _ref().rules.get(country.upper(), ())


def all_rules() -> list[TaxRule]:
    return [r for rules in _ref().rules.values() for r in rules]


def get_rule(country: str, on_date: date | None = None) -> TaxRule | None:
    """The rule in force on `on_date` (default today).

    If none is in force, the nearest rule is returned so the caller can explain why it
    does not apply (not yet in force / temporary rate ended).
    """
    rules = rules_for(country)
    if not rules:
        return None
    d = on_date or datetime.now(timezone.utc).date()
    in_force = [r for r in rules if _in_force(r, d)]
    if in_force:
        return max(in_force, key=lambda r: r.effective_from or date.min)
    future = [r for r in rules if r.effective_from and r.effective_from > d]
    return min(future, key=lambda r: r.effective_from) if future else rules[-1]


def _in_force(rule: TaxRule, d: date) -> bool:
    return (rule.effective_from is None or rule.effective_from <= d) and (
        rule.valid_until is None or d <= rule.valid_until
    )


def review_after_days() -> int:
    return _ref().review_after_days


def is_stale(rule: TaxRule, today: date) -> bool:
    """True if the rule has not been re-checked within the review period."""
    return (today - rule.verified_on).days > review_after_days()


def standard_rule_count() -> int:
    """Number of countries with a stored standard rate."""
    return sum(1 for rules in _ref().rules.values() if any(r.kind == "standard" for r in rules))
