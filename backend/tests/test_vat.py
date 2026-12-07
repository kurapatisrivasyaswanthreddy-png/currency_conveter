"""Phase 4: VAT/GST calculator.

EU rates in these tests come from the MOCK TEDB responses in conftest.py (DE 19% / 7%).
Non-EU rates come from the real seed file (official sources), e.g. Switzerland 8.1%.
"""

from datetime import date, timedelta
from decimal import Decimal

from app.tax_engine.vat import calculate_vat, extract_vat


def _calc(client, **body):
    return client.post("/api/vat/calculate", json=body)


# ---------- pure arithmetic ----------

def test_extract_vat_net_plus_tax_equals_gross():
    r = extract_vat(Decimal("100"), Decimal("8.1"), "CHF")
    # 100 × 8.1 / 108.1 = 7.4930619796...
    assert str(r.tax_unrounded).startswith("7.49306197")
    assert r.tax_amount == Decimal("7.49")
    assert r.net == Decimal("92.51")
    assert r.net + r.tax_amount == r.gross


def test_extract_vat_zero_decimal_currency():
    r = extract_vat(Decimal("1100"), Decimal("10"), "JPY")
    assert (r.tax_amount, r.net) == (Decimal("100"), Decimal("1000"))


def test_add_then_remove_round_trips():
    added = calculate_vat(Decimal("250.00"), Decimal("19"), "EUR")
    removed = extract_vat(added.total, Decimal("19"), "EUR")
    assert removed.net == Decimal("250.00")
    assert removed.tax_amount == added.tax_amount


# ---------- rates endpoint ----------

def test_rates_eu_live(client):
    body = client.get("/api/vat/rates/DE").json()
    assert body["status"] == "verified"
    assert body["source_type"] == "live_api"
    assert [(o["rate"], o["kind"]) for o in body["options"]] == [("19.0", "standard"), ("7.0", "other")]
    assert body["default_currency"] == "EUR"


def test_rates_official_rule_with_other_rates(client):
    body = client.get("/api/vat/rates/CH").json()
    assert body["status"] == "verified"
    assert body["source_type"] == "official_rule"
    assert body["standard_rate"] == "8.1"
    assert [o["rate"] for o in body["options"]] == ["8.1", "2.6", "3.8"]
    assert body["source"]["url"].startswith("https://www.estv.admin.ch/")


def test_rates_no_national_tax_and_unavailable(client):
    us = client.get("/api/vat/rates/US").json()
    assert us["status"] == "no_national_tax"
    assert us["options"] == []
    ng = client.get("/api/vat/rates/NG").json()
    assert ng["status"] == "unavailable"
    assert ng["standard_rate"] is None
    assert "does not estimate" in ng["reason"]


def test_rates_unknown_country_and_future_date(client):
    assert client.get("/api/vat/rates/XX").status_code == 404
    future = (date.today() + timedelta(days=5)).isoformat()
    assert client.get(f"/api/vat/rates/CH?date={future}").status_code == 400


# ---------- calculate ----------

def test_add_standard_eu(client):
    body = _calc(client, country="DE", amount="100", mode="add").json()
    assert body["status"] == "verified"
    assert (body["net"], body["tax"], body["gross"]) == ("100", "19.00", "119.00")
    assert body["steps"][1]["formula"] == "T = N × v / 100"


def test_remove_standard_official_rule(client):
    body = _calc(client, country="CH", amount="100", mode="remove").json()
    assert body["currency"] == "CHF"
    assert (body["net"], body["tax"], body["gross"]) == ("92.51", "7.49", "100")
    assert body["tax_unrounded"].startswith("7.49306197")
    assert body["net_unrounded"].startswith("92.50693802")
    assert "T = G × v / (100 + v)" in [s["formula"] for s in body["steps"]]


def test_other_official_rate(client):
    body = _calc(client, country="CH", amount="200", rate_choice="other", rate="2.6").json()
    assert body["status"] == "verified"
    assert body["rate_label"].startswith("Reduced rate")
    assert (body["tax"], body["gross"]) == ("5.20", "205.20")


