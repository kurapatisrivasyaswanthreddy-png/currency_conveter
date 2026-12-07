"""Phase 9: multi-country comparison.

Exchange rates are the MOCK rates from conftest.py (1 USD = 0.9 EUR = 0.8 GBP = 150.5 JPY,
market 1 USD = 1500.5 NGN); DE VAT 19% is the MOCK TEDB answer; GB 20% and JP 10% come from
the real seed file; tariff data is the MOCK UK/US tariff from tariff_mocks.py.
"""

from decimal import Decimal


def D(x) -> Decimal:
    return Decimal(str(x))


def _cmp(client, **body):
    return client.post("/api/compare", json=body)


def _rows(body):
    return {r["country"]["code"]: r for r in body["rows"]}


def test_compare_and_rank(client):
    r = _cmp(client, amount="1000", from_country="US", to_countries=["DE", "GB", "JP", "US"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source_currency"] == "USD"
    rows = _rows(body)
    # DE: 1000 × 0.9 = 900 EUR, VAT 19% = 171 → 1071 EUR; 1071 / 0.9 = 1190 USD
    assert D(rows["DE"]["total"]) == Decimal("1071.00") and D(rows["DE"]["total_in_source"]) == Decimal("1190.00")
    # GB: 800 GBP + 20% = 960 GBP; / 0.8 = 1200 USD
    assert D(rows["GB"]["total"]) == Decimal("960.00") and D(rows["GB"]["total_in_source"]) == Decimal("1200.00")
    # JP: 150500 JPY + 10% = 165550 JPY; / 150.5 = 1100 USD
    assert D(rows["JP"]["total"]) == Decimal("165550") and D(rows["JP"]["total_in_source"]) == Decimal("1100.00")
    # US: no national VAT/GST
    assert rows["US"]["tax_status"] == "no_national_tax"
    assert D(rows["US"]["total_in_source"]) == Decimal("1000.00")
    assert [rows[c]["rank"] for c in ("US", "JP", "DE", "GB")] == [1, 2, 3, 4]
    assert body["ranked"] == 4
    assert all(row["complete"] for row in body["rows"])


def test_compare_with_import_duty(client):
    body = _cmp(client, amount="1000", from_country="US", to_countries=["GB", "US"],
                hs_codes={"GB": "6109100010", "US": "6109100004"}).json()
    rows = _rows(body)
    gb = rows["GB"]
    # V = 800 GBP, D = 12% = 96, IV = (800 + 96) × 20% = 179.20 → 1075.20 GBP = 1344 USD
    assert gb["duty_status"] == "calculated" and D(gb["duty_amount"]) == Decimal("96.00")
    assert gb["tax_status"] == "replaced_by_import_vat" and D(gb["import_vat_amount"]) == Decimal("179.20")
    assert D(gb["total"]) == Decimal("1075.20") and D(gb["total_in_source"]) == Decimal("1344.00")
    us = rows["US"]
    assert D(us["duty_amount"]) == Decimal("165.00") and D(us["total"]) == Decimal("1165.00")
    assert (us["rank"], gb["rank"]) == (1, 2)


def test_specific_duty_is_not_ranked(client):
    body = _cmp(client, amount="1000", from_country="US", to_countries=["GB", "DE"],
                hs_codes={"GB": "1701999000"}).json()
    gb = _rows(body)["GB"]
    assert gb["duty_status"] == "not_calculated"
    assert gb["total"] is None and gb["rank"] is None and gb["complete"] is False
    assert gb["duty_expression"] == "£35.00 / 100 kg"
    assert _rows(body)["DE"]["rank"] == 1


def test_destination_without_verified_tax_not_ranked(client):
    body = _cmp(client, amount="10", from_country="US", to_countries=["NG", "DE"]).json()
    ng = _rows(body)["NG"]
    assert ng["tax_status"] == "unavailable" and ng["rank"] is None and ng["issues"]
    assert ng["rate_kind"] == "market"
    assert body["ranked"] == 1
    assert any("market" in n for n in body["notes"])


def test_hs_code_for_unconnected_tariff(client):
    body = _cmp(client, amount="10", from_country="US", to_countries=["DE", "JP"], hs_codes={"DE": "6109100010"}).json()
    de = _rows(body)["DE"]
    assert de["duty_status"] == "unavailable" and de["complete"] is False and de["rank"] is None


def test_validation(client):
    assert _cmp(client, amount="10", from_country="US", to_countries=["DE"]).status_code == 422
    assert _cmp(client, amount="10", from_country="US", to_countries=["DE", "de"]).status_code == 422
    assert _cmp(client, amount="10", from_country="US", to_countries=["DE", "JP"],
                hs_codes={"GB": "6109100010"}).status_code == 400
    assert _cmp(client, amount="10", from_country="US", to_countries=["DE", "XX"]).status_code == 400
