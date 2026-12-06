"""Fallback exchange rates for currencies the ECB (Frankfurter) does not publish.

Source: the open-source "currency-api" by Fawaz Ahmed
(https://github.com/fawazahmed0/exchange-api), free and without an API key,
served from the jsDelivr CDN with a Cloudflare Pages mirror. It publishes daily
*market* rates for ~300 currencies, aggregated from several public sources.

These are NOT central-bank reference rates. GlobeTax uses them only when the
ECB has no rate for a currency, and says so in every response that uses them.
"""

import asyncio
import json
import logging
import time
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.core.errors import (
    RateNotFoundError,
    UpstreamDataError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)
from app.services.countries import load_country_data
from app.services.frankfurter import RatesResult

logger = logging.getLogger("globetax.market_rates")

SOURCE_NAME = "currency-api (market rates)"
SOURCE_URL = "https://github.com/fawazahmed0/exchange-api"
SOURCE_DESCRIPTION = (
    "Daily market exchange rates aggregated by the open-source currency-api project. "
    "Used only for currencies the European Central Bank does not publish. These are "
    "indicative market rates, not official central-bank reference rates."
)
# Dated snapshots of this API start here.
EARLIEST_DATE = date(2024, 3, 2)


def iso_currency_codes() -> set[str]:
    """All ISO 4217 codes used by a country in GlobeTax's country data (excludes crypto etc.)."""
    return {cur["code"] for c in load_country_data()["countries"] for cur in c["currencies"]}


class MarketRatesClient:
    def __init__(
        self,
        url_templates: list[str],
        timeout_seconds: float = 10.0,
        cache_ttl_seconds: int = 3600,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not url_templates:
            raise ValueError("At least one URL template is required.")
        self._templates = url_templates
        self._client = httpx.AsyncClient(
            timeout=timeout_seconds,
            transport=transport,
            follow_redirects=True,
            headers={"User-Agent": "GlobeTax/0.1 (educational research project)"},
        )
        self._ttl = cache_ttl_seconds
        self._cache: dict[tuple[str, str], tuple[float, RatesResult]] = {}
        self._lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _fetch(self, tag: str, base: str) -> Any:
        """Try each mirror in order; return the parsed JSON of the first that works."""
        last_error: Exception | None = None
        not_found = 0
        for template in self._templates:
            url = template.format(tag=tag, base=base.lower())
            started = time.perf_counter()
            try:
                response = await self._client.get(url)
            except httpx.TimeoutException as exc:
                last_error = exc
                continue
            except httpx.RequestError as exc:
                last_error = exc
                continue
            logger.info("GET %s -> %s (%.0f ms)", url, response.status_code, (time.perf_counter() - started) * 1000)
            if response.status_code == 404:
                not_found += 1
                continue
            if response.status_code >= 400:
                last_error = UpstreamUnavailableError(f"HTTP {response.status_code}")
                continue
            try:
                return json.loads(response.text, parse_float=Decimal)
            except ValueError as exc:
                raise UpstreamDataError("The market-rate provider returned invalid JSON.") from exc

        if not_found == len(self._templates):
            raise RateNotFoundError(
                "The market-rate provider has no data for this currency or date.",
                details={"provider": SOURCE_NAME, "base": base, "date": tag},
            )
        if isinstance(last_error, httpx.TimeoutException):
            raise UpstreamTimeoutError(
                "The market-rate provider did not respond in time. Please try again.",
                details={"provider": SOURCE_NAME},
            ) from last_error
        raise UpstreamUnavailableError(
            "Could not reach the market-rate provider. Check your internet connection.",
            details={"provider": SOURCE_NAME},
        ) from last_error

    async def get_rates(self, base: str, on_date: date | None = None) -> RatesResult:
        """All rates for `base` (latest, or the snapshot for `on_date`)."""
        if on_date is not None and on_date < EARLIEST_DATE:
            raise RateNotFoundError(
                f"Market rates are available from {EARLIEST_DATE.isoformat()} onwards.",
                details={"provider": SOURCE_NAME, "date": on_date.isoformat()},
            )
        tag = on_date.isoformat() if on_date else "latest"
        key = (base, tag)
        async with self._lock:
            hit = self._cache.get(key)
            if hit and time.monotonic() - hit[0] < self._ttl:
                return hit[1]
            data = await self._fetch(tag, base)
            result = self._parse(data, base)
            self._cache[key] = (time.monotonic(), result)
            return result

    async def get_currencies(self) -> set[str]:
        """ISO currencies this provider has a rate for (checked against a USD snapshot)."""
        result = await self.get_rates("USD")
        return ({"USD"} | set(result.rates)) & iso_currency_codes()

    @staticmethod
    def _parse(data: Any, base: str) -> RatesResult:
        if not isinstance(data, dict):
            raise UpstreamDataError("Unexpected market-rate response format.")
        try:
            rate_date = date.fromisoformat(str(data["date"]))
            raw = data[base.lower()]
        except (KeyError, ValueError) as exc:
            raise UpstreamDataError("Market-rate response is missing date or rates.") from exc
        if not isinstance(raw, dict):
            raise UpstreamDataError("Market-rate rates field is not an object.")
        iso = iso_currency_codes()
        rates: dict[str, Decimal] = {}
        for code, value in raw.items():
            upper = str(code).upper()
            if upper not in iso or upper == base:
                continue
            try:
                rate = Decimal(str(value))
            except (InvalidOperation, ValueError):
                continue  # skip a malformed entry instead of failing every currency
            if rate.is_finite() and rate > 0:
                rates[upper] = rate
        return RatesResult(base=base, rate_date=rate_date, rates=rates, retrieved_at=datetime.now(timezone.utc))