def test_other_rate_must_be_official(client):
    r = _calc(client, country="DE", amount="100", rate_choice="other", rate="5")
    assert r.status_code == 400
    assert "not one of the official rates" in r.json()["error"]["message"]


def test_no_verified_rate_means_no_tax(client):
    r = _calc(client, country="NG", amount="100")
    assert r.status_code == 400
    assert "no tax is calculated" in r.json()["error"]["message"]


def test_own_rate_is_refused(client):
    # Only the country's official rates: "custom" no longer exists, for any country.
    for country in ("NG", "CH"):
        r = _calc(client, country=country, amount="100", rate_choice="custom", rate="7.5")
        assert r.status_code == 422


def test_currency_must_belong_to_country(client):
    r = _calc(client, country="CH", amount="100", currency="EUR")
    assert r.status_code == 400
    ok = _calc(client, country="PA", amount="100", currency="USD").json()
    assert ok["currency"] == "USD"
    assert (ok["tax"], ok["gross"]) == ("7.00", "107.00")


def test_zero_decimal_currency_rounding(client):
    body = _calc(client, country="JP", amount="1001").json()
    assert (body["tax"], body["gross"], body["minor_units"]) == ("100", "1101", 0)
    assert "rounded to 0 decimal places" in body["steps"][1]["calculation"]


def test_other_rate_needs_value(client):
    assert _calc(client, country="CH", amount="100", rate_choice="other").status_code == 400

# ---------- source and destination country (MOCK exchange rates from conftest.py) ----------

def test_cross_border_converts_then_applies_destination_tax(client):
    # MOCK: 1 USD = 0.9 EUR. 100 USD -> 90.00 EUR; German VAT 19% (MOCK TEDB) -> 17.10.
    body = _calc(client, from_country="US", to_country="DE", amount="100").json()
    assert body["cross_border"] is True
    assert (body["from_country"]["code"], body["to_country"]["code"]) == ("US", "DE")
    assert (body["amount_currency"], body["currency"]) == ("USD", "EUR")
    assert body["conversion"]["rate"] == "0.9"
    assert (body["net"], body["tax"], body["gross"]) == ("90.00", "17.10", "107.10")
    assert body["steps"][0]["formula"] == "C = A × R"
    assert body["origin"]["status"] == "not_verified"  # US: no verified rule on exports


def test_cross_border_remove_mode(client):
    body = _calc(client, from_country="US", to_country="DE", amount="119", mode="remove").json()
    # 119 USD -> 107.10 EUR gross; T = 107.10 × 19 / 119 = 17.10; N = 90.00
    assert (body["gross"], body["tax"], body["net"]) == ("107.10", "17.10", "90.00")


def test_origin_export_zero_rated_only_when_official_source_says_so(client):
    # UAE's official source lists a 0% rate for exports; amount typed in EUR, so no conversion.
    body = _calc(client, from_country="AE", to_country="DE", amount="100", amount_currency="EUR").json()
    assert body["conversion"] is None
    assert body["origin"]["status"] == "export_zero_rated"
    assert "exports" in body["origin"]["summary"]
    assert body["tax"] == "19.00"


def test_domestic_when_source_equals_destination(client):
    body = _calc(client, from_country="CH", to_country="CH", amount="100").json()
    assert body["cross_border"] is False
    assert body["origin"]["status"] == "domestic"
    assert body["conversion"] is None


def test_cross_border_market_rate(client):
    # MOCK market rate: 1 USD = 1500.5 NGN; MOCK TEDB not involved. Kenya has an official 16% rule,
    # KES market rate is MOCK 130.25: 100 USD -> 13025.00 KES, VAT 16% = 2084.00.
    body = _calc(client, from_country="US", to_country="KE", amount="100").json()
    assert body["currency"] == "KES"
    assert body["conversion"]["rate_kind"] == "market"
    assert (body["net"], body["tax"], body["gross"]) == ("13025.00", "2084.00", "15109.00")
    assert body["status"] == "verified"


def test_amount_currency_must_belong_to_either_country(client):
    r = _calc(client, from_country="US", to_country="DE", amount="100", amount_currency="JPY")
    assert r.status_code == 400
    assert _calc(client, from_country="XX", to_country="DE", amount="100").status_code == 400
