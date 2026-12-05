"""Tests for POST /api/total-cost/calculate and the VAT engine.

All exchange rates and VAT rates here are MOCK values (see conftest.py).
"""

from decimal import Decimal

import httpx
import pytest

from app.services.eu_vat import parse_response
from app.tax_engine.vat import calculate_vat
from tests.conftest import MOCK_TEDB_RESULTS, TEDB_HOST, default_handler, tedb_xml

URL = "/api/total-cost/calculate"


def post(client, **body):
    payload = {"amount": "100", "from_country": "US", "to_country": "DE", **body}
    return client.post(URL, json=payload)


# ------------------------------------------------------------- tax engine unit
def test_vat_math_adds_up():
    r = calculate_vat(Decimal("90.00"), Decimal("19"), "EUR")
    assert r.tax_amount == Decimal("17.10")
    assert r.total == Decimal("107.10")


def test_vat_rounds_half_up_to_currency():
    r = calculate_vat(Decimal("0.05"), Decimal("10"), "EUR")  # 0.005 -> 0.01
    assert r.tax_amount == Decimal("0.01")
    r = calculate_vat(Decimal("1505"), Decimal("10"), "JPY")  # 150.5 -> 151
    assert r.tax_amount == Decimal("151")


def test_vat_rejects_invalid_rate():
    with pytest.raises(ValueError):
        calculate_vat(Decimal("10"), Decimal("101"), "EUR")


def test_parse_ignores_import_and_regional_entries():
    rates = parse_response(tedb_xml(MOCK_TEDB_RESULTS["ES"]), "ES", __import__("datetime").date(2026, 12, 6))
    assert rates.standard_rate == Decimal("21.0")
    assert rates.special_regimes == ["Canary Islands: 7%"]


# ---------------------------------------------------------- verified EU VAT
def test_total_with_verified_eu_vat(client):
    r = post(client)
    assert r.status_code == 200, r.text
    body = r.json()
    # MOCK: 100 USD x 0.9 = 90.00 EUR; 19% VAT = 17.10; total 107.10
    assert body["conversion"]["converted_amount"] == "90.00"
    tax = body["tax"]
    assert tax["status"] == "verified"
    assert tax["rate"] == "19.0"
    assert tax["tax_amount"] == "17.10"
    assert tax["calculation"] == "90 × 19 / 100 = 17.1"
    assert tax["rate_record_date"] == "2026-07-01"
    assert tax["reduced_rates"] == ["7.0"]
    assert "Import" in tax["special_regimes"][0]
    assert "TEDB" in tax["source"]["name"]
    total = body["total"]
    assert total == {
        "amount": "107.10",
        "currency": "EUR",
        "includes_tax": True,
        "formula": "Total = C + T",
        "calculation": "90 + 17.1 = 107.1",
    }
    assert body["to_country"] == {"code": "DE", "name": "Germany"}
    assert body["assumptions"]


def test_spain_uses_mainland_rate(client):
    assert post(client, to_country="ES").json()["tax"]["rate"] == "21.0"


def test_greece_is_requested_as_el(client):
    tax = post(client, to_country="GR").json()["tax"]
    assert tax["status"] == "verified"
    assert tax["rate"] == "24.0"


def test_conflicting_standard_rates_are_not_guessed(client):
    body = post(client, to_country="AT").json()
    assert body["tax"]["status"] == "unavailable"
    assert "several different" in body["tax"]["reason"]
    assert body["total"]["includes_tax"] is False


def test_manual_rate_is_ignored_when_verified_rate_exists(client):
    tax = post(client, manual_tax_rate="5").json()["tax"]
    assert tax["status"] == "verified"
    assert tax["rate"] == "19.0"


# --------------------------------------------------------- no verified source
def test_non_eu_country_has_no_invented_tax(client):
    body = post(client, to_country="IN").json()
    assert body["tax"]["status"] == "unavailable"
    assert body["tax"]["tax_amount"] is None
    assert "no verified tax-rate source for India" in body["tax"]["reason"]
    assert body["total"]["includes_tax"] is False
    assert body["total"]["amount"] == body["conversion"]["converted_amount"]


def test_user_entered_rate_for_non_eu_country(client):
    body = post(client, to_country="IN", manual_tax_rate="18").json()
    tax = body["tax"]
    # MOCK: 100 x 83.12345 = 8312.345 -> 8312.35 INR; 18% = 1496.223 -> 1496.22
    assert tax["status"] == "user_entered"
    assert tax["tax_amount"] == "1496.22"
    assert "not been verified" in tax["reason"]
    assert tax["source"] is None
    assert body["total"]["amount"] == "9808.57"
    assert body["total"]["includes_tax"] is True


# ------------------------------------------------------------- failure paths
def test_vat_service_timeout_keeps_conversion(make_client):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == TEDB_HOST:
            raise httpx.ReadTimeout("simulated", request=request)
        return default_handler(request)

    r = post(make_client(handler))
    assert r.status_code == 200
    body = r.json()
    assert body["conversion"]["converted_amount"] == "90.00"
    assert body["tax"]["status"] == "unavailable"
    assert "did not respond" in body["tax"]["reason"]


def test_vat_service_down_with_manual_fallback(make_client):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == TEDB_HOST:
            raise httpx.ConnectError("simulated", request=request)
        return default_handler(request)

    tax = post(make_client(handler), manual_tax_rate="19").json()["tax"]
    assert tax["status"] == "user_entered"
    assert "Could not reach" in tax["reason"]


def test_unknown_country(client):
    r = post(client, to_country="QQ")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_request"


def test_country_without_exchange_rate(client):
    r = post(client, to_country="NG")  # NGN not in the mock rate source
    assert r.status_code == 400
    assert "No exchange-rate source" in r.json()["error"]["message"]


@pytest.mark.parametrize(
    "bad",
    [{"amount": "-1"}, {"amount": "abc"}, {"manual_tax_rate": "150"}, {"from_country": "USA"}],
)
def test_request_validation(client, bad):
    r = post(client, **bad)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_countries_report_tax_coverage(client):
    body = client.get("/api/countries").json()
    de = next(c for c in body["countries"] if c["code"] == "DE")
    india = next(c for c in body["countries"] if c["code"] == "IN")
    assert de["tax_source"] == "eu_tedb"
    assert india["tax_source"] is None
    assert body["tax_verified_count"] == 27
