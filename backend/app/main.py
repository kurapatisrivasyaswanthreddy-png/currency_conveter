"""GlobeTax API entry point.

Run from the `backend` folder:
    uvicorn app.main:app --reload
Interactive docs: http://127.0.0.1:8000/docs
"""

import logging
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import analytics, compare, currency, duty, health, reference_data, system, total_cost, vat
from app.core.config import FRONTEND_DIST, Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.db import reference
from app.db.session import safe_url
from app.services.eu_vat import TedbClient
from app.services.frankfurter import FrankfurterClient
from app.services.market_rates import MarketRatesClient
from app.services.monitor import MonitoredTransport, SourceMonitor
from app.services.tariffs.uk import UkTariffClient
from app.services.tariffs.us import UsHtsClient

logger = logging.getLogger("globetax")


def create_app(
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Build the app. Tests pass a fake `transport` so no real network is used."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Phase 3: create/upgrade the database tables, load the seed files if they changed,
        # and read the countries + tax rules into memory.
        app.state.reference = reference.prepare(settings.database_url)
        logger.info(
            "Database %s ready: %s", safe_url(settings.database_url), app.state.reference.counts
        )
        # Phase 8: every source's requests pass through a monitor (real transport, or the test mock).
        app.state.monitor = monitor = SourceMonitor()

        def monitored(source: str) -> MonitoredTransport:
            return MonitoredTransport(transport or httpx.AsyncHTTPTransport(), monitor, source)

        app.state.frankfurter = FrankfurterClient(
            base_url=settings.frankfurter_base_url,
            timeout_seconds=settings.http_timeout_seconds,
            currency_cache_ttl_seconds=settings.currency_cache_ttl_seconds,
            transport=monitored("ecb"),
        )
        app.state.market = MarketRatesClient(
            url_templates=[u.strip() for u in settings.market_rates_urls.split(",") if u.strip()],
            timeout_seconds=settings.http_timeout_seconds,
            cache_ttl_seconds=settings.currency_cache_ttl_seconds,
            transport=monitored("market"),
        )
        app.state.tedb = TedbClient(
            url=settings.tedb_url,
            timeout_seconds=settings.tedb_timeout_seconds,
            cache_ttl_seconds=settings.tedb_cache_ttl_seconds,
            transport=monitored("tedb"),
        )
        app.state.uk_tariff = UkTariffClient(
            base_url=settings.uk_tariff_url, timeout_seconds=settings.tariff_timeout_seconds,
            transport=monitored("uk_tariff"),
        )
        app.state.us_hts = UsHtsClient(
            base_url=settings.us_hts_url, timeout_seconds=settings.tariff_timeout_seconds,
            transport=monitored("us_hts"),
        )
        logger.info("%s %s started (%s)", settings.app_name, settings.app_version, settings.environment)
        yield
        await app.state.frankfurter.aclose()
        await app.state.tedb.aclose()
        await app.state.market.aclose()
        await app.state.uk_tariff.aclose()
        await app.state.us_hts.aclose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "GlobeTax: explainable global currency conversion and cross-border cost "
            "estimation: currency conversion (ECB rates via Frankfurter), destination VAT/GST from "
            "official sources, historical analytics, and a country / tax-rule database."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "%s %s -> %s (%.0f ms)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    register_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(currency.router, prefix="/api")
    app.include_router(total_cost.router, prefix="/api")
    app.include_router(analytics.router, prefix="/api")
    app.include_router(reference_data.router, prefix="/api")
    app.include_router(vat.router, prefix="/api")
    app.include_router(duty.router, prefix="/api")
    app.include_router(system.router, prefix="/api")
    app.include_router(compare.router, prefix="/api")
    if (FRONTEND_DIST / "index.html").is_file():
        _serve_frontend(app)
    return app


def _serve_frontend(app: FastAPI) -> None:
    """Deployment: serve the built website from the same address as the API.

    /assets/* are the built files; any other non-API path gets index.html so the page routes
    (/tax, /history, ...) work when opened directly or reloaded.
    """
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")
    root = FRONTEND_DIST.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    async def website(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        file = (root / path).resolve()
        if path and file.is_file() and file.is_relative_to(root):
            return FileResponse(file)
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})


app = create_app()
