"""Phase 5: HS codes and import duty.

All tariff data here comes from the MOCK UK / US responses in tests/tariff_mocks.py
(clearly fake numbers chosen for easy arithmetic). Live checks are in test_live_tariffs.py.
"""

from datetime import date, timedelta
from decimal import Decimal

from app.services.tariffs.common import ad_valorem


def D(x) -> Decimal:
    return Decimal(str(x))


def _calc(client, **body):
    return client.post("/api/import-duty/calculate", json=body)


# ---------- parsing ----------

def test_ad_valorem_parses_only_plain_percentages():
    assert ad_valorem("12.00 %") == Decimal("12.00")
    assert ad_valorem("Free") == Decimal("0")
    assert ad_valorem("16.5%") == Decimal("16.5")
    assert ad_valorem("£35.00 / 100 kg") is None
    assert ad_valorem("2.5% + 10¢/kg") is None


# ---------- search ----------

def test_search_uk_by_code_prefix(client):
    r = client.get("/api/tariff/search", params={"destination": "GB", "q": "610910"})
    assert r.status_code == 200
    codes = [h["code"] for h in r.json()["results"]]
    assert codes == ["6109100010"]  # 6109100000 is not declarable, 6109900000 is outside the prefix


def test_search_uk_by_words(client):
    r = client.get("/api/tariff/search", params={"destination": "GB", "q": "t-shirt"})
    assert [h["code"] for h in r.json()["results"]] == ["6109100010"]


def test_search_us_by_code(client):
    r = client.get("/api/tariff/search", params={"destination": "US", "q": "6109.10"})
    assert r.status_code == 200
    assert [h["code"] for h in r.json()["results"]] == ["61091000", "6109100004"]


def test_search_unsupported_destination(client):
    r = client.get("/api/tariff/search", params={"destination": "DE", "q": "6109"})
    assert r.status_code == 400


# ---------- tariff line ----------

def test_tariff_line_marks_measures_for_origin(client):
    r = client.get("/api/tariff/GB/6109100010", params={"origin": "CN"})
    assert r.status_code == 200
    body = r.json()
    assert body["description"] == "T-shirts, singlets and other vests > T-shirts"
    kinds = {(m["kind"], m["area"]): m for m in body["measures"]}
    assert kinds[("third_country", "All countries (ERGA OMNES)")]["applies_to_origin"] is True
    assert kinds[("third_country", "Channel Islands")]["applies_to_origin"] is False
    assert kinds[("additional", "China")]["applies_to_origin"] is True
    assert kinds[("additional", "China")]["rate"] is None
    assert body["page_url"].endswith("/commodities/6109100010")


def test_tariff_line_unknown_code_404(client):
    assert client.get("/api/tariff/GB/6109100099").status_code == 404


def test_tariff_line_short_code_404(client):
    assert client.get("/api/tariff/GB/6109").status_code == 404


# ---------- calculation: United Kingdom ----------

def test_uk_duty_and_import_vat(client):
    r = _calc(client, destination="GB", origin="CN", hs_code="6109100010", customs_value="1000")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["status"] == "calculated"
    assert b["currency"] == "GBP"
    assert D(b["duty_rate"]) == Decimal("12.00")
    assert D(b["duty_amount"]) == Decimal("120.00")
    assert D(b["import_vat"]["rate"]) == Decimal("20.00")  # not the 0% additional-code VAT measure
    assert D(b["import_vat"]["base"]) == Decimal("1120.00")
    assert D(b["import_vat"]["amount"]) == Decimal("224.00")
    assert D(b["total_taxes"]) == Decimal("344.00")
    assert D(b["landed_value"]) == Decimal("1344.00")
    assert any("Additional duties" in n for n in b["notes"])


def test_uk_preference_noted_but_not_applied_without_claim(client):
    b = _calc(client, destination="GB", origin="DE", hs_code="6109100010", customs_value="1000").json()
    assert D(b["duty_amount"]) == Decimal("120.00")
    assert any("preferential rate of 0.00 %" in n for n in b["notes"])


