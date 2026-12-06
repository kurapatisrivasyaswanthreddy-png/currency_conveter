"""POST /api/total-cost/calculate: converted amount + tax = total.

Steps
  1. Resolve both countries to the currency used for conversion.
  2. Convert the amount with the live reference rate (Frankfurter).
  3. Look up the destination country's standard VAT rate from a verified source
     (EU TEDB live for the 27 EU member states, else a stored rule from an official
     publication in app/data/tax_rules.json). If there is none, use a rate the user
     typed (clearly labelled), or report the tax as unavailable. Never guess.
  4. T = B × v / 100 and Total = B + T, with every step explained.
"""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_frankfurter, get_market
from app.core.errors import GlobeTaxError, InvalidRequestError
from app.schemas.currency import SourceInfo
from app.schemas.total_cost import (
    CountryRef,
    TaxBlock,
    TotalBlock,
    TotalCostRequest,
    TotalCostResponse,
)
from app.services import eu_vat, tax_rules
from app.services.conversion import perform_conversion, plain, supported_currencies
from app.services.countries import load_country_data, pick_rate_currency
from app.services.frankfurter import FrankfurterClient
from app.services.market_rates import MarketRatesClient
from app.tax_engine.vat import calculate_vat, explain_tax, explain_total

router = APIRouter(tags=["Total cost"])
logger = logging.getLogger("globetax.total_cost")

ASSUMPTIONS = [
    "Destination principle: the tax of the To country is applied.",
    "The amount is treated as a net price (tax not already included).",
    "The standard rate is used. Reduced rates and exemptions depend on the product, "
    "which cannot be selected yet.",
    "Customs duty, shipping and payment fees are not included yet (later phases).",
]
DISCLAIMER = (
    "Estimate for information only, not tax advice. Whether tax is due, and at which rate, "
    "depends on the product, the parties involved and local rules."
)


def get_tedb(request: Request) -> eu_vat.TedbClient:
    return request.app.state.tedb


def _resolve_country(
    code: str, field: str, ecb: set[str], market_only: set[str], required: bool = True
) -> tuple[CountryRef, str | None]:
    """Country + the currency used for conversion (ECB-covered first, then market-covered).

    Returns currency None when no source has a rate and `required` is False.
    """
    code = code.strip().upper()
    match = next((c for c in load_country_data()["countries"] if c["code"] == code), None)
    if match is None:
        raise InvalidRequestError(f"Unknown country code '{code}' for {field}.", details={"field": field})
    currency = pick_rate_currency(match["currencies"], ecb) or pick_rate_currency(
        match["currencies"], market_only
    )
    if currency is None and required:
        codes = ", ".join(c["code"] for c in match["currencies"])
        raise InvalidRequestError(
            f"No exchange-rate source yet for {match['name']} ({codes}).", details={"field": field}
        )
    return CountryRef(code=code, name=match["name"]), currency


@router.post(
    "/total-cost/calculate",
    response_model=TotalCostResponse,
    summary="Converted amount + destination tax = total",
)
async def calculate_total_cost(
    body: TotalCostRequest,
    fx: FrankfurterClient = Depends(get_frankfurter),
    market: MarketRatesClient = Depends(get_market),
    tedb: eu_vat.TedbClient = Depends(get_tedb),
) -> TotalCostResponse:
    ecb, market_only = await supported_currencies(fx, market)
    from_ref, src = _resolve_country(body.from_country, "from_country", ecb, market_only)
    to_ref, dst = _resolve_country(body.to_country, "to_country", ecb, market_only, required=False)

    converted = dst is not None
    if not converted:
        # No exchange rate for the destination currency: still apply its tax, in the original currency.
        dst = src
    conversion = await perform_conversion(fx, src, dst, body.amount, body.date, market)  # type: ignore[arg-type]
    if not converted:
        conversion.notes.insert(
            0,
            f"No exchange-rate source has a rate for {to_ref.name}'s currency, so the amount was not "
            f"converted. {to_ref.name}'s tax is applied to the original amount in {src}.",
        )
    base = conversion.converted_amount
    situation_on = body.date or datetime.now(timezone.utc).date()

    tax = await _tax_block(tedb, to_ref, dst, base, situation_on, body)

    if tax.tax_amount is not None:
        total_amount = base + tax.tax_amount
        total = TotalBlock(
            amount=total_amount,
            currency=dst,
            includes_tax=True,
            formula="Total = C + T",
            calculation=f"{plain(base)} + {plain(tax.tax_amount)} = {plain(total_amount)}",
        )
    else:
        total = TotalBlock(
            amount=base,
            currency=dst,
            includes_tax=False,
            formula="Total = C (tax not included)",
            calculation=f"{plain(base)} (tax unknown)",
        )

    return TotalCostResponse(
        from_country=from_ref,
        to_country=to_ref,
        conversion=conversion,
        converted=converted,
        tax=tax,
        total=total,
        assumptions=ASSUMPTIONS,
        disclaimer=DISCLAIMER,
    )


