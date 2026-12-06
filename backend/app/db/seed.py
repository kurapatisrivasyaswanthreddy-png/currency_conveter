"""Load the version-controlled seed files into the database.

Seed files (edit these, never the database by hand):
    app/data/country_currencies.json   countries + ISO 4217 currencies (SIX Group, ISO 3166)
    app/data/tax_rules.json            national tax rules, each checked against an official source

The backend re-seeds automatically when it starts and the files have changed
(their SHA-256 differs from the one stored in seed_state). To do it by hand:

    python -m app.db.seed            # only if the files changed
    python -m app.db.seed --force    # always
"""

import argparse
import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Country, CountryCurrency, Currency, DataSource, SeedState, TaxRule

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
COUNTRY_FILE = DATA_DIR / "country_currencies.json"
TAX_FILE = DATA_DIR / "tax_rules.json"
SEED_FILES = (COUNTRY_FILE, TAX_FILE)


def seed_version() -> str:
    h = hashlib.sha256()
    for f in SEED_FILES:
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def stored_version(session: Session) -> str | None:
    row = session.get(SeedState, "seed_version")
    return row.value if row else None


def seed_if_needed(session: Session) -> bool:
    if stored_version(session) == seed_version():
        return False
    seed(session)
    return True


def seed(session: Session) -> dict[str, int]:
    """Replace all seed-owned rows with the contents of the seed files (one transaction)."""
    # Live sources are registered too, so /api/data-sources lists every source GlobeTax uses.
    from app.services import eu_vat, frankfurter, market_rates

    country_data = json.loads(COUNTRY_FILE.read_text(encoding="utf-8"))
    tax_data = json.loads(TAX_FILE.read_text(encoding="utf-8"))
    _check_tax_rules(tax_data["rules"], {c["code"] for c in country_data["countries"]})

    for table in (TaxRule, CountryCurrency, Country, Currency, DataSource, SeedState):
        session.execute(delete(table))
    session.flush()

    sources: dict[tuple[str, str], DataSource] = {}

    def source(name: str, url: str, kind: str, **extra) -> DataSource:
        key = (name, url)
        if key not in sources:
            sources[key] = DataSource(name=name, url=url, kind=kind, **extra)
            session.add(sources[key])
        return sources[key]

    for s in country_data["meta"]["sources"]:
        source(s["name"], s["url"], "standard", published=s.get("published"),
               version=s.get("version"), retrieved_from=s.get("retrieved_from"))
    source(frankfurter.SOURCE_NAME, frankfurter.SOURCE_URL, "live_api")
    source(market_rates.SOURCE_NAME, market_rates.SOURCE_URL, "live_api")
    source(eu_vat.SOURCE_NAME, eu_vat.SOURCE_URL, "live_api")

    currencies: dict[str, Currency] = {}
    for c in country_data["countries"]:
        country = Country(code=c["code"], name=c["name"], iso_name=c.get("iso_name"))
        for pos, cur in enumerate(c["currencies"]):
            if cur["code"] not in currencies:
                currencies[cur["code"]] = Currency(
                    code=cur["code"], name=cur["name"], minor_units=cur.get("minor_units")
                )
                session.add(currencies[cur["code"]])
            country.currency_links.append(
                CountryCurrency(currency_code=cur["code"], position=pos)
            )
        session.add(country)
    session.flush()

    for r in tax_data["rules"]:
        session.add(
            TaxRule(
                country_code=r["country"],
                tax_name=r["tax_name"],
                kind=r["kind"],
                rate=Decimal(r["rate"]) if r.get("rate") is not None else None,
                effective_from=_d(r.get("effective_from")),
                valid_until=_d(r.get("valid_until")),
                coverage=r.get("coverage", "partial"),
                note=r.get("note", ""),
                other_rates=json.dumps(
                    [{"rate": format(Decimal(o["rate"]), "f"), "label": o["label"]} for o in r.get("other_rates", [])]
                ),
                status="verified",
                source=source(r["source_name"], r["source_url"], "official_publication"),
                verified_on=date.fromisoformat(r["verified_on"]),
            )
        )

    state = {
        "seed_version": seed_version(),
        "seeded_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "country_data_generated_at": country_data["meta"]["generated_at"],
        "review_after_days": str(tax_data["meta"]["review_after_days"]),
    }
    session.add_all(SeedState(key=k, value=v) for k, v in state.items())
    session.flush()
    return {
        "countries": len(country_data["countries"]),
        "currencies": len(currencies),
        "tax_rules": len(tax_data["rules"]),
        "data_sources": len(sources),
    }


def _d(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _check_tax_rules(rules: list[dict], country_codes: set[str]) -> None:
    """Refuse a seed file with mistakes instead of loading bad data."""
    from app.services import eu_vat

    problems = []
    for r in rules:
        code = r.get("country")
        if code not in country_codes:
            problems.append(f"{code}: unknown country code")
        if eu_vat.covers(code or ""):
            problems.append(f"{code}: EU member state, its VAT comes live from TEDB")
        if not str(r.get("source_url", "")).startswith("http"):
            problems.append(f"{code}: missing official source URL")
        if r.get("kind") == "standard":
            rate = Decimal(r["rate"]) if r.get("rate") is not None else None
            if rate is None or not (0 < rate < 100):
                problems.append(f"{code}: standard rule needs a rate between 0 and 100")
        elif r.get("kind") == "none":
            if r.get("rate") is not None:
                problems.append(f"{code}: 'none' rule must not have a rate")
            if r.get("other_rates"):
                problems.append(f"{code}: 'none' rule must not have other_rates")
        else:
            problems.append(f"{code}: kind must be 'standard' or 'none'")
        seen = set()
        for o in r.get("other_rates", []):
            try:
                value = Decimal(str(o.get("rate")))
            except Exception:
                problems.append(f"{code}: other_rates entry {o!r} has no valid rate")
                continue
            if not (0 <= value < 100):
                problems.append(f"{code}: other rate {value} must be between 0 and 100")
            if r.get("rate") is not None and value == Decimal(r["rate"]):
                problems.append(f"{code}: other rate {value} repeats the standard rate")
            if value in seen:
                problems.append(f"{code}: other rate {value} listed twice")
            seen.add(value)
            if not str(o.get("label", "")).strip():
                problems.append(f"{code}: other rate {value} needs a label")
    if problems:
        raise ValueError("tax_rules.json has problems:\n  " + "\n  ".join(problems))


def main() -> None:
    from app.core.config import get_settings
    from app.db.reference import migrate
    from app.db.session import new_session, safe_url

    parser = argparse.ArgumentParser(description="Load the GlobeTax seed files into the database.")
    parser.add_argument("--force", action="store_true", help="re-seed even if the files did not change")
    args = parser.parse_args()

    url = get_settings().database_url
    migrate(url)
    with new_session(url) as session:
        if not args.force and stored_version(session) == seed_version():
            print(f"Database {safe_url(url)} is already up to date.")
            return
        counts = seed(session)
        session.commit()
        n = session.scalar(select(TaxRule.id).order_by(TaxRule.id.desc()).limit(1))
    print(f"Seeded {safe_url(url)}: {counts} (last tax rule id {n}).")


if __name__ == "__main__":
    main()
