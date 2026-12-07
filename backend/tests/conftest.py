"""Test fixtures.

IMPORTANT: everything in this file is TEST-ONLY MOCK DATA. The numbers below are
made up to check GlobeTax's own logic and are never shown to real users. The real
application always calls the Frankfurter API.
"""

import os
import tempfile
from collections.abc import Callable
from pathlib import Path

# Tests use their own throw-away database (seeded from the real seed files), never globetax.db.
# Set before importing the app so code that reads the settings directly also uses it.
TEST_DB_URL = f"sqlite:///{(Path(tempfile.mkdtemp(prefix='globetax-test-')) / 'test.db').as_posix()}"
os.environ["DATABASE_URL"] = TEST_DB_URL

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from tests.tariff_mocks import UK_HOST, US_HOST, uk_handler, us_handler  # noqa: E402

MOCK_CURRENCIES = {
    "EUR": "Euro",
    "GBP": "British Pound",
    "INR": "Indian Rupee",
    "JPY": "Japanese Yen",
    "USD": "United States Dollar",
}

# Made-up test rates (MOCK). Chosen so expected results are easy to compute by hand.
MOCK_LATEST_USD = {"amount": 1.0, "base": "USD", "date": "2026-01-02",
                   "rates": {"EUR": 0.9, "GBP": 0.8, "INR": 83.12345, "JPY": 150.5}}
MOCK_HISTORICAL_USD = {"amount": 1.0, "base": "USD", "date": "2024-01-12",
                       "rates": {"EUR": 0.91, "INR": 82.5}}


# MOCK daily time series (USD base) for analytics tests. Made-up numbers chosen so
# statistics are easy to check by hand. The provider snaps the start back to 2025-12-31.
MOCK_SERIES_USD = {
    "2025-12-31": {"EUR": 0.90, "INR": 80.0},
    "2026-01-02": {"EUR": 0.91, "INR": 81.0},
    "2026-01-30": {"EUR": 0.95, "INR": 82.0},
    "2026-02-02": {"EUR": 0.92, "INR": 84.0},
    "2026-02-27": {"EUR": 0.88, "INR": 83.0},
}


def series_handler(request: httpx.Request) -> httpx.Response:
    if request.url.params.get("base") != "USD":
        return httpx.Response(404, json={"message": "not found"})
    wanted = request.url.params.get("symbols", "").split(",")
    rates = {d: {k: v for k, v in r.items() if k in wanted} for d, r in MOCK_SERIES_USD.items()}
    first, last = min(rates), max(rates)
    return httpx.Response(
        200, json={"amount": 1.0, "base": "USD", "start_date": first, "end_date": last, "rates": rates}
    )


MARKET_HOST = "mock.market.test"
# MOCK market-rate snapshot (currency-api format: lowercase codes; btc must be ignored).
MOCK_MARKET_USD = {"date": "2026-01-02", "usd": {"eur": 0.95, "ngn": 1500.5, "kes": 130.25, "btc": 0.00001}}


def market_handler(request: httpx.Request) -> httpx.Response:
    # URL shape: https://mock.market.test/{tag}/{base}.json
    tag, base = request.url.path.strip("/").split("/")
    if base == "usd.json" and tag in ("latest", "2024-06-03"):
        return httpx.Response(200, json=MOCK_MARKET_USD)
    return httpx.Response(404, text="not found")


TEDB_HOST = "mock.tedb.test"
_T = "urn:ec.europa.eu:taxud:tedb:services:v1:IVatRetrievalService:types"


def _vat_result(ms: str, kind: str, rate_type: str, value: str, comment: str = "") -> str:
    return (
        f"<vatRateResults><memberState>{ms}</memberState><type>{kind}</type>"
        f"<rate><type>{rate_type}</type><value>{value}</value></rate>"
        f"<situationOn>2026-07-01+02:00</situationOn><comment>{comment}</comment></vatRateResults>"
    )


