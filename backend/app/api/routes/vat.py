"""Phase 4: VAT/GST calculator from a source country to a destination country.

    GET  /api/vat/rates/{country}   the official rates on a date: standard + other (reduced/zero/higher)
    POST /api/vat/calculate         add tax to a net price, or take it out of a gross price

The destination country's tax is applied (destination principle). The amount is typed in the
source country's currency and, if that differs from the tax currency, converted first with the
official ECB rate (or a labelled market rate). The source country's treatment is reported, never
guessed: exports are shown as 0% only where its official source says so.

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

import logging

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_frankfurter, get_market
from app.core.errors import GlobeTaxError, InvalidRequestError, NotFoundError
from app.schemas.currency import CountryCurrency, SourceInfo
from app.schemas.total_cost import CountryRef
from app.schemas.vat import (
    OriginInfo,
    RateOption,
    Step,
    VatCalculateRequest,
    VatCalculateResponse,
    VatRatesResponse,
)
from app.services import eu_vat, tax_rules
from app.services.conversion import perform_conversion, plain, supported_currencies
from app.services.countries import find_country, pick_rate_currency
from app.services.frankfurter import FrankfurterClient
from app.services.market_rates import MarketRatesClient
from app.services.money import minor_units
from app.tax_engine.vat import calculate_vat, extract_vat

router = APIRouter(tags=["VAT / GST"])
logger = logging.getLogger("globetax.vat")

ASSUMPTIONS = [
    "Destination principle: the destination country's tax is applied. The source country's tax is "
    "not added (exports are often zero-rated; GlobeTax says so only where the official source does).",
    "For imports, customs duty and import fees are not included yet (Phase 5).",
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
async def calculate(
    body: VatCalculateRequest,
    tedb: eu_vat.TedbClient = Depends(get_tedb),
    fx: FrankfurterClient = Depends(get_frankfurter),
    market: MarketRatesClient = Depends(get_market),
) -> VatCalculateResponse:
    on = _check_date(body.date)
    rates = await rates_for(body.to_country, on, tedb)
    dest = rates.country
    origin_country = find_country(body.from_country or dest.code)
    if origin_country is None:
        raise InvalidRequestError(
            f"Unknown country code '{(body.from_country or '').strip().upper()}' for from_country.",
            details={"field": "from_country"},
        )
    origin_ref = CountryRef(code=origin_country["code"], name=origin_country["name"])
    cross_border = origin_ref.code != dest.code
    notes: list[str] = []

    # Tax currency (destination) and the currency of the typed amount (source by default).
    dest_codes = [c.code for c in rates.currencies]
    origin_codes = [c["code"] for c in origin_country["currencies"]]
    ecb: set[str] = set()
    market_only: set[str] = set()
    if cross_border or (body.amount_currency and body.amount_currency.upper() != (body.currency or "").upper()):
        ecb, market_only = await supported_currencies(fx, market)

    def convertible(cur_list: list[str]) -> str | None:
        as_dicts = [{"code": c} for c in cur_list]
        return pick_rate_currency(as_dicts, ecb) or pick_rate_currency(as_dicts, market_only)

    if body.currency:
        currency = body.currency.upper()
        if currency not in dest_codes:
            raise InvalidRequestError(
                f"{currency} is not a currency of {dest.name} ({', '.join(dest_codes)}).",
                details={"field": "currency"},
            )
    else:
        currency = (convertible(dest_codes) if cross_border else None) or rates.default_currency or ""
    if not currency:
        raise InvalidRequestError(f"{dest.name} has no currency in the ISO 4217 list.")

    if body.amount_currency:
        amount_currency = body.amount_currency.upper()
        if amount_currency not in origin_codes + dest_codes:
            raise InvalidRequestError(
                f"{amount_currency} is not a currency of {origin_ref.name} or {dest.name}.",
                details={"field": "amount_currency"},
            )
    elif cross_border:
        amount_currency = convertible(origin_codes) or _default_currency(origin_country["currencies"]) or currency
    else:
        amount_currency = currency

    conversion = None
    base = body.amount
    if amount_currency != currency:
        if amount_currency not in ecb | market_only:
            raise InvalidRequestError(
                f"No exchange-rate source has a rate for {amount_currency}, so the amount cannot be converted. "
                f"Enter the amount in {currency} instead.",
                details={"field": "amount_currency"},
            )
        if currency not in ecb | market_only:
            notes.append(
                f"No exchange-rate source has a rate for {currency}, so the amount was not converted: "
                f"{dest.name}'s tax is calculated on the amount in {amount_currency}."
            )
            currency = amount_currency
        else:
            conversion = await perform_conversion(fx, amount_currency, currency, body.amount, body.date, market)
            base = conversion.converted_amount

    origin = await _origin_info(origin_ref, dest, cross_border, on, tedb)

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
    conv_steps = []
    if conversion is not None:
        kind = "official ECB rate" if conversion.rate_kind == "central_bank_reference" else "market rate"
        conv_steps.append(
            Step(
                title=f"Convert {amount_currency} to {currency} ({kind}, {conversion.rate_date or 'latest'})",
                formula="C = A × R",
                calculation=f"{conversion.calculation} → {plain(base)} (rounded for {currency})",
            )
        )
    if body.mode == "add":
        r = calculate_vat(base, rate, currency)
        net, tax, gross, tax_unrounded, net_unrounded = r.taxable_amount, r.tax_amount, r.total, r.tax_unrounded, None
        steps = [
            rate_step,
            Step(title="Tax", formula="T = N × v / 100",
                 calculation=f"{plain(net)} × {v} / 100 = {plain(tax_unrounded)} → {plain(tax)} ({rounding})"),
            Step(title="Price with tax", formula="G = N + T",
                 calculation=f"{plain(net)} + {plain(tax)} = {plain(gross)}"),
        ]
    else:
        x = extract_vat(base, rate, currency)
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
        country=dest,
        from_country=origin_ref,
        to_country=dest,
        cross_border=cross_border,
        amount=body.amount,
        amount_currency=amount_currency,
        conversion=conversion,
        notes=notes + (conversion.notes if conversion else []),
        origin=origin,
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
        steps=conv_steps + steps,
        rates=rates,
        assumptions=ASSUMPTIONS,
        disclaimer=DISCLAIMER,
    )


async def _origin_info(
    origin: CountryRef, dest: CountryRef, cross_border: bool, on: date, tedb: eu_vat.TedbClient
) -> OriginInfo:
    """What GlobeTax knows about the source country's tax on this sale (never guessed)."""
    if not cross_border:
        return OriginInfo(status="domestic", summary=f"Domestic sale in {dest.name}: {dest.name}'s tax applies.")
    try:
        origin_rates = await rates_for(origin.code, on, tedb)
    except GlobeTaxError as exc:  # e.g. EU service down: the destination result is still valid
        logger.warning("Origin rates for %s unavailable: %s", origin.code, exc.message)
        origin_rates = None

    if origin_rates is not None:
        for o in origin_rates.options:
            if o.kind == "other" and o.rate == 0 and "export" in o.label.lower():
                return OriginInfo(
                    status="export_zero_rated",
                    summary=(
                        f"{origin.name}'s official source states a 0% rate for exports ({o.label}). "
                        f"{origin.name}'s tax is not added; {dest.name}'s tax is applied."
                    ),
                    rates=origin_rates,
                )
    return OriginInfo(
        status="not_verified",
        summary=(
            f"Destination principle: {dest.name}'s tax is applied. {origin.name}'s tax is not added. "
            f"GlobeTax has no verified rule on how {origin.name} taxes this sale (for example whether "
            "exports are zero-rated), so check this with the source country's tax authority."
        ),
        rates=origin_rates,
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