async def _tax_block(tedb, to_ref, currency, base, situation_on, body) -> TaxBlock:
    common = dict(country=to_ref, currency=currency, rate_situation_date=situation_on)

    if eu_vat.covers(to_ref.code):
        try:
            rates = await tedb.get_vat_rates(to_ref.code, situation_on)
        except GlobeTaxError as exc:
            logger.warning("VAT lookup failed for %s: %s", to_ref.code, exc.message)
            reason = f"Could not get the verified VAT rate: {exc.message}"
            if body.manual_tax_rate is not None:
                return _user_entered(body, base, common, extra_reason=reason)
            return TaxBlock(
                status="unavailable", tax_name="VAT", rate=None, taxable_amount=None,
                tax_amount=None, reason=reason + " Try again, or enter a rate yourself.", **common,
            )

        result = calculate_vat(base, rates.standard_rate, currency)
        return TaxBlock(
            status="verified",
            tax_name="VAT",
            rate=rates.standard_rate,
            rate_type="standard",
            taxable_amount=result.taxable_amount,
            tax_amount=result.tax_amount,
            tax_amount_unrounded=result.tax_unrounded,
            calculation=explain_tax(result),
            rate_record_date=rates.record_date,
            retrieved_at=rates.retrieved_at,
            source=SourceInfo(
                name=eu_vat.SOURCE_NAME, url=eu_vat.SOURCE_URL, description=eu_vat.SOURCE_DESCRIPTION
            ),
            source_type="live_api",
            coverage="complete",
            reduced_rates=rates.reduced_rates,
            special_regimes=rates.special_regimes,
            source_comment=rates.comment,
            **common,
        )

    rule = tax_rules.get_rule(to_ref.code)
    if rule is not None:
        block = _from_rule(rule, base, currency, situation_on, common)
        # e.g. US (no national tax): the user may still enter their state/local sales-tax rate.
        if block.status == "unavailable" and body.manual_tax_rate is not None:
            return _user_entered(body, base, common, extra_reason=block.reason or "")
        # A PwC reference rate is not government-verified, so a rate the user types replaces it.
        if block.status == "reference" and body.manual_tax_rate is not None:
            return _user_entered(
                body, base, common,
                extra_reason=f"You replaced the PwC reference rate ({plain(rule.rate)}%) with your own rate.",
            )
        return block

    reason = (
        f"GlobeTax has no tax-rate source for {to_ref.name} yet. "
        "Verified rates: 27 EU countries (live, European Commission) and "
        f"{tax_rules.standard_rule_count()} other countries (official publications); "
        f"reference rates (PwC) for {tax_rules.standard_rule_count('reference')} more."
    )
    if body.manual_tax_rate is not None:
        return _user_entered(body, base, common, extra_reason=reason)
    return TaxBlock(
        status="unavailable", tax_name="Tax", rate=None, taxable_amount=None, tax_amount=None,
        reason=reason + " You can enter a rate yourself.", **common,
    )


def _from_rule(rule: tax_rules.TaxRule, base, currency, situation_on, common) -> TaxBlock:
    """Build the tax block from a stored, source-backed national rule (official or PwC reference)."""
    official = rule.tier == "official"
    source = SourceInfo(
        name=rule.source_name,
        url=rule.source_url,
        description=(
            f"Official publication, checked by GlobeTax on {rule.verified_on.isoformat()}."
            if official
            else f"Professional reference (PwC), not a government source; retrieved by GlobeTax on "
            f"{rule.verified_on.isoformat()}."
        ),
    )
    meta = dict(
        source=source,
        source_type="official_rule" if official else "reference",
        effective_from=rule.effective_from,
        verified_on=rule.verified_on,
        valid_until=rule.valid_until,
        stale=tax_rules.is_stale(rule, datetime.now(timezone.utc).date()),
        coverage=rule.coverage,
        coverage_note=rule.note,
    )

    if rule.kind == "none":
        return TaxBlock(
            status="unavailable", tax_name=rule.tax_name, rate=None, taxable_amount=None,
            tax_amount=None, reason=rule.note, **meta, **common,
        )
    if rule.effective_from and situation_on < rule.effective_from:
        return TaxBlock(
            status="unavailable", tax_name=rule.tax_name, rate=None, taxable_amount=None,
            tax_amount=None,
            reason=(
                f"GlobeTax's stored rule for {common['country'].name} applies from "
                f"{rule.effective_from.isoformat()}; the rate before that date is not recorded."
            ),
            **meta, **common,
        )
    if rule.valid_until and situation_on > rule.valid_until:
        return TaxBlock(
            status="unavailable", tax_name=rule.tax_name, rate=None, taxable_amount=None,
            tax_amount=None,
            reason=(
                f"GlobeTax's stored rate for {common['country'].name} was only confirmed until "
                f"{rule.valid_until.isoformat()} (temporary rate); it has not been re-checked for later dates."
            ),
            **meta, **common,
        )

    result = calculate_vat(base, rule.rate, currency)
    return TaxBlock(
        status="verified" if official else "reference",
        tax_name=rule.tax_name,
        rate=rule.rate,
        rate_type="standard",
        taxable_amount=result.taxable_amount,
        tax_amount=result.tax_amount,
        tax_amount_unrounded=result.tax_unrounded,
        calculation=explain_tax(result),
        **meta,
        **common,
    )


def _user_entered(body, base, common, extra_reason: str) -> TaxBlock:
    result = calculate_vat(base, body.manual_tax_rate, common["currency"])
    return TaxBlock(
        status="user_entered",
        tax_name="Tax",
        rate=result.rate,
        rate_type="user-entered",
        source_type="user",
        taxable_amount=result.taxable_amount,
        tax_amount=result.tax_amount,
        tax_amount_unrounded=result.tax_unrounded,
        calculation=explain_tax(result),
        reason=extra_reason + " The rate used was entered by you and has not been verified.",
        **common,
    )
