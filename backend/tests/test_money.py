"""Unit tests for Decimal money arithmetic (no network)."""

from decimal import Decimal

import pytest

from app.services import money


def test_decimal_avoids_float_error():
    # With floats, 0.1 * 3 == 0.30000000000000004
    assert money.convert_amount(Decimal("0.1"), Decimal("3")) == Decimal("0.3")


def test_convert_is_exact_before_rounding():
    assert money.convert_amount(Decimal("100"), Decimal("0.92584")) == Decimal("92.58400")


def test_large_amount_keeps_precision():
    result = money.convert_amount(Decimal("123456789012.34"), Decimal("1.23456"))
    # Independent check with exact integers: (12345678901234 / 100) * (123456 / 100000)
    expected = Decimal(12345678901234 * 123456).scaleb(-7)
    assert result == expected
    assert str(result) == "152414813443.0744704"


@pytest.mark.parametrize(
    ("value", "currency", "expected"),
    [
        (Decimal("92.584"), "EUR", Decimal("92.58")),
        (Decimal("92.585"), "EUR", Decimal("92.59")),  # half-up, not banker's rounding
        (Decimal("150.5"), "JPY", Decimal("151")),  # JPY has 0 decimals
        (Decimal("1234.4"), "ISK", Decimal("1234")),
        (Decimal("0.005"), "USD", Decimal("0.01")),
    ],
)
def test_round_to_currency(value, currency, expected):
    assert money.round_to_currency(value, currency) == expected


def test_unknown_currency_defaults_to_two_places_and_is_flagged():
    places, verified = money.minor_units("XYZ")
    assert places == 2
    assert verified is False


def test_inverse_rate():
    assert money.inverse_rate(Decimal("0.8")) == Decimal("1.250000")


def test_inverse_rate_rejects_zero():
    with pytest.raises(ValueError):
        money.inverse_rate(Decimal("0"))