# MOCK EU VAT responses in the TEDB XML format. Made-up for tests; real rates
# come from the live European Commission service.
MOCK_TEDB_RESULTS = {
    "DE": [
        _vat_result("DE", "STANDARD", "DEFAULT", "19.0", "VAT - Import - "),
        _vat_result("DE", "STANDARD", "DEFAULT", "19.0"),
        _vat_result("DE", "REDUCED", "REDUCED_RATE", "7.0"),
        _vat_result("DE", "REDUCED", "EXEMPTED", "0.0"),
    ],
    "ES": [
        _vat_result("ES", "STANDARD", "DEFAULT", "7.0", "VAT - Canary Islands - "),
        _vat_result("ES", "STANDARD", "DEFAULT", "21.0"),
    ],
    "EL": [_vat_result("EL", "STANDARD", "DEFAULT", "24.0")],
    # Two different main standard rates: GlobeTax must refuse to pick one.
    "AT": [
        _vat_result("AT", "STANDARD", "DEFAULT", "20.0"),
        _vat_result("AT", "STANDARD", "DEFAULT", "10.0"),
    ],
}


def tedb_xml(results: list[str]) -> str:
    return (
        '<env:Envelope xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"><env:Body>'
        '<ns0:retrieveVatRatesRespMsg xmlns="' + _T + '" '
        'xmlns:ns0="urn:ec.europa.eu:taxud:tedb:services:v1:IVatRetrievalService">'
        "<additionalInformation/>" + "".join(results) + "</ns0:retrieveVatRatesRespMsg></env:Body></env:Envelope>"
    )


def tedb_handler(request: httpx.Request) -> httpx.Response:
    body = request.content.decode()
    for code, results in MOCK_TEDB_RESULTS.items():
        if f">{code}</urn1:isoCode>" in body:
            return httpx.Response(200, text=tedb_xml(results))
    return httpx.Response(500, text="<fault/>")


def default_handler(request: httpx.Request) -> httpx.Response:
    if request.url.host == UK_HOST:
        return uk_handler(request)
    if request.url.host == US_HOST:
        return us_handler(request)
    if request.url.host == TEDB_HOST:
        return tedb_handler(request)
    if request.url.host == MARKET_HOST:
        return market_handler(request)
    path = request.url.path
    base = request.url.params.get("base", "EUR")
    symbols = request.url.params.get("symbols")

    if path.endswith("/currencies"):
        return httpx.Response(200, json=MOCK_CURRENCIES)

    if ".." in path.rsplit("/", 1)[-1]:  # time series: /YYYY-MM-DD..YYYY-MM-DD
        return series_handler(request)

    if path.endswith("/latest") or path.rsplit("/", 1)[-1][:4].isdigit():
        if base != "USD":
            return httpx.Response(404, json={"message": "not found"})
        payload = MOCK_HISTORICAL_USD if not path.endswith("/latest") else MOCK_LATEST_USD
        payload = {**payload, "rates": dict(payload["rates"])}
        if symbols:
            wanted = symbols.split(",")
            payload["rates"] = {k: v for k, v in payload["rates"].items() if k in wanted}
        return httpx.Response(200, json=payload)

    return httpx.Response(404, json={"message": "not found"})


@pytest.fixture
def make_client() -> Callable[..., TestClient]:
    """Build a TestClient whose outgoing HTTP calls go to `handler` instead of the internet."""
    created: list[TestClient] = []

    def _make(handler: Callable[[httpx.Request], httpx.Response] = default_handler) -> TestClient:
        settings = Settings(
            _env_file=None,
            frankfurter_base_url="https://mock.frankfurter.test/v1",
            tedb_url=f"https://{TEDB_HOST}/ws/",
            market_rates_urls=f"https://{MARKET_HOST}/{{tag}}/{{base}}.json",
            database_url=TEST_DB_URL,
            uk_tariff_url=f"https://{UK_HOST}/api/v2",
            us_hts_url=f"https://{US_HOST}/reststop",
        )
        app = create_app(settings=settings, transport=httpx.MockTransport(handler))
        client = TestClient(app)
        client.__enter__()  # runs startup (creates the Frankfurter client)
        created.append(client)
        return client

    yield _make
    for c in created:
        c.__exit__(None, None, None)


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()
