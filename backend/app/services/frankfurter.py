"""Client for the Frankfurter exchange-rate API (https://frankfurter.dev/).

Frankfurter publishes *reference* rates, mostly from the European Central Bank,
updated once per working day (around 16:00 CET). They are not the rates a bank
or card network will charge you; GlobeTax says this in every response.

Responsibilities of this module:
  * make HTTP calls with a timeout,
  * parse numbers as Decimal (never float),
  * turn network/provider problems into clear GlobeTax errors,
  * cache the currency list for a short time.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.core.errors import (
    InvalidCurrencyError,
    RateNotFoundError,
    UpstreamDataError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)

logger = logging.getLogger("globetax.frankfurter")

SOURCE_NAME = "Frankfurter"
SOURCE_URL = "https://frankfurter.dev/"
SOURCE_DESCRIPTION = (
    "Reference exchange rates published by the European Central Bank and redistributed "
    "by the open-source Frankfurter API. Rates are published once per working day; "
    "they are indicative and are not the rate a bank or card provider will charge."
)


@dataclass(frozen=True)
class RatesResult:
    base: str
    rate_date: date
    rates: dict[str, Decimal]
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class TimeSeriesResult:
    base: str
    series: dict[date, dict[str, Decimal]]  # sorted by date
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def start_date(self) -> date:
        return next(iter(self.series))

    @property
    def end_date(self) -> date:
        return next(reversed(self.series))


class FrankfurterClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 10.0,
        currency_cache_ttl_seconds: int = 3600,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout_seconds,
            transport=transport,
            headers={"User-Agent": "GlobeTax/0.1 (educational research project)"},
        )
        self._currency_ttl = currency_cache_ttl_seconds
        self._currency_cache: dict[str, str] | None = None
        self._currency_cached_at: float = 0.0
        self._currency_retrieved_at: datetime | None = None
        self._lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self._client.aclose()

    # ------------------------------------------------------------------ HTTP
    async def _get_json(self, path: str, params: dict[str, str] | None = None) -> Any:
        started = time.perf_counter()
        try:
            response = await self._client.get(path, params=params)
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError(
                "The exchange-rate provider did not respond in time. Please try again.",
                details={"provider": SOURCE_NAME},
            ) from exc
        except httpx.RequestError as exc:
            raise UpstreamUnavailableError(
                "Could not reach the exchange-rate provider. Check your internet connection.",
                details={"provider": SOURCE_NAME, "reason": type(exc).__name__},
            ) from exc

        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info("GET %s %s -> %s (%.0f ms)", path, params or {}, response.status_code, elapsed_ms)

        if response.status_code == 404:
            raise RateNotFoundError(
                "The provider has no exchange rate for this request.",
                details={"provider": SOURCE_NAME, "path": path},
            )
        if response.status_code >= 400:
            raise UpstreamUnavailableError(
                f"The exchange-rate provider returned an error (HTTP {response.status_code}).",
                details={"provider": SOURCE_NAME, "status": response.status_code},
            )
        try:
            # parse_float=Decimal keeps every digit the provider sent.
            return json.loads(response.text, parse_float=Decimal)
        except ValueError as exc:
            raise UpstreamDataError("The provider returned data that is not valid JSON.") from exc

    # ------------------------------------------------------------ currencies
    async def get_currencies(self) -> tuple[dict[str, str], datetime]:
        """Return ({code: name}, retrieved_at). Cached for `currency_cache_ttl_seconds`."""
        async with self._lock:
            fresh = (time.monotonic() - self._currency_cached_at) < self._currency_ttl
            if self._currency_cache is not None and fresh:
                return self._currency_cache, self._currency_retrieved_at  # type: ignore[return-value]

            data = await self._get_json("/currencies")
            if not isinstance(data, dict) or not data:
                raise UpstreamDataError("The provider returned an empty or invalid currency list.")
            currencies = {
                str(code).upper(): str(name)
                for code, name in data.items()
                if isinstance(code, str) and len(code) == 3
            }
            self._currency_cache = currencies
            self._currency_cached_at = time.monotonic()
            self._currency_retrieved_at = datetime.now(timezone.utc)
            return currencies, self._currency_retrieved_at

    async def ensure_supported(self, *codes: str) -> dict[str, str]:
        currencies, _ = await self.get_currencies()
        unsupported = [c for c in codes if c not in currencies]
        if unsupported:
            raise InvalidCurrencyError(
                f"Unsupported currency code: {', '.join(unsupported)}.",
                details={"unsupported": unsupported, "supported_count": len(currencies)},
            )
        return currencies

    # ----------------------------------------------------------------- rates
    async def get_rates(
        self,
        base: str,
        symbols: list[str] | None = None,
        on_date: date | None = None,
    ) -> RatesResult:
        """Latest rates (on_date=None) or the rates published for a past date.

        For a weekend/holiday date, the provider returns the closest earlier
        working day; `RatesResult.rate_date` is the date the rates really apply to.
        """
        path = f"/{on_date.isoformat()}" if on_date else "/latest"
        params: dict[str, str] = {"base": base}
        if symbols:
            params["symbols"] = ",".join(symbols)

        data = await self._get_json(path, params)
        return self._parse_rates(data, expected_base=base)

    async def get_time_series(
        self, base: str, symbols: list[str], start: date, end: date
    ) -> TimeSeriesResult:
        """Daily reference rates between start and end (inclusive), one entry per published day.

        The provider snaps `start` back to the closest earlier working day, so
        `TimeSeriesResult.start_date` may be slightly before the requested start.
        """
        data = await self._get_json(
            f"/{start.isoformat()}..{end.isoformat()}", {"base": base, "symbols": ",".join(symbols)}
        )
        if not isinstance(data, dict):
            raise UpstreamDataError("Unexpected time-series response format.")
        try:
            got_base = str(data["base"]).upper()
            raw = data["rates"]
        except KeyError as exc:
            raise UpstreamDataError("Time-series response is missing base or rates.") from exc
        if got_base != base:
            raise UpstreamDataError(f"Provider returned rates for {got_base}, but {base} was requested.")
        if not isinstance(raw, dict):
            raise UpstreamDataError("Time-series rates field is not an object.")

        series: dict[date, dict[str, Decimal]] = {}
        for day, values in raw.items():
            try:
                d = date.fromisoformat(str(day))
            except ValueError as exc:
                raise UpstreamDataError(f"Invalid date in time series: {day}.") from exc
            parsed = self._parse_rates({"base": base, "date": day, "rates": values}, base).rates
            series[d] = parsed
        if not series:
            raise RateNotFoundError(
                "The provider has no published rates in this date range.",
                details={"start": start.isoformat(), "end": end.isoformat()},
            )
        return TimeSeriesResult(base=base, series=dict(sorted(series.items())))

    @staticmethod
    def _parse_rates(data: Any, expected_base: str) -> RatesResult:
        if not isinstance(data, dict):
            raise UpstreamDataError("Unexpected rates response format.")
        try:
            base = str(data["base"]).upper()
            rate_date = date.fromisoformat(str(data["date"]))
            raw_rates = data["rates"]
        except (KeyError, ValueError) as exc:
            raise UpstreamDataError("Rates response is missing base, date or rates.") from exc

        if base != expected_base:
            raise UpstreamDataError(
                f"Provider returned rates for {base}, but {expected_base} was requested."
            )
        if not isinstance(raw_rates, dict):
            raise UpstreamDataError("Rates field is not an object.")

        rates: dict[str, Decimal] = {}
        for code, value in raw_rates.items():
            try:
                rate = Decimal(str(value))  # ints arrive as int; normalise to Decimal
            except (InvalidOperation, ValueError) as exc:
                raise UpstreamDataError(f"Invalid rate value for {code}.") from exc
            if not rate.is_finite() or rate <= 0:
                raise UpstreamDataError(f"Non-positive or invalid rate for {code}.")
            rates[str(code).upper()] = rate

        return RatesResult(base=base, rate_date=rate_date, rates=rates)
