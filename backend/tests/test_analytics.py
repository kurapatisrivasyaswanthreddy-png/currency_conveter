"""Tests for GET /api/historical-rates and the analytics functions (Phase 2).

All rates here are MOCK values from conftest.MOCK_SERIES_USD.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.services import analytics

URL = "/api/historical-rates"


def get(client, **params):
    query = {"base": "USD", "symbols": "EUR,INR", "start": "2026-01-01", "end": "2026-02-28", **params}
    return client.get(URL, params=query)


# ----------------------------------------------------------- pure functions
def test_pct_change_is_exact_decimal():
    assert analytics.pct_change(Decimal("0.90"), Decimal("0.88")) == Decimal("-2.2222")
    assert analytics.pct_change(Decimal("80"), Decimal("83")) == Decimal("3.7500")


def test_monthly_keeps_last_published_day_of_each_month():
    series = {
        date(2026, 1, 2): {"EUR": Decimal("1")},
        date(2026, 1, 30): {"EUR": Decimal("2")},
        date(2026, 2, 2): {"EUR": Decimal("3")},
    }
    assert list(analytics.monthly(series)) == [date(2026, 1, 30), date(2026, 2, 2)]


def test_stats_for_missing_currency_is_none():
    assert analytics.stats_for({date(2026, 1, 2): {"EUR": Decimal("1")}}, "GBP") is None


# ---------------------------------------------------------------- endpoint
def test_daily_history_and_statistics(client):
    r = get(client)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["interval"] == "daily"
    assert body["first_date"] == "2025-12-31"  # snapped to the previous published day
    assert body["last_date"] == "2026-02-27"
    assert len(body["points"]) == 5
    assert any("previous published rate" in n for n in body["notes"])

    eur = next(s for s in body["stats"] if s["currency"] == "EUR")
    # MOCK: 0.90 -> 0.88; high 0.95 on 2026-01-30; low 0.88; mean 4.56 / 5 = 0.912
    assert eur["start_rate"] == "0.9"
    assert eur["end_rate"] == "0.88"
    assert eur["change"] == "-0.02"
    assert eur["change_pct"] == "-2.2222"
    assert (eur["high"], eur["high_date"]) == ("0.95", "2026-01-30")
    assert (eur["low"], eur["low_date"]) == ("0.88", "2026-02-27")
    assert eur["average"] == "0.912000"
    assert eur["observations"] == 5
    assert eur["name"] == "Euro"

    inr = next(s for s in body["stats"] if s["currency"] == "INR")
    assert inr["change_pct"] == "3.7500"
    assert (inr["high"], inr["high_date"]) == ("84.0", "2026-02-02")


def test_points_carry_change_from_start(client):
    points = get(client).json()["points"]
    assert points[0]["change_pct"] == {"EUR": "0.0000", "INR": "0.0000"}
    assert points[2]["change_pct"]["EUR"] == "5.5556"  # (0.95 - 0.90) / 0.90 x 100


def test_monthly_interval_uses_month_end_rates(client):
    body = get(client, interval="monthly").json()
    assert [p["date"] for p in body["points"]] == ["2025-12-31", "2026-01-30", "2026-02-27"]
    eur = next(s for s in body["stats"] if s["currency"] == "EUR")
    assert eur["average"] == "0.910000"  # (0.90 + 0.95 + 0.88) / 3
    assert eur["observations"] == 3
    assert "month-end" in body["definitions"]["monthly"]


def test_base_is_removed_from_symbols(client):
    body = get(client, symbols="USD,EUR").json()
    assert body["symbols"] == ["EUR"]


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"end": "2999-01-01"}, "future"),
        ({"start": "2026-03-01", "end": "2026-02-01"}, "before the end date"),
        ({"start": "1998-12-31"}, "1999-01-04"),
        ({"symbols": "EUR,GBP,INR,JPY,CHF,CAD"}, "at most 5"),
        ({"symbols": "USD"}, "at least one"),
        ({"start": "2000-01-01", "end": "2026-01-01"}, "monthly view"),
    ],
)
def test_validation_errors(client, params, message):
    r = get(client, **params)
    assert r.status_code == 400
    assert message in r.json()["error"]["message"]


def test_long_range_allowed_in_monthly_view(client):
    assert get(client, start="2000-01-01", end="2026-02-28", interval="monthly").status_code == 200


def test_market_only_currency_is_rejected_clearly(client):
    r = get(client, symbols="NGN")
    assert r.status_code == 400
    body = r.json()["error"]
    assert body["code"] == "invalid_currency"
    assert "ECB reference rates" in body["message"]


def test_invalid_interval(client):
    assert get(client, interval="weekly").status_code == 422
