"""Reference data read from the database, kept in memory for fast lookups.

The database is the store; this module holds a read-only snapshot of it that the
calculation code uses (country lists and tax rules are read on every request, and
they change only when the seed files change). `prepare()` migrates, seeds if needed
and reloads the snapshot; it runs when the backend starts.
"""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Country, CountryCurrency, SeedState, TaxRule as TaxRuleRow
from app.db.seed import seed_if_needed
from app.db.session import new_session

BACKEND_DIR = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ReferenceData:
    database_url: str
    countries: list[dict[str, Any]]
    country_meta: dict[str, Any]
    rules: dict[str, tuple]  # country -> tuple[tax_rules.TaxRule, ...] sorted by effective_from
    minor_units: dict[str, int]
    review_after_days: int
    seed_version: str
    seeded_at: str
    counts: dict[str, int] = field(default_factory=dict)


_current: ReferenceData | None = None


def migrate(url: str) -> None:
    """Bring the database schema to the latest Alembic migration."""
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")


def prepare(url: str) -> ReferenceData:
    global _current
    migrate(url)
    with new_session(url) as session:
        if seed_if_needed(session):
            session.commit()
        _current = _load(session, url)
    return _current


def current() -> ReferenceData:
    """The loaded snapshot; loads the configured database on first use (e.g. in scripts)."""
    if _current is None:
        from app.core.config import get_settings

        prepare(get_settings().database_url)
    assert _current is not None
    return _current


def _load(session: Session, url: str) -> ReferenceData:
    import json
    from decimal import Decimal

    from app.services.tax_rules import OtherRate, TaxRule

    state = {s.key: s.value for s in session.scalars(select(SeedState))}
    countries_rows = session.scalars(
        select(Country)
        .options(selectinload(Country.currency_links).selectinload(CountryCurrency.currency))
        .order_by(Country.name)
    ).all()
    countries = [
        {
            "code": c.code,
            "name": c.name,
            "iso_name": c.iso_name,
            "currencies": [
                {"code": l.currency.code, "name": l.currency.name, "minor_units": l.currency.minor_units}
                for l in c.currency_links
            ],
        }
        for c in countries_rows
    ]
    minor_units = {
        cur["code"]: cur["minor_units"]
        for c in countries
        for cur in c["currencies"]
        if cur["minor_units"] is not None
    }

    from app.db.models import DataSource

    standard_sources = session.scalars(select(DataSource).where(DataSource.kind == "standard")).all()
    country_meta = {
        "sources": [
            {"name": s.name, "url": s.url, "published": s.published, "version": s.version}
            for s in standard_sources
        ],
        "generated_at": state.get("country_data_generated_at", ""),
    }

    rules: dict[str, list] = {}
    for r in session.scalars(select(TaxRuleRow).options(selectinload(TaxRuleRow.source))):
        rules.setdefault(r.country_code, []).append(
            TaxRule(
                id=r.id,
                country=r.country_code,
                tax_name=r.tax_name,
                kind=r.kind,
                rate=r.rate,
                effective_from=r.effective_from,
                valid_until=r.valid_until,
                coverage=r.coverage,
                note=r.note,
                source_name=r.source.name,
                source_url=r.source.url,
                verified_on=r.verified_on,
                other_rates=tuple(
                    OtherRate(rate=Decimal(o["rate"]), label=o["label"]) for o in json.loads(r.other_rates or "[]")
                ),
            )
        )
    ordered = {
        code: tuple(sorted(lst, key=lambda x: x.effective_from or date.min))
        for code, lst in rules.items()
    }
    return ReferenceData(
        database_url=url,
        countries=countries,
        country_meta=country_meta,
        rules=ordered,
        minor_units=minor_units,
        review_after_days=int(state.get("review_after_days", "180")),
        seed_version=state.get("seed_version", ""),
        seeded_at=state.get("seeded_at", ""),
        counts={
            "countries": len(countries),
            "currencies": len({cur["code"] for c in countries for cur in c["currencies"]}),
            "tax_rules": sum(len(v) for v in ordered.values()),
        },
    )
