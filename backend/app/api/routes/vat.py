"""Phase 4: VAT/GST calculator for one country, in its own currency.

    GET  /api/vat/rates/{country}   the official rates on a date: standard + other (reduced/zero/higher)
    POST /api/vat/calculate         add tax to a net price, or take it out of a gross price

Rates come from the same verified sources as the converter: the 27 EU countries live from
the European Commission (TEDB), other countries from the tax_rules database (each rule
checked against an official government publication). Where no verified rate exists,
nothing is estimated: the user may type a rate, which is labelled as unverified.

    add:     T = N × v / 100           G = N + T
    remove:  T = G × v / (100 + v)     N = G − T
T is rounded to the currency's minor units (ISO 4217, half up), so N + T = G exactly.
"""

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request

from app.core.errors import InvalidRequestError, NotFoundError
from app.schemas.currency import CountryCurrency, SourceInfo
from app.schemas.total_cost import CountryRef
from app.schemas.vat import (
    RateOption,
    Step,
    VatCalculateRequest,
    VatCalculateResponse,
    VatRatesResponse,
)
from app.services import eu_vat, tax_rules
from app.services.conversion import plain
from app.services.countries import find_country
from app.services.money import minor_units
from app.tax_engine.vat import calculate_vat, extract_vat

router = APIRouter(tags=["VAT / GST"])

ASSUMPTIONS = [
    "The tax of the selected country is applied to a sale inside that country.",
    "Which rate applies (standard, reduced, zero) depends on the product: GlobeTax uses the one you pick.",
    "Exemptions, reverse charge (B2B) and regional taxes are not applied automatically.",
    "The tax is rounded once, on the total, to the currency's smallest unit (half up).",
]
DISCLAIMER = (
    "Estimate for information only, not tax advice. Check the official source for the rules "
    "that apply to your product and situation."
)
EU_OTHER_LABEL = "Reduced rate (EU TEDB; which products it covers depends on the country)"


def get_tedb(request: Request) -> eu_vat.TedbClient:
    return request.app.state.tedb


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _check_date(on: date | None) -> date:
    today = _today()
    if on is None:
        return today
    if on > today:
        raise InvalidRequestError("The date cannot be in the future.", details={"field": "date"})
    return on


def _default_currency(currencies: list[dict]) -> str | None:
    """The country's first ISO currency that has minor units (skips funds like 'BOV')."""
    for c in currencies:
        if c.get("minor_units") is not None:
            return c["code"]
    return currencies[0]["code"] if currencies else None


async def rates_for(code: str, on: date, tedb: eu_vat.TedbClient) -> VatRatesResponse:
    country = find_country(code)
    if country is None:
        raise NotFoundError(f"Unknown country code '{code.strip().upper()}'.")
    common = dict(
        country=CountryRef(code=country["code"], name=country["name"]),
        on_date=on,
        currencies=[CountryCurrency(**c) for c in country["currencies"]],
        default_currency=_default_currency(country["currencies"]),
    )

    if eu_vat.covers(country["code"]):
        rates = await tedb.get_vat_rates(country["code"], on)  # errors -> 502/504 with a clear message
        options = [RateOption(rate=rates.standard_rate, kind="standard", label="Standard rate")]
        options += [
            RateOption(rate=r, kind="other", label=EU_OTHER_LABEL)
            for r in sorted(rates.reduced_rates, reverse=True)
            if r != rates.standard_rate
        ]
        return VatRatesResponse(
            status="verified",
            tax_name="VAT",
            standard_rate=rates.standard_rate,
            options=options,
            source=SourceInfo(name=eu_vat.SOURCE_NAME, url=eu_vat.SOURCE_URL, description=eu_vat.SOURCE_DESCRIPTION),
            source_type="live_api",
            rate_record_date=rates.record_date,
            retrieved_at=rates.retrieved_at,
            coverage="complete",
            note=rates.comment,
            special_regimes=rates.special_regimes,
            **common,
        )

    rule = tax_rules.get_rule(country["code"], on)
    if rule is None:
        return VatRatesResponse(
            status="unavailable", tax_name=None, standard_rate=None, options=[],
            reason=(
                f"GlobeTax has no verified official tax rate for {country['name']} yet, so it does not "
                "estimate one. You can type a rate yourself (it will be labelled as unverified)."
            ),
            **common,
        )

    meta = dict(
        tax_name=rule.tax_name,
        source=SourceInfo(
            name=rule.source_name,
            url=rule.source_url,
            description=f"Official publication, checked by GlobeTax on {rule.verified_on.isoformat()}.",
        ),
        source_type="official_rule",
        effective_from=rule.effective_from,
        valid_until=rule.valid_until,
        verified_on=rule.verified_on,
        stale=tax_rules.is_stale(rule, _today()),
        coverage=rule.coverage,
        note=rule.note,
    )
    if rule.kind == "none":
        return VatRatesResponse(
            status="no_national_tax", standard_rate=None, options=[], reason=rule.note, **meta, **common
        )
    if not tax_rules._in_force(rule, on):
        if rule.effective_from and on < rule.effective_from:
            why = f"applies from {rule.effective_from.isoformat()}; the rate before that date is not recorded"
        else:
            why = f"was only confirmed until {rule.valid_until.isoformat()} (temporary rate)"  # type: ignore[union-attr]
        return VatRatesResponse(
            status="unavailable", standard_rate=None, options=[],
            reason=f"GlobeTax's stored rate for {country['name']} {why}. You can type a rate yourself.",
            **meta, **common,
        )

    options = [RateOption(rate=rule.rate, kind="standard", label="Standard rate")]  # type: ignore[arg-type]
    options += [RateOption(rate=o.rate, kind="other", label=o.label) for o in rule.other_rates]
    return VatRatesResponse(status="verified", standard_rate=rule.rate, options=options, **meta, **common)


