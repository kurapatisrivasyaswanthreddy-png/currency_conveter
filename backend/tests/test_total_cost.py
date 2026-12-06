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
def test_country_without_any_source_has_no_invented_tax(client):
    # San Marino uses EUR but is not an EU member and has no verified stored rule.
    body = post(client, to_country="SM").json()
    assert body["tax"]["status"] == "unavailable"
    assert body["tax"]["tax_amount"] is None
    assert "no verified official tax rate for San Marino" in body["tax"]["reason"]
    assert body["total"]["includes_tax"] is False
    assert body["total"]["amount"] == body["conversion"]["converted_amount"]


def test_user_entered_rate_when_no_source(client):
    body = post(client, to_country="SM", manual_tax_rate="21").json()
    tax = body["tax"]
    # MOCK: 100 USD x 0.9 = 90.00 EUR; 21% = 18.90
    assert tax["status"] == "user_entered"
    assert tax["source_type"] == "user"
    assert tax["tax_amount"] == "18.90"
    assert "not been verified" in tax["reason"]
    assert tax["source"] is None
    assert body["total"]["amount"] == "108.90"
    assert body["total"]["includes_tax"] is True


# ------------------------------------------- stored official rules (non-EU)
def test_india_uses_official_gst_rule(client):
    body = post(client, to_country="IN").json()
    tax = body["tax"]
    # Rate 18% comes from app/data/tax_rules.json (official source); FX is MOCK:
    # 100 x 83.12345 = 8312.345 -> 8312.35 INR; 18% = 1496.223 -> 1496.22
    assert tax["status"] == "verified"
    assert tax["source_type"] == "official_rule"
    assert tax["tax_name"] == "GST"
    assert tax["rate"] == "18"
    assert tax["tax_amount"] == "1496.22"
    assert tax["coverage"] == "partial"
    assert "40%" in tax["coverage_note"]
    assert tax["effective_from"] == "2025-09-22"
    assert tax["verified_on"]
    assert "gstcouncil.gov.in" in tax["source"]["url"]
    assert body["total"] == {
        "amount": "9808.57",
        "currency": "INR",
        "includes_tax": True,
        "formula": "Total = C + T",
        "calculation": "8312.35 + 1496.22 = 9808.57",
    }


def test_manual_rate_is_ignored_when_official_rule_exists(client):
    tax = post(client, to_country="IN", manual_tax_rate="5").json()["tax"]
    assert tax["source_type"] == "official_rule"
    assert tax["rate"] == "18"


def test_rule_not_used_before_its_effective_date(client):
    # MOCK historical rate exists for INR; India's stored rule starts 2025-09-22.
    body = post(client, to_country="IN", date="2024-01-13").json()
    assert body["tax"]["status"] == "unavailable"
    assert "applies from 2025-09-22" in body["tax"]["reason"]
    assert body["total"]["includes_tax"] is False


def test_united_states_has_no_national_tax(client):
    # The mock rate source only has a USD base, so use US -> US (same currency, rate 1).
    r = client.post(URL, json={"amount": "100", "from_country": "US", "to_country": "US"})
    tax = r.json()["tax"]
    assert tax["status"] == "unavailable"
    assert "no national VAT" in tax["reason"]
    assert "trade.gov" in tax["source"]["url"]


def test_united_states_accepts_user_sales_tax_rate(client):
    r = client.post(
        URL, json={"amount": "100", "from_country": "US", "to_country": "US", "manual_tax_rate": "8.875"}
    )
    tax = r.json()["tax"]
    assert tax["status"] == "user_entered"
    assert tax["tax_amount"] == "8.88"  # 100 x 8.875% = 8.875 -> 8.88 (half up)
    assert r.json()["total"]["amount"] == "108.88"


def test_monaco_uses_french_rate_from_official_rule(client):
    body = post(client, to_country="MC").json()
    # MOCK FX: 100 USD x 0.9 = 90.00 EUR; stored rule 20% -> 18.00
    assert body["tax"]["status"] == "verified"
    assert body["tax"]["rate"] == "20"
    assert body["total"]["amount"] == "108.00"


def test_overseas_department_without_vat(client):
    tax = post(client, to_country="GF").json()["tax"]  # French Guiana, EUR
    assert tax["status"] == "unavailable"
    assert "provisionally not applicable" in tax["reason"]


def test_temporary_rate_not_used_after_valid_until():
    from datetime import date
    from decimal import Decimal

    from app.api.routes.total_cost import _from_rule
    from app.schemas.total_cost import CountryRef
    from app.services import tax_rules

    rule = tax_rules.get_rule("TH")
    assert rule.valid_until == date(2027, 9, 30)
    common = dict(country=CountryRef(code="TH", name="Thailand"), currency="THB",
                  rate_situation_date=None)
    inside = _from_rule(rule, Decimal("100.00"), "THB", date(2027, 1, 15), common)
    assert inside.status == "verified" and inside.tax_amount == Decimal("7.00")
    after = _from_rule(rule, Decimal("100.00"), "THB", date(2027, 10, 1), common)
    assert after.status == "unavailable"
    assert "only confirmed until 2027-09-30" in after.reason


