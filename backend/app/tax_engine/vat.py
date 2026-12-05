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


def explain_tax(r: VatResult) -> str:
    return f"{_plain(r.taxable_amount)} × {_plain(r.rate)} / 100 = {_plain(r.tax_unrounded)}"


def explain_total(r: VatResult) -> str:
    return f"{_plain(r.taxable_amount)} + {_plain(r.tax_amount)} = {_plain(r.total)}"
