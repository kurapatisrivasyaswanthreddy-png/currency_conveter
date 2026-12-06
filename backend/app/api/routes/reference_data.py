"""Phase 3: country and tax-rule database endpoints.

    GET /api/countries/{code}   one country: currencies, rate source, tax source, rule history
    GET /api/tax-rules          every stored national tax rule, with its official source
    GET /api/data-sources       every source GlobeTax uses, with how many rules cite it
    GET /api/database/status    which database is used, schema version, seed version, counts
"""

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_frankfurter, get_market
from app.core.errors import InvalidRequestError, NotFoundError
from app.db import models
from app.db.seed import SEED_FILES
from app.db.session import new_session, safe_url
from app.schemas.currency import CountryCurrency
from app.schemas.reference_data import (
    CountryProfile,
    DatabaseStatus,
    DataSourceOut,
    DataSourcesResponse,
    OtherRateOut,
    SourceRef,
    TaxRuleOut,
    TaxRulesResponse,
)
from app.schemas.total_cost import CountryRef
from app.services import eu_vat, tax_rules
from app.services.conversion import supported_currencies
from app.services.countries import find_country, load_country_data, pick_rate_currency
from app.services.frankfurter import FrankfurterClient
from app.services.market_rates import MarketRatesClient

router = APIRouter(tags=["Country & tax database"])

EU_NOTE = (
    "The 27 EU member states are not stored: their VAT rates are fetched live from the "
    "European Commission's TEDB service for the date of each calculation."
)


def get_db(request: Request):
    with new_session(request.app.state.reference.database_url) as session:
        yield session


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _rule_out(rule: tax_rules.TaxRule, names: dict[str, str], on: date, current_id: int | None) -> TaxRuleOut:
    return TaxRuleOut(
        id=rule.id,
        country=CountryRef(code=rule.country, name=names.get(rule.country, rule.country)),
        tax_name=rule.tax_name,
        kind=rule.kind,  # type: ignore[arg-type]
        rate=rule.rate,
        effective_from=rule.effective_from,
        valid_until=rule.valid_until,
        coverage=rule.coverage,  # type: ignore[arg-type]
        note=rule.note,
        other_rates=[OtherRateOut(rate=o.rate, label=o.label) for o in rule.other_rates],
        status="verified",
        in_force=rule.id == current_id and tax_rules._in_force(rule, on),
        stale=tax_rules.is_stale(rule, _today()),
        verified_on=rule.verified_on,
        source=SourceRef(name=rule.source_name, url=rule.source_url),
    )


def _names() -> dict[str, str]:
    return {c["code"]: c["name"] for c in load_country_data()["countries"]}


@router.get("/tax-rules", response_model=TaxRulesResponse, summary="All stored national tax rules")
def list_tax_rules(
    country: str | None = Query(None, description="Only this country (ISO 2-letter code)"),
    kind: str | None = Query(None, pattern="^(standard|none)$", description="standard or none"),
    on_date: date | None = Query(None, alias="date", description="Date for in_force (default today)"),
) -> TaxRulesResponse:
    on = on_date or _today()
    names = _names()
    rules = tax_rules.all_rules()
    if country:
        code = country.strip().upper()
        if code not in names:
            raise InvalidRequestError(f"Unknown country code '{code}'.", details={"field": "country"})
        rules = [r for r in rules if r.country == code]
    if kind:
        rules = [r for r in rules if r.kind == kind]
    current = {c: tax_rules.get_rule(c, on) for c in {r.country for r in rules}}
    out = [
        _rule_out(r, names, on, current[r.country].id if current[r.country] else None)
        for r in sorted(rules, key=lambda r: (names.get(r.country, r.country), r.effective_from or date.min))
    ]
    return TaxRulesResponse(
        on_date=on,
        count=len(out),
        countries=len({r.country.code for r in out}),
        review_after_days=tax_rules.review_after_days(),
        rules=out,
        eu_note=EU_NOTE,
    )


