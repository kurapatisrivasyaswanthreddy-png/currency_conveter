"""Phase 8: data freshness and source monitoring.

Sources here are the MOCK services from conftest.py / tariff_mocks.py (their data dates,
e.g. 2026-01-02, are made up). The tax-rule freshness comes from the real seed file.
"""

from datetime import date, timedelta

import httpx

from tests.conftest import MARKET_HOST, default_handler


def _source(body, sid):
    return next(s for s in body["sources"] if s["id"] == sid)


def test_sources_start_unused(client):
    body = client.get("/api/system/sources").json()
    assert {s["id"] for s in body["sources"]} == {"ecb", "market", "tedb", "uk_tariff", "us_hts"}
    assert all(s["status"] == "not_used_yet" and s["requests"] == 0 for s in body["sources"])


def test_real_requests_are_recorded(client):
    assert client.get("/api/convert", params={"from": "USD", "to": "EUR", "amount": "1"}).status_code == 200
    ecb = _source(client.get("/api/system/sources").json(), "ecb")
    assert ecb["status"] == "ok"
    assert ecb["requests"] >= 1 and ecb["errors"] == 0
    assert ecb["last_success_at"] is not None and ecb["last_latency_ms"] is not None


def test_not_found_is_not_an_error(client):
    # A 404 from the UK tariff ("no such code") is a valid answer from a healthy service.
    assert client.get("/api/tariff/GB/6109100099").status_code == 404
    uk = _source(client.get("/api/system/sources").json(), "uk_tariff")
    assert uk["status"] == "ok" and uk["errors"] == 0 and uk["last_status"] == 404


def test_server_errors_are_recorded(make_client):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == MARKET_HOST:
            return httpx.Response(503, text="down")
        return default_handler(request)

    c = make_client(handler)
    c.post("/api/system/check")
    market = _source(c.get("/api/system/sources").json(), "market")
    assert market["status"] == "error"
    assert market["errors"] >= 1 and market["last_error"] == "HTTP 503"


def test_connection_failures_are_recorded(make_client):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == MARKET_HOST:
            raise httpx.ConnectError("refused")
        return default_handler(request)

    c = make_client(handler)
    body = c.post("/api/system/check").json()
    market = next(r for r in body["results"] if r["id"] == "market")
    assert market["ok"] is False and market["error"]
    assert body["all_ok"] is False
    assert _source(c.get("/api/system/sources").json(), "market")["last_error"].startswith("No response")


def test_check_probes_every_source(client):
    r = client.post("/api/system/check")
    assert r.status_code == 200
    body = r.json()
    assert body["all_ok"] is True
    results = {x["id"]: x for x in body["results"]}
    assert set(results) == {"ecb", "market", "tedb", "uk_tariff", "us_hts"}
    # MOCK data dates: ECB 2026-01-02, market 2026-01-02.
    assert results["ecb"]["data_date"] == "2026-01-02"
    expected_age = (date.today() - date(2026, 1, 2)).days
    assert results["ecb"]["age_days"] == expected_age
    assert results["ecb"]["freshness"] == ("current" if expected_age <= 4 else "older_than_expected")
    assert results["market"]["data_date"] == "2026-01-02"
    assert results["tedb"]["data_date"] is None and results["tedb"]["freshness"] is None
    assert "2 codes" in results["uk_tariff"]["detail"]  # heading 6109 has 2 declarable codes in the mock


def test_tax_rule_freshness_from_seed(client):
    t = client.get("/api/system/sources").json()["tax_rules"]
    assert t["review_after_days"] == 180
    assert t["rules"] >= 40 and t["countries"] >= 39
    assert t["oldest_verified_on"] <= t["newest_verified_on"]
    today = date.today()
    for row in t["stale"]:
        assert date.fromisoformat(row["review_due_on"]) < today
        assert row["source_url"].startswith("http")
    assert t["stale_count"] == len(t["stale"])
    for row in t["due_within_30_days"]:
        due = date.fromisoformat(row["review_due_on"])
        assert today <= due + timedelta(days=1) and (due - today).days <= 30
    assert "TEDB" in t["eu_note"]