def test_uk_preference_claimed(client):
    b = _calc(client, destination="GB", origin="DE", hs_code="6109100010", customs_value="1000",
              claim_preference=True).json()
    assert D(b["duty_amount"]) == Decimal("0.00")
    assert D(b["import_vat"]["amount"]) == Decimal("200.00")
    assert D(b["landed_value"]) == Decimal("1200.00")


def test_uk_preference_claim_without_published_preference(client):
    b = _calc(client, destination="GB", origin="CN", hs_code="6109100010", customs_value="1000",
              claim_preference=True).json()
    assert D(b["duty_amount"]) == Decimal("120.00")
    assert any("No preferential rate" in n for n in b["notes"])


def test_uk_most_specific_third_country_measure(client):
    b = _calc(client, destination="GB", origin="JE", hs_code="6109100010", customs_value="1000").json()
    assert b["duty_measure"]["area"] == "Channel Islands"
    assert D(b["duty_amount"]) == Decimal("0.00")


def test_uk_specific_duty_is_not_calculated(client):
    r = _calc(client, destination="GB", origin="CN", hs_code="1701999000", customs_value="1000")
    assert r.status_code == 200
    b = r.json()
    assert b["status"] == "not_calculated"
    assert b["duty_amount"] is None and b["landed_value"] is None and b["import_vat"] is None
    assert b["duty_measure"]["expression"] == "£35.00 / 100 kg"
    assert "not a plain percentage" in b["notes"][0]


def test_uk_value_in_other_currency_converted(client):
    # MOCK rate: 1 USD = 0.8 GBP.
    b = _calc(client, destination="GB", origin="CN", hs_code="6109100010", customs_value="1000",
              value_currency="USD").json()
    assert D(b["customs_value"]) == Decimal("800.00")
    assert D(b["duty_amount"]) == Decimal("96.00")
    assert D(b["import_vat"]["amount"]) == Decimal("179.20")
    assert b["conversion"] is not None


def test_uk_unknown_code(client):
    assert _calc(client, destination="GB", origin="CN", hs_code="6109100099", customs_value="10").status_code == 404


# ---------- calculation: United States ----------

def test_us_general_rate_from_8_digit_line(client):
    r = _calc(client, destination="US", origin="CN", hs_code="6109100004", customs_value="1000")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["currency"] == "USD"
    assert D(b["duty_rate"]) == Decimal("16.5")
    assert D(b["duty_amount"]) == Decimal("165.00")
    assert b["import_vat"] is None
    assert D(b["landed_value"]) == Decimal("1165.00")
    assert any("no national VAT" in n for n in b["notes"])
    assert any("Chapter 99" in n for n in b["notes"])
    kinds = [m["kind"] for m in b["tariff"]["measures"]]
    assert kinds == ["general", "special", "other"]


def test_us_past_date_rejected(client):
    past = (date.today() - timedelta(days=30)).isoformat()
    r = _calc(client, destination="US", origin="CN", hs_code="6109100004", customs_value="10", date=past)
    assert r.status_code == 400


# ---------- other destinations and validation ----------

def test_unsupported_destination_without_rate_rejected(client):
    r = _calc(client, destination="DE", origin="CN", hs_code="6109100010", customs_value="1000")
    assert r.status_code == 400
    assert "No official tariff" in r.json()["error"]["message"]


def test_unsupported_destination_with_own_rate(client):
    b = _calc(client, destination="DE", origin="CN", customs_value="1000", manual_duty_rate="5").json()
    assert b["status"] == "user_entered"
    assert b["currency"] == "EUR"
    assert D(b["duty_amount"]) == Decimal("50.00")
    assert b["tariff"] is None
    assert any("not calculated" in n for n in b["notes"])


def test_future_date_rejected(client):
    future = (date.today() + timedelta(days=5)).isoformat()
    r = _calc(client, destination="GB", origin="CN", hs_code="6109100010", customs_value="10", date=future)
    assert r.status_code == 400


def test_missing_code_rejected(client):
    assert _calc(client, destination="GB", origin="CN", customs_value="10").status_code == 400


def test_negative_value_rejected(client):
    r = _calc(client, destination="GB", origin="CN", hs_code="6109100010", customs_value="-1")
    assert r.status_code == 422