@router.get("/vat/rates/{country}", response_model=VatRatesResponse, summary="Official VAT/GST rates of a country")
async def get_rates(
    country: str,
    on_date: date | None = Query(None, alias="date", description="Date for the rates (default today)"),
    tedb: eu_vat.TedbClient = Depends(get_tedb),
) -> VatRatesResponse:
    return await rates_for(country, _check_date(on_date), tedb)


@router.post("/vat/calculate", response_model=VatCalculateResponse, summary="Add or remove VAT/GST")
async def calculate(body: VatCalculateRequest, tedb: eu_vat.TedbClient = Depends(get_tedb)) -> VatCalculateResponse:
    on = _check_date(body.date)
    rates = await rates_for(body.country, on, tedb)

    codes = [c.code for c in rates.currencies]
    currency = (body.currency or rates.default_currency or "").upper()
    if not currency:
        raise InvalidRequestError(f"{rates.country.name} has no currency in the ISO 4217 list.")
    if currency not in codes:
        raise InvalidRequestError(
            f"{currency} is not a currency of {rates.country.name} ({', '.join(codes)}).",
            details={"field": "currency"},
        )

    rate, label, status = _pick_rate(body, rates)
    tax_name = rates.tax_name if status == "verified" and rates.tax_name else "Tax"
    places, _ = minor_units(currency)
    rounding = f"rounded to {places} decimal place{'s' if places != 1 else ''} for {currency}, half up"
    v = plain(rate)

    rate_step = Step(
        title="Rate",
        formula="v",
        calculation=(
            f"{v}% ({label}, {rates.source.name if rates.source else ''})"
            if status == "verified"
            else f"{v}% (entered by you, not verified)"
        ),
    )
    if body.mode == "add":
        r = calculate_vat(body.amount, rate, currency)
        net, tax, gross, tax_unrounded, net_unrounded = r.taxable_amount, r.tax_amount, r.total, r.tax_unrounded, None
        steps = [
            rate_step,
            Step(title="Tax", formula="T = N × v / 100",
                 calculation=f"{plain(net)} × {v} / 100 = {plain(tax_unrounded)} → {plain(tax)} ({rounding})"),
            Step(title="Price with tax", formula="G = N + T",
                 calculation=f"{plain(net)} + {plain(tax)} = {plain(gross)}"),
        ]
    else:
        x = extract_vat(body.amount, rate, currency)
        net, tax, gross, tax_unrounded, net_unrounded = x.net, x.tax_amount, x.gross, x.tax_unrounded, x.net_unrounded
        steps = [
            rate_step,
            Step(title="Tax inside the price", formula="T = G × v / (100 + v)",
                 calculation=f"{plain(gross)} × {v} / {plain(Decimal(100) + rate)} = {plain(tax_unrounded)} "
                             f"→ {plain(tax)} ({rounding})"),
            Step(title="Price without tax", formula="N = G − T",
                 calculation=f"{plain(gross)} − {plain(tax)} = {plain(net)}"),
        ]

    return VatCalculateResponse(
        country=rates.country,
        mode=body.mode,
        currency=currency,
        minor_units=places,
        status=status,
        tax_name=tax_name,
        rate=rate,
        rate_label=label,
        net=net,
        tax=tax,
        gross=gross,
        tax_unrounded=tax_unrounded,
        net_unrounded=net_unrounded,
        steps=steps,
        rates=rates,
        assumptions=ASSUMPTIONS,
        disclaimer=DISCLAIMER,
    )


def _pick_rate(body: VatCalculateRequest, rates: VatRatesResponse) -> tuple[Decimal, str, str]:
    """(rate, label, status) for the user's choice. Never falls back to a guess."""
    if body.rate_choice == "custom":
        if body.rate is None:
            raise InvalidRequestError("Type the rate to use (custom rate).", details={"field": "rate"})
        return body.rate, "Rate entered by you", "user_entered"

    if rates.status != "verified":
        raise InvalidRequestError(
            (rates.reason or f"No verified rate for {rates.country.name}.")
            + " Choose 'custom' to type a rate.",
            details={"field": "rate_choice", "status": rates.status},
        )

    if body.rate_choice == "standard":
        return rates.standard_rate, "Standard rate", "verified"  # type: ignore[return-value]

    if body.rate is None:
        raise InvalidRequestError("Choose which official rate to use.", details={"field": "rate"})
    for option in rates.options:
        if option.kind == "other" and option.rate == body.rate:
            return option.rate, option.label, "verified"
    allowed = ", ".join(f"{plain(o.rate)}%" for o in rates.options if o.kind == "other") or "none"
    raise InvalidRequestError(
        f"{plain(body.rate)}% is not one of the official rates for {rates.country.name} "
        f"(other rates: {allowed}). Choose 'custom' to use it as your own rate.",
        details={"field": "rate"},
    )
