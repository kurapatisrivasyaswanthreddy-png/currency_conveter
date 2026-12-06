"""GlobeTax API entry point.

Run from the `backend` folder:
    uvicorn app.main:app --reload
Interactive docs: http://127.0.0.1:8000/docs
"""

import logging
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analytics, currency, health, total_cost
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.services.eu_vat import TedbClient
from app.services.frankfurter import FrankfurterClient
from app.services.market_rates import MarketRatesClient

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
        app.state.frankfurter = FrankfurterClient(
            base_url=settings.frankfurter_base_url,
            timeout_seconds=settings.http_timeout_seconds,
            currency_cache_ttl_seconds=settings.currency_cache_ttl_seconds,
            transport=transport,
        )
        app.state.market = MarketRatesClient(
            url_templates=[u.strip() for u in settings.market_rates_urls.split(",") if u.strip()],
            timeout_seconds=settings.http_timeout_seconds,
            cache_ttl_seconds=settings.currency_cache_ttl_seconds,
            transport=transport,
        )
        app.state.tedb = TedbClient(
            url=settings.tedb_url,
            timeout_seconds=settings.tedb_timeout_seconds,
            cache_ttl_seconds=settings.tedb_cache_ttl_seconds,
            transport=transport,
        )
        logger.info("%s %s started (%s)", settings.app_name, settings.app_version, settings.environment)
        yield
        await app.state.frankfurter.aclose()
        await app.state.tedb.aclose()
        await app.state.market.aclose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "GlobeTax: explainable global currency conversion and cross-border cost "
            "estimation. Phase 1 provides currency data from Frankfurter (ECB reference rates)."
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
    return app


app = create_app()
