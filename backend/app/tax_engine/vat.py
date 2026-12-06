"""Simple, explainable VAT/GST on a net (tax-exclusive) amount.

    T     = B × v / 100        (rounded to the currency's minor units)
    Total = B + T

B is the converted amount after rounding, so the displayed numbers always add up exactly.
"""

from dataclasses import dataclass
from decimal import Decimal, localcontext

from app.services.money import CALC_PRECISION, round_to_currency


@dataclass(frozen=True)
class VatResult:
    taxable_amount: Decimal
    rate: Decimal
    tax_unrounded: Decimal
    tax_amount: Decimal
    total: Decimal


def _plain(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def calculate_vat(taxable_amount: Decimal, rate_percent: Decimal, currency: str) -> VatResult:
    if rate_percent < 0 or rate_percent > 100:
        raise ValueError("Tax rate must be between 0 and 100 percent")
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        unrounded = taxable_amount * rate_percent / Decimal(100)
    tax = round_to_currency(unrounded, currency)
    return VatResult(
        taxable_amount=taxable_amount,
        rate=rate_percent,
        tax_unrounded=unrounded,
        tax_amount=tax,
        total=taxable_amount + tax,
    )


@dataclass(frozen=True)
class ExtractResult:
    """Tax taken out of a gross (tax-inclusive) price."""

    gross: Decimal
    rate: Decimal
    tax_unrounded: Decimal  # G × v / (100 + v), exact
    tax_amount: Decimal  # rounded to the currency's minor units
    net: Decimal  # G − T, so net + tax always equals the gross price exactly
    net_unrounded: Decimal  # G × 100 / (100 + v), exact (for information)


def extract_vat(gross: Decimal, rate_percent: Decimal, currency: str) -> ExtractResult:
    """Split a tax-inclusive price into net + tax.

        T = G × v / (100 + v)   (rounded to the currency's minor units)
        N = G − T
    """
    if rate_percent < 0 or rate_percent > 100:
        raise ValueError("Tax rate must be between 0 and 100 percent")
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        divisor = Decimal(100) + rate_percent
        tax_unrounded = gross * rate_percent / divisor
        net_unrounded = gross * Decimal(100) / divisor
    tax = round_to_currency(tax_unrounded, currency)
    return ExtractResult(
        gross=gross,
        rate=rate_percent,
        tax_unrounded=tax_unrounded,
        tax_amount=tax,
        net=gross - tax,
        net_unrounded=net_unrounded,
    )


def explain_tax(r: VatResult) -> str:
    return f"{_plain(r.taxable_amount)} × {_plain(r.rate)} / 100 = {_plain(r.tax_unrounded)}"


def explain_total(r: VatResult) -> str:
    return f"{_plain(r.taxable_amount)} + {_plain(r.tax_amount)} = {_plain(r.total)}"
