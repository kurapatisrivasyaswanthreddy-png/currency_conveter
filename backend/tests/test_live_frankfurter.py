"""Integration tests against the REAL Frankfurter API.

Skipped by default (they need internet). Run them with:
    Windows PowerShell:  $env:GLOBETAX_LIVE_TESTS="1"; pytest -m live
    Ubuntu bash:         GLOBETAX_LIVE_TESTS=1 pytest -m live
"""

import os
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.environ.get("GLOBETAX_LIVE_TESTS") != "1", reason="set GLOBETAX_LIVE_TESTS=1"
    ),
]


@pytest.fixture(scope="module")
def live_client():
    with TestClient(create_app()) as c:
        yield c


def test_live_currencies(live_client):
    r = live_client.get("/api/currencies")
    assert r.status_code == 200
    codes = {c["code"] for c in r.json()["currencies"]}
    assert {"USD", "EUR", "INR"} <= codes


def test_live_convert(live_client):
    r = live_client.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "100"})
    assert r.status_code == 200
    body = r.json()
    assert Decimal(body["rate"]) > 0
    assert body["rate_date"]


def test_live_historical(live_client):
    # 2024-01-13 was a Saturday; the ECB published nothing that day.
    r = live_client.get(
        "/api/convert",
        params={"from": "USD", "to": "EUR", "amount": "1", "date": "2024-01-13"},
    )
    assert r.status_code == 200
    assert r.json()["rate_date"] == "2024-01-12"


def test_live_total_cost_with_eu_vat(live_client):
    r = live_client.post(
        "/api/total-cost/calculate",
        json={"amount": "100", "from_country": "US", "to_country": "FR"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["tax"]["status"] == "verified"
    assert Decimal(body["tax"]["rate"]) > 0
    total = Decimal(body["total"]["amount"])
    assert total == Decimal(body["conversion"]["converted_amount"]) + Decimal(body["tax"]["tax_amount"])


def test_live_invalid_currency(live_client):
    r = live_client.get("/api/convert", params={"from": "USD", "to": "ZZZ", "amount": "1"})
    assert r.status_code == 400


def test_live_market_rate_without_estimated_tax(live_client):
    """Nigeria: NGN comes from the market-rate fallback; no verified VAT rule, so none is estimated."""
    r = live_client.post(
        "/api/total-cost/calculate", json={"amount": "100", "from_country": "US", "to_country": "NG"}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["converted"] is True
    assert body["conversion"]["rate_kind"] == "market"
    assert body["tax"]["status"] == "unavailable"
    assert body["total"]["amount"] == body["conversion"]["converted_amount"]


def test_live_database_endpoints(live_client):
    status = live_client.get("/api/database/status").json()
    assert status["schema_revision"] == "0002"
    assert status["counts"]["countries"] == 246
    rules = live_client.get("/api/tax-rules", params={"country": "IN"}).json()
    assert rules["rules"][0]["rate"] == "18"


def test_live_countries_coverage(live_client):
    body = live_client.get("/api/countries").json()
    assert body["available_count"] > 200
    assert body["market_rate_count"] > 50


def test_live_historical_rates(live_client):
    r = live_client.get(
        "/api/historical-rates",
        params={"base": "USD", "symbols": "EUR,INR", "start": "2025-01-01", "end": "2025-12-31", "interval": "monthly"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["points"]) == 13  # Dec 2024 (snapped start) + 12 month-ends
    for s in body["stats"]:
        assert Decimal(s["low"]) <= Decimal(s["average"]) <= Decimal(s["high"])

def test_live_vat_calculator_eu(live_client):
    # Phase 4: real TEDB rates for Germany, then take the standard-rate VAT out of 119 EUR.
    rates = live_client.get("/api/vat/rates/DE").json()
    assert rates["status"] == "verified" and rates["source_type"] == "live_api"
    std = rates["standard_rate"]
    body = live_client.post("/api/vat/calculate", json={"country": "DE", "amount": "119", "mode": "remove"}).json()
    assert body["rate"] == std
    assert body["status"] == "verified"
    from decimal import Decimal

    assert Decimal(body["net"]) + Decimal(body["tax"]) == Decimal("119")
