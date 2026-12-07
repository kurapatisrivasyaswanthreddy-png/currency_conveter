"""Integration tests against the REAL UK Trade Tariff and USITC HTS services (Phase 5).

Skipped by default (they need internet). Run them with:
    Windows PowerShell:  $env:GLOBETAX_LIVE_TESTS="1"; python -m pytest -m live
    Ubuntu bash:         GLOBETAX_LIVE_TESTS=1 python -m pytest -m live

Rates change, so these check structure and arithmetic consistency, not fixed numbers.
"""

import os
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("GLOBETAX_LIVE_TESTS") != "1", reason="set GLOBETAX_LIVE_TESTS=1"),
]


@pytest.fixture(scope="module")
def live_client():
    with TestClient(create_app()) as c:
        yield c


def test_live_uk_search_and_calculate(live_client):
    r = live_client.get("/api/tariff/search", params={"destination": "GB", "q": "6109"})
    assert r.status_code == 200
    codes = [h["code"] for h in r.json()["results"]]
    assert codes and all(len(c) == 10 and c.startswith("6109") for c in codes)

    b = live_client.post("/api/import-duty/calculate", json={
        "destination": "GB", "origin": "CN", "hs_code": codes[0], "customs_value": "1000"}).json()
    assert b["status"] in ("calculated", "not_calculated")
    if b["status"] == "calculated":
        value, duty = Decimal(b["customs_value"]), Decimal(b["duty_amount"])
        assert duty == (value * Decimal(b["duty_rate"]) / 100).quantize(Decimal("0.01"))
        if b["import_vat"]:
            assert Decimal(b["import_vat"]["base"]) == value + duty


def test_live_us_calculate(live_client):
    r = live_client.post("/api/import-duty/calculate", json={
        "destination": "US", "origin": "CN", "hs_code": "6109100004", "customs_value": "1000"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["tariff"]["measures"][0]["kind"] == "general"
    assert b["import_vat"] is None