def test_stale_rule_detection():
    from dataclasses import replace
    from datetime import date

    from app.services import tax_rules

    rule = tax_rules.get_rule("IN")
    old = replace(rule, verified_on=date(2020, 1, 1))
    assert tax_rules.is_stale(old, date(2026, 12, 6)) is True
    assert tax_rules.is_stale(replace(rule, verified_on=date(2026, 12, 1)), date(2026, 12, 6)) is False


def test_all_stored_rules_are_well_formed():
    from app.services import eu_vat, tax_rules

    for rule in tax_rules.all_rules():
        code = rule.country
        assert rule.source_url.startswith("http"), code
        assert not eu_vat.covers(code), f"{code} is EU: use the live TEDB source instead"
        if rule.kind == "standard":
            assert rule.rate is not None and 0 < rule.rate < 100, code
        else:
            assert rule.rate is None, code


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


# --------------------------------------------- market rates, no-conversion
def test_market_rate_without_verified_tax_estimates_nothing(client):
    body = post(client, to_country="NG").json()
    c = body["conversion"]
    # MOCK market rate: 100 USD x 1500.5 = 150050.00 NGN
    assert c["rate_kind"] == "market"
    assert c["converted_amount"] == "150050.00"
    assert "currency-api" in c["source"]["name"]
    assert any("does not publish" in n for n in c["notes"])
    # No verified official rule for Nigeria is stored: no third-party estimate is used.
    tax = body["tax"]
    assert tax["status"] == "unavailable"
    assert tax["tax_amount"] is None
    assert body["total"]["amount"] == "150050.00"
    assert body["total"]["includes_tax"] is False
    assert body["converted"] is True


def test_no_reference_rates_anywhere(client):
    body = client.get("/api/countries").json()
    assert {c["tax_source"] for c in body["countries"]} <= {"eu_tedb", "official_rule", "no_national_tax", None}
    assert not any("pwc" in s["url"].lower() for s in body["sources"])
    assert "tax_reference_count" not in body


def test_user_rate_when_no_verified_rule(client):
    tax = post(client, to_country="NG", manual_tax_rate="10").json()["tax"]
    assert tax["status"] == "user_entered"
    assert tax["tax_amount"] == "15005.00"
    assert "not been verified" in tax["reason"]


def test_no_exchange_rate_still_applies_destination_tax(client):
    # Türkiye (TRY) has no (MOCK) ECB or market rate, but an official 20% KDV rule.
    body = post(client, to_country="TR").json()
    assert body["converted"] is False
    assert body["conversion"]["to_currency"] == "USD"
    assert "was not converted" in body["conversion"]["notes"][0]
    assert body["tax"]["status"] == "verified"
    assert body["tax"]["tax_amount"] == "20.00"
    assert body["total"] == {
        "amount": "120.00", "currency": "USD", "includes_tax": True,
        "formula": "Total = C + T", "calculation": "100 + 20 = 120",
    }


def test_market_source_down_falls_back_to_no_conversion(make_client):
    from tests.conftest import MARKET_HOST

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == MARKET_HOST:
            raise httpx.ConnectError("simulated", request=request)
        return default_handler(request)

    body = post(make_client(handler), to_country="NG").json()
    assert body["converted"] is False
    assert body["total"]["amount"] == "100.00"  # not converted, no verified tax
    assert body["tax"]["status"] == "unavailable"


def test_market_rate_unavailable_for_old_date(client):
    r = post(client, to_country="NG", date="2020-01-02")
    assert r.status_code == 404
    assert "2024-03-02" in r.json()["error"]["message"]


def test_from_country_without_any_rate_is_rejected(client):
    r = post(client, from_country="GH", to_country="DE")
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
    by_code = {c["code"]: c for c in body["countries"]}
    assert by_code["DE"]["tax_source"] == "eu_tedb"
    assert by_code["IN"]["tax_source"] == "official_rule"
    assert by_code["US"]["tax_source"] == "no_national_tax"
    assert by_code["SM"]["tax_source"] is None
    assert by_code["ME"]["tax_source"] is None  # no verified official rule stored yet
    assert by_code["HK"]["tax_source"] == "no_national_tax"
    assert by_code["MC"]["tax_source"] == "official_rule"
    assert body["tax_verified_count"] == 27 + 36
    # NGN has no ECB rate but a (MOCK) market rate; USD stays on the ECB source.
    assert by_code["NG"]["rate_source"] == "market"
    assert by_code["NG"]["rate_available"] is True
    assert by_code["US"]["rate_source"] == "ecb"
    assert by_code["GH"]["rate_available"] is False


def test_minor_units_come_from_iso_list_for_all_currencies():
    from app.services.money import minor_units

    assert minor_units("VND") == (0, True)  # SIX ISO 4217: 0 decimals
    assert minor_units("KWD") == (3, True)
    assert minor_units("KES") == (2, True)
    assert minor_units("XYZ") == (2, False)  # unknown: assumed and flagged