@router.get("/countries/{code}", response_model=CountryProfile, summary="One country's currency and tax profile")
async def country_profile(
    code: str,
    fx: FrankfurterClient = Depends(get_frankfurter),
    market: MarketRatesClient = Depends(get_market),
) -> CountryProfile:
    c = find_country(code)
    if c is None:
        raise NotFoundError(f"Unknown country code '{code.strip().upper()}'.")
    ecb, market_only = await supported_currencies(fx, market)
    rate_currency = pick_rate_currency(c["currencies"], ecb) or pick_rate_currency(c["currencies"], market_only)
    rate_source = None if rate_currency is None else ("ecb" if rate_currency in ecb else "market")

    today = _today()
    names = _names()
    history = tax_rules.rules_for(c["code"])
    current = tax_rules.get_rule(c["code"], today)
    current_ok = current is not None and tax_rules._in_force(current, today)

    if eu_vat.covers(c["code"]):
        tax_source, summary = "eu_tedb", (
            f"{c['name']} is an EU member state. Its VAT rate is fetched live from the European "
            "Commission (TEDB) for the date of each calculation."
        )
    elif current is not None and current.kind == "none":
        tax_source, summary = "no_national_tax", current.note
    elif current is not None:
        tax_source = "official_rule"
        summary = (
            f"{current.tax_name} {current.rate}% from {current.source_name}, checked on {current.verified_on}."
            if current_ok
            else f"A stored {current.tax_name} rule exists but is not in force today "
            f"({current.effective_from} – {current.valid_until or 'open'})."
        )
    else:
        tax_source, summary = None, (
            f"No verified official tax rate is stored for {c['name']} yet. GlobeTax does not estimate "
            "it; you can enter a rate yourself in the converter (labelled as yours)."
        )

    return CountryProfile(
        code=c["code"],
        name=c["name"],
        iso_name=c.get("iso_name"),
        currencies=[CountryCurrency(**cur) for cur in c["currencies"]],
        rate_currency=rate_currency,
        rate_source=rate_source,
        tax_source=tax_source,
        tax_summary=summary,
        current_rule=_rule_out(current, names, today, current.id) if current_ok and current else None,
        rule_history=[_rule_out(r, names, today, current.id if current_ok and current else None) for r in history],
    )


@router.get("/data-sources", response_model=DataSourcesResponse, summary="Every data source GlobeTax uses")
def list_data_sources(db: Session = Depends(get_db)) -> DataSourcesResponse:
    counts = dict(
        db.execute(select(models.TaxRule.source_id, func.count()).group_by(models.TaxRule.source_id)).all()
    )
    rows = db.scalars(select(models.DataSource).order_by(models.DataSource.kind, models.DataSource.name)).all()
    sources = [
        DataSourceOut(
            id=s.id, name=s.name, url=s.url, kind=s.kind,  # type: ignore[arg-type]
            published=s.published, version=s.version, tax_rules=counts.get(s.id, 0),
        )
        for s in rows
    ]
    return DataSourcesResponse(count=len(sources), sources=sources)


@router.get("/database/status", response_model=DatabaseStatus, summary="Database and seed status")
def database_status(request: Request, db: Session = Depends(get_db)) -> DatabaseStatus:
    ref = request.app.state.reference
    revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    counts = {
        name: db.scalar(select(func.count()).select_from(model)) or 0
        for name, model in (
            ("countries", models.Country),
            ("currencies", models.Currency),
            ("country_currencies", models.CountryCurrency),
            ("tax_rules", models.TaxRule),
            ("data_sources", models.DataSource),
        )
    }
    return DatabaseStatus(
        backend=db.get_bind().dialect.name,
        url=safe_url(ref.database_url),
        schema_revision=revision,
        seed_version=ref.seed_version,
        seeded_at=ref.seeded_at,
        seed_files=[f"app/data/{f.name}" for f in SEED_FILES],
        counts=counts,
    )
