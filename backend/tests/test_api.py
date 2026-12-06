"""API tests. Outgoing calls go to a MOCK transport (see conftest.py), never the internet."""

from datetime import date, timedelta

import httpx

from tests.conftest import default_handler


# --------------------------------------------------------------------- health
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_health_with_upstream_check(client):
    r = client.get("/api/health", params={"check_upstream": "true"})
    assert r.json()["upstream"] == {"frankfurter": "ok"}


# ----------------------------------------------------------------- currencies
def test_currencies_list(client):
    r = client.get("/api/currencies")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 5
    codes = [c["code"] for c in body["currencies"]]
    assert codes == sorted(codes)
    jpy = next(c for c in body["currencies"] if c["code"] == "JPY")
    assert jpy["minor_units"] == 0
    assert body["source"]["url"] == "https://frankfurter.dev/"


def test_currency_list_is_cached(make_client):
    calls = {"currencies": 0}

    def counting(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/currencies"):
            calls["currencies"] += 1
        return default_handler(request)

    c = make_client(counting)
    c.get("/api/currencies")
    c.get("/api/currencies")
    c.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "1"})
    assert calls["currencies"] == 1


# ------------------------------------------------------------------ countries
def _country(body, code):
    return next(c for c in body["countries"] if c["code"] == code)


def test_countries_list(client):
    r = client.get("/api/countries")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] > 200  # ISO 3166 countries with an ISO 4217 currency
    assert _country(body, "IN")["rate_currency"] == "INR"
    assert _country(body, "US")["name"] == "United States"
    assert _country(body, "DE")["rate_currency"] == "EUR"
    assert any("SIX" in s["name"] for s in body["sources"])


def test_country_without_rate_source_is_flagged(client):
    # Mock ECB: EUR, GBP, INR, JPY, USD; mock market adds NGN, KES. Ghana (GHS) is in neither.
    ghana = _country(client.get("/api/countries").json(), "GH")
    assert ghana["rate_available"] is False
    assert ghana["rate_currency"] is None
    assert "GHS" in ghana["note"]


def test_country_with_two_currencies_uses_supported_one(client):
    # Bhutan uses BTN and INR (ISO 4217). Only INR is covered by the (mock) rate source.
    bhutan = _country(client.get("/api/countries").json(), "BT")
    assert {c["code"] for c in bhutan["currencies"]} == {"BTN", "INR"}
    assert bhutan["rate_currency"] == "INR"
    assert "BTN" in bhutan["note"]


# -------------------------------------------------------------- exchange rates
def test_exchange_rates(client):
    r = client.get("/api/exchange-rates", params={"base": "usd", "symbols": "EUR,GBP"})
    assert r.status_code == 200
    body = r.json()
    assert body["base"] == "USD"
    assert body["rate_date"] == "2026-01-02"
    assert {i["currency"]: i["rate"] for i in body["rates"]} == {"EUR": "0.9", "GBP": "0.8"}


def test_exchange_rates_unsupported_symbol(client):
    r = client.get("/api/exchange-rates", params={"base": "USD", "symbols": "EUR,ABC"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_currency"


# -------------------------------------------------------------------- convert
def test_convert_basic(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "100"})
    assert r.status_code == 200
    body = r.json()
    # Decimals are returned as strings to keep precision.
    assert body["rate"] == "0.9"
    assert body["converted_amount"] == "90.00"
    assert body["formula"] == "C = A × R"
    assert body["calculation"] == "100 × 0.9 = 90"
    assert body["rate_date"] == "2026-01-02"
    assert body["rounding"] == {"decimals": 2, "method": "ROUND_HALF_UP", "minor_units_verified": True}
    assert body["source"]["name"] == "Frankfurter"


def test_convert_decimal_precision(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "INR", "amount": "0.1"})
    body = r.json()
    assert body["converted_amount_unrounded"] == "8.312345"
    assert body["converted_amount"] == "8.31"


def test_convert_rounds_to_currency_minor_units(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "JPY", "amount": "3"})
    body = r.json()
    assert body["converted_amount_unrounded"] == "451.5"
    assert body["converted_amount"] == "452"


def test_convert_lowercase_codes_are_accepted(client):
    r = client.get("/api/convert", params={"from": " usd", "to": "eur", "amount": "1"})
    assert r.status_code == 200
    assert r.json()["from_currency"] == "USD"


def test_convert_same_currency(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "USD", "amount": "42.5"})
    body = r.json()
    assert r.status_code == 200
    assert body["rate"] == "1"
    assert body["converted_amount"] == "42.50"
    assert body["rate_date"] is None
    assert body["notes"]


def test_convert_historical_date_uses_published_date(client):
    r = client.get(
        "/api/convert",
        params={"from": "USD", "to": "EUR", "amount": "10", "date": "2024-01-13"},
    )
    body = r.json()
    assert r.status_code == 200
    assert body["requested_date"] == "2024-01-13"
    assert body["rate_date"] == "2024-01-12"
    assert any("closest earlier" in n for n in body["notes"])


# ------------------------------------------------------------ invalid inputs
def test_invalid_currency_format(client):
    r = client.get("/api/convert", params={"from": "US", "to": "EUR", "amount": "1"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_currency"


def test_unsupported_currency(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "XYZ", "amount": "1"})
    assert r.status_code == 400
    body = r.json()["error"]
    assert body["code"] == "invalid_currency"
    assert body["details"]["unsupported"] == ["XYZ"]


def test_negative_amount(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "-5"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_non_numeric_amount(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "abc"})
    assert r.status_code == 422


def test_too_many_decimal_places(client):
    r = client.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "1.123456789"})
    assert r.status_code == 422


def test_future_date(client):
    future = (date.today() + timedelta(days=5)).isoformat()
    r = client.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "1", "date": future})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_request"


def test_date_before_series_start(client):
    r = client.get(
        "/api/convert", params={"from": "USD", "to": "EUR", "amount": "1", "date": "1990-01-01"}
    )
    assert r.status_code == 400


# ------------------------------------------------------------- upstream errors
def test_upstream_timeout(make_client):
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout", request=request)

    r = make_client(timeout).get("/api/currencies")
    assert r.status_code == 504
    assert r.json()["error"]["code"] == "upstream_timeout"


def test_upstream_connection_error(make_client):
    def offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("simulated offline", request=request)

    r = make_client(offline).get("/api/currencies")
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "upstream_unavailable"


def test_upstream_server_error(make_client):
    def broken(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/currencies"):
            return default_handler(request)
        return httpx.Response(500, text="boom")

    r = make_client(broken).get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "1"})
    assert r.status_code == 502


def test_upstream_invalid_json(make_client):
    def garbage(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not json</html>")

    r = make_client(garbage).get("/api/currencies")
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "upstream_bad_response"


def test_upstream_negative_rate_is_rejected(make_client):
    def bad_rate(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/latest"):
            return httpx.Response(200, json={"base": "USD", "date": "2026-01-02", "rates": {"EUR": -1}})
        return default_handler(request)

    r = make_client(bad_rate).get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "1"})
    assert r.status_code == 502


def test_upstream_rate_not_found(client):
    # The mock only knows USD as a base; EUR base returns 404 like the real API does.
    r = client.get("/api/convert", params={"from": "EUR", "to": "USD", "amount": "1"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "rate_not_found"
