"""Pure money arithmetic. No network, no framework: easy to unit-test.

All monetary values are `decimal.Decimal`, never `float`, because floats cannot
represent most decimal fractions exactly (0.1 + 0.2 != 0.3 in binary floating point).
"""

from decimal import ROUND_HALF_UP, Decimal, localcontext

# ISO 4217 minor units (number of decimal places) for the currencies Frankfurter
# publishes. Source: ISO 4217 list maintained by SIX Group,
# https://www.six-group.com/en/products-services/financial-information/data-standards.html
# Retrieved for GlobeTax Phase 1. Codes not listed here fall back to 2 decimals,
# and the API response says so explicitly.
ISO_4217_MINOR_UNITS: dict[str, int] = {
    "AUD": 2, "BGN": 2, "BRL": 2, "CAD": 2, "CHF": 2, "CNY": 2, "CZK": 2,
    "DKK": 2, "EUR": 2, "GBP": 2, "HKD": 2, "HUF": 2, "IDR": 2, "ILS": 2,
    "INR": 2, "ISK": 0, "JPY": 0, "KRW": 0, "MXN": 2, "MYR": 2, "NOK": 2,
    "NZD": 2, "PHP": 2, "PLN": 2, "RON": 2, "SEK": 2, "SGD": 2, "THB": 2,
    "TRY": 2, "USD": 2, "ZAR": 2,
}
DEFAULT_MINOR_UNITS = 2
ROUNDING_METHOD = "ROUND_HALF_UP"

# Precision used for intermediate results (28 significant digits is Python's default).
CALC_PRECISION = 28


def minor_units(currency: str) -> tuple[int, bool]:
    """Return (decimal places, whether the value came from the ISO 4217 table)."""
    if currency in ISO_4217_MINOR_UNITS:
        return ISO_4217_MINOR_UNITS[currency], True
    # Every other currency: the minor units published in the SIX ISO 4217 list (country snapshot).
    from app.services.countries import iso_minor_units  # local import avoids a cycle

    places = iso_minor_units().get(currency)
    if places is not None:
        return places, True
    return DEFAULT_MINOR_UNITS, False


def convert_amount(amount: Decimal, rate: Decimal) -> Decimal:
    """C = A x R, computed exactly (no rounding)."""
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        return amount * rate


def round_to_currency(value: Decimal, currency: str) -> Decimal:
    """Round to the currency's minor units using half-up rounding."""
    places, _ = minor_units(currency)
    quantum = Decimal(1).scaleb(-places)  # e.g. 0.01 for 2 places, 1 for 0 places
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def inverse_rate(rate: Decimal, places: int = 6) -> Decimal:
    """1 / R, rounded for display. Raises ValueError for a non-positive rate."""
    if rate <= 0:
        raise ValueError("Exchange rate must be positive")
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        return (Decimal(1) / rate).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
