"""Shared shapes for official import-tariff sources (Phase 5).

A duty is only *calculated* by GlobeTax when the official expression is a plain ad-valorem
percentage (e.g. "12.00 %", "Free"). Specific or compound duties (e.g. "£2.50 / 100 kg",
"4.4¢/kg + 6%") need quantities and other data, so they are shown exactly as published
and reported as "not calculated": GlobeTax never converts them into a guessed percentage.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

_PERCENT = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*%\s*$")
_TAGS = re.compile(r"<[^>]+>")


def clean(text: str | None) -> str:
    """Strip HTML tags and collapse whitespace (the UK API formats some fields as HTML)."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", _TAGS.sub(" ", text)).strip()


def ad_valorem(expression: str) -> Decimal | None:
    """'12.00 %' -> 12.00, 'Free' -> 0; anything else (specific/compound duty) -> None."""
    text = clean(expression)
    if text.lower() == "free":
        return Decimal(0)
    m = _PERCENT.match(text)
    return Decimal(m.group(1)) if m else None


@dataclass(frozen=True)
class TariffHit:
    """One search result: a code that can be declared, with its description."""

    code: str
    description: str


@dataclass(frozen=True)
class DutyMeasure:
    kind: str  # "third_country" | "preferential" | "additional" | "vat" | "general" | "special" | "other"
    expression: str  # exactly as published, e.g. "12.00 %", "Free", "£2.50 / 100 kg"
    rate: Decimal | None  # set only for plain ad-valorem expressions
    area: str | None = None  # who it applies to, e.g. "European Union", "ERGA OMNES (all countries)"
    applies_to_origin: bool | None = None  # True / False when known for the chosen origin
    note: str | None = None


@dataclass
class TariffLine:
    destination: str  # ISO code of the importing country: GB, US
    code: str
    description: str
    measures: list[DutyMeasure]
    source_name: str
    source_url: str  # human-readable official page for this code
    api_url: str
    retrieved_at: datetime
    as_of: date | None = None
    footnotes: list[str] = field(default_factory=list)
    coverage_notes: list[str] = field(default_factory=list)

    def first(self, kind: str) -> DutyMeasure | None:
        return next((m for m in self.measures if m.kind == kind), None)
