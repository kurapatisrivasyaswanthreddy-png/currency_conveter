"""Phase 8: data-source monitoring.

Every outgoing HTTP request of a data-source client passes through a `MonitoredTransport`,
which records, per source, what really happened: when the last successful response came,
how long it took, and the last error. Nothing is estimated: the numbers are counts and
timestamps of real requests made by this running backend (they reset when it restarts).
Responses served from GlobeTax's own in-memory caches make no request and are not counted.
"""

import time
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx


@dataclass
class SourceStats:
    requests: int = 0
    errors: int = 0
    last_request_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error: str | None = None
    last_status: int | None = None
    last_latency_ms: float | None = None


class SourceMonitor:
    def __init__(self) -> None:
        self._stats: dict[str, SourceStats] = {}
        self.started_at = datetime.now(timezone.utc)

    def stats(self, source: str) -> SourceStats:
        return self._stats.setdefault(source, SourceStats())

    def record(self, source: str, *, status: int | None, latency_ms: float, error: str | None) -> None:
        s = self.stats(source)
        now = datetime.now(timezone.utc)
        s.requests += 1
        s.last_request_at = now
        s.last_latency_ms = round(latency_ms, 1)
        s.last_status = status
        if error is None:
            s.last_success_at = now
        else:
            s.errors += 1
            s.last_error_at = now
            s.last_error = error


def is_failure(status: int) -> bool:
    """5xx and 429 mean the service had a problem. 4xx such as 404 ("no such code") are valid answers."""
    return status >= 500 or status == 429


class MonitoredTransport(httpx.AsyncBaseTransport):
    """Wraps a real (or, in tests, mock) transport and records each request in the monitor."""

    def __init__(self, inner: httpx.AsyncBaseTransport, monitor: SourceMonitor, source: str) -> None:
        self._inner = inner
        self._monitor = monitor
        self._source = source

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        started = time.perf_counter()
        try:
            response = await self._inner.handle_async_request(request)
        except Exception as exc:
            reason = "timeout" if isinstance(exc, httpx.TimeoutException) else type(exc).__name__
            self._monitor.record(self._source, status=None, latency_ms=(time.perf_counter() - started) * 1000,
                                 error=f"No response ({reason})")
            raise
        failed = is_failure(response.status_code)
        self._monitor.record(
            self._source,
            status=response.status_code,
            latency_ms=(time.perf_counter() - started) * 1000,
            error=f"HTTP {response.status_code}" if failed else None,
        )
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()
