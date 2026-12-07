"""Phase 9: compare the cost of one sale or import across several destination countries.

    POST /api/compare

For each destination it reuses the existing calculations (nothing new is estimated):
  * total cost (Phase 1-4): C = A × R, destination standard VAT/GST T = C × v / 100, Total = C + T
  * optionally import duty (Phase 5) for GB / US when a commodity code is given:
      GB: Total = V + D + import VAT, where import VAT = (V + D) × v / 100 replaces the VAT on C
      US: Total = V + D (no national VAT)
Each total is also expressed in the source currency (Total ÷ R, the inverse of the same rate)
so countries can be ranked. Rows with any missing part are shown but not ranked.
"""

import asyncio
import logging
from decimal import Decimal, localcontext

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_frankfurter, get_market
from app.api.routes import duty as duty_routes
from app.api.routes.total_cost import calculate_total_cost, get_tedb
from app.core.errors import GlobeTaxError, InvalidRequestError
from app.schemas.compare import CompareRequest, CompareResponse, CompareRow
from app.schemas.duty import ImportDutyRequest
from app.schemas.total_cost import CountryRef, TotalCostRequest, TotalCostResponse
from app.services import eu_vat, tax_rules
from app.services.countries import find_country
from app.services.frankfurter import FrankfurterClient
from app.services.market_rates import MarketRatesClient
from app.services.money import CALC_PRECISION, round_to_currency

router = APIRouter(tags=["Compare"])
logger = logging.getLogger("globetax.compare")

ASSUMPTIONS = [
    "The amount is a net price in the source country's currency.",
    "Each destination's standard VAT/GST rate is used (reduced rates depend on the product).",
    "Import duty is included only for destinations with a connected official tariff (United Kingdom, "
    "United States) and only when you give a commodity code for that destination.",
    "Totals in the source currency use the inverse of the same exchange rate (Total ÷ R).",
    "Shipping, payment fees, excise and additional duties are not included.",
]
DISCLAIMER = "Estimates for information only, not tax or customs advice."


def _no_national_tax(code: str) -> bool:
    rule = tax_rules.get_rule(code)
    return rule is not None and rule.kind == "none" and not eu_vat.covers(code)


def _error_row(country: CountryRef, message: str, duty_requested: bool) -> CompareRow:
    return CompareRow(
        country=country, currency=None, converted=False, rate=None, rate_kind=None, rate_date=None, base=None,
        tax_status="unavailable", tax_name=None, tax_rate=None, tax_amount=None, tax_source=None,
        duty_status="unavailable" if duty_requested else "not_requested",
        total=None, total_in_source=None, complete=False, rank=None, issues=[message],
    )


async def _row(code: str, body: CompareRequest, request: Request, fx, market, tedb, source_currency: str) -> CompareRow:
    c = find_country(code)
    country = CountryRef(code=code, name=c["name"] if c else code)
    hs = body.hs_codes.get(code)
    try:
        tc: TotalCostResponse = await calculate_total_cost(
            TotalCostRequest(amount=body.amount, from_country=body.from_country, to_country=code, date=body.date),
            fx=fx, market=market, tedb=tedb,
        )
    except GlobeTaxError as exc:
        return _error_row(country, exc.message, hs is not None)

    conv = tc.conversion
    issues: list[str] = []
    tax = tc.tax
    if tax.status == "verified":
        tax_status = "verified"
    elif _no_national_tax(code):
        tax_status = "no_national_tax"
    else:
        tax_status = "unavailable"
        issues.append(tax.reason or "No verified tax rate.")
    if not tc.converted:
        issues.append(f"No exchange rate for {country.name}'s currency: the total is in {source_currency}.")

    row = CompareRow(
        country=country, currency=tc.total.currency, converted=tc.converted, rate=conv.rate,
        rate_kind=conv.rate_kind, rate_date=conv.rate_date, base=conv.converted_amount,
        tax_status=tax_status, tax_name=tax.tax_name, tax_rate=tax.rate, tax_amount=tax.tax_amount,  # type: ignore[arg-type]
        tax_source=tax.source.name if tax.source else None,
        duty_status="not_requested", total=tc.total.amount if tax.tax_amount is not None or tax_status == "no_national_tax" else None,
        total_in_source=None, complete=False, rank=None, issues=issues,
    )

    if hs is not None:
        if code not in duty_routes.SUPPORTED:
            row.duty_status = "unavailable"
            issues.append(f"No official tariff is connected for {country.name}; import duty is not included.")
        else:
            try:
                d = await duty_routes.calculate(
                    ImportDutyRequest(destination=code, origin=body.from_country, hs_code=hs,
                                      customs_value=body.amount, value_currency=conv.from_currency, date=body.date),
                    request, fx, market,
                )
            except GlobeTaxError as exc:
                row.duty_status = "unavailable"
                row.total = None
                issues.append(f"Import duty: {exc.message}")
            else:
                row.duty_code = d.tariff.code if d.tariff else hs
                row.duty_expression = d.duty_measure.expression if d.duty_measure else None
                if d.status == "calculated" and d.landed_value is not None:
                    row.duty_status = "calculated"
                    row.duty_rate, row.duty_amount = d.duty_rate, d.duty_amount
                    if d.import_vat is not None:
                        row.import_vat_rate, row.import_vat_amount = d.import_vat.rate, d.import_vat.amount
                        row.tax_status, row.tax_amount = "replaced_by_import_vat", None
                    row.total = d.landed_value
                    row.currency = d.currency
                else:
                    row.duty_status = "not_calculated"
                    row.total = None
                    issues.append(f"The official duty is '{row.duty_expression}', not a plain percentage; "
                                  "no amount is calculated.")

    if row.total is not None and row.rate:
        with localcontext() as ctx:
            ctx.prec = CALC_PRECISION
            in_source = row.total / row.rate if row.converted else row.total
        row.total_in_source = round_to_currency(in_source, source_currency)
    row.complete = row.total is not None and row.tax_status != "unavailable" and row.duty_status in (
        "not_requested", "calculated")
    return row


@router.post("/compare", response_model=CompareResponse, summary="Compare total cost across destinations")
async def compare(
    body: CompareRequest,
    request: Request,
    fx: FrankfurterClient = Depends(get_frankfurter),
    market: MarketRatesClient = Depends(get_market),
    tedb: eu_vat.TedbClient = Depends(get_tedb),
) -> CompareResponse:
    src = find_country(body.from_country)
    if src is None:
        raise InvalidRequestError(f"Unknown country code '{body.from_country.upper()}' for from_country.")
    for code in body.to_countries:
        if find_country(code) is None:
            raise InvalidRequestError(f"Unknown country code '{code}' in to_countries.", details={"field": "to_countries"})
    unknown_hs = sorted(set(body.hs_codes) - set(body.to_countries))
    if unknown_hs:
        raise InvalidRequestError(f"Commodity codes given for countries not in the list: {', '.join(unknown_hs)}.")

    # Resolve the source currency once (same rule as the total-cost calculation).
    first = await calculate_total_cost(
        TotalCostRequest(amount=body.amount, from_country=body.from_country, to_country=body.from_country, date=body.date),
        fx=fx, market=market, tedb=tedb,
    )
    source_currency = first.conversion.from_currency

    rows = list(await asyncio.gather(*(
        _row(code, body, request, fx, market, tedb, source_currency) for code in body.to_countries
    )))
    ranked = sorted((r for r in rows if r.complete and r.total_in_source is not None), key=lambda r: r.total_in_source)
    for i, r in enumerate(ranked, start=1):
        r.rank = i

    notes = []
    kinds = {r.rate_kind for r in rows if r.rate_kind}
    if "market" in kinds:
        notes.append("Some rows use market exchange rates (not official ECB reference rates); they are marked.")
    if len(ranked) < len(rows):
        notes.append(f"{len(rows) - len(ranked)} destination(s) are not ranked because part of their cost could "
                     "not be calculated from official data.")
    return CompareResponse(
        amount=body.amount, from_country=CountryRef(code=src["code"], name=src["name"]),
        source_currency=source_currency, date=body.date, rows=rows, ranked=len(ranked),
        notes=notes, assumptions=ASSUMPTIONS, disclaimer=DISCLAIMER,
    )
