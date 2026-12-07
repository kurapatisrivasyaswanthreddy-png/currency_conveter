"""Phase 8: data freshness and source monitoring.

    GET  /api/system/sources   what each live source did since the backend started, and how
                               recently every stored tax rule was checked against its source
    POST /api/system/check     ask every live source for a small piece of real data now

Nothing here is estimated: request counts, times and errors come from real requests
(app.services.monitor), and data dates are the dates the sources themselves return.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Request

from app.core.errors import GlobeTaxError
from app.schemas.system import (
    CheckResponse,
    ProbeResult,
    RuleFreshness,
    SourcesResponse,
    SourceStatus,
    TaxRuleFreshness,
)
from app.services import eu_vat, frankfurter, market_rates
from app.services.countries import find_country
from app.services.monitor import SourceMonitor
from app.services.tariffs import uk, us
from app.services.tax_rules import TaxRule, all_rules, is_stale, review_after_days

router = APIRouter(prefix="/system", tags=["Data freshness"])

# id -> (name, url, what GlobeTax uses it for)
SOURCES: dict[str, tuple[str, str, str]] = {
    "ecb": (f"{frankfurter.SOURCE_NAME} (European Central Bank reference rates)", frankfurter.SOURCE_URL,
            "Exchange rates for about 30 currencies (official ECB reference rates)"),
    "market": (market_rates.SOURCE_NAME, market_rates.SOURCE_URL,
               "Market exchange rates for currencies the ECB does not publish (labelled as market rates)"),
    "tedb": (eu_vat.SOURCE_NAME, eu_vat.SOURCE_URL, "VAT rates of the 27 EU member states, live"),
    "uk_tariff": (uk.SOURCE_NAME, uk.SOURCE_URL, "UK import duty, commodity codes and import VAT"),
    "us_hts": (us.SOURCE_NAME, us.SOURCE_URL, "US import duty (HTS general rates) and HTS codes"),
}

# GlobeTax's own thresholds for "is this data as recent as it should be?" They follow the
# publication schedules: the ECB publishes on TARGET working days (so a weekend plus a holiday
# can make the newest rates 4 days old); currency-api publishes a snapshot every day.
MAX_AGE_DAYS = {"ecb": 4, "market": 2}


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _monitor(request: Request) -> SourceMonitor:
    return request.app.state.monitor


def _status(s) -> str:
    if s.requests == 0:
        return "not_used_yet"
    if s.last_error_at and (s.last_success_at is None or s.last_error_at >= s.last_success_at):
        return "error"
    return "ok"


def _freshness_row(rule: TaxRule) -> RuleFreshness:
    c = find_country(rule.country)
    return RuleFreshness(
        country=rule.country, name=c["name"] if c else rule.country, tax_name=rule.tax_name,
        verified_on=rule.verified_on, review_due_on=rule.verified_on + timedelta(days=review_after_days()),
        source_name=rule.source_name, source_url=rule.source_url,
    )


@router.get("/sources", response_model=SourcesResponse, summary="Source health and data freshness")
async def sources(request: Request) -> SourcesResponse:
    monitor = _monitor(request)
    out = []
    for sid, (name, url, used_for) in SOURCES.items():
        s = monitor.stats(sid)
        out.append(SourceStatus(
            id=sid, name=name, url=url, used_for=used_for, status=_status(s),  # type: ignore[arg-type]
            requests=s.requests, errors=s.errors, last_request_at=s.last_request_at,
            last_success_at=s.last_success_at, last_error_at=s.last_error_at, last_error=s.last_error,
            last_status=s.last_status, last_latency_ms=s.last_latency_ms,
        ))

    today = _today()
    rules = all_rules()
    days = review_after_days()
    stale = sorted((r for r in rules if is_stale(r, today)), key=lambda r: r.verified_on)
    soon = sorted(
        (r for r in rules if not is_stale(r, today) and (r.verified_on + timedelta(days=days) - today).days <= 30),
        key=lambda r: r.verified_on,
    )
    verified = [r.verified_on for r in rules]
    ref = request.app.state.reference
    return SourcesResponse(
        backend_started_at=monitor.started_at,
        now=datetime.now(timezone.utc),
        sources=out,
        tax_rules=TaxRuleFreshness(
            review_after_days=days, rules=len(rules), countries=len({r.country for r in rules}),
            stale_count=len(stale), oldest_verified_on=min(verified, default=None),
            newest_verified_on=max(verified, default=None),
            stale=[_freshness_row(r) for r in stale], due_within_30_days=[_freshness_row(r) for r in soon],
            eu_note="EU member states are not stored: their VAT rates are read live from the TEDB on every request.",
        ),
        seed_version=ref.seed_version,
        seeded_at=ref.seeded_at,
        notes=[
            "Request counts, times and errors are from real requests since this backend started; "
            "they reset on restart. Answers served from GlobeTax's short in-memory caches make no request.",
            f"A stored tax rule is marked for re-checking {days} days after it was last verified against its "
            "official source. It is still shown, with a warning, until it is re-checked.",
        ],
    )


async def _probe(sid: str, fn: Callable[[], Awaitable[tuple[str, date | None]]]) -> ProbeResult:
    name = SOURCES[sid][0]
    started = time.perf_counter()
    try:
        detail, data_date = await fn()
    except GlobeTaxError as exc:
        return ProbeResult(id=sid, name=name, ok=False, latency_ms=round((time.perf_counter() - started) * 1000, 1),
                           detail="The source did not return usable data.", error=exc.message)
    except Exception as exc:  # noqa: BLE001 - a probe must report, not crash the check
        return ProbeResult(id=sid, name=name, ok=False, latency_ms=round((time.perf_counter() - started) * 1000, 1),
                           detail="The source did not return usable data.", error=type(exc).__name__)
    latency = round((time.perf_counter() - started) * 1000, 1)
    result = ProbeResult(id=sid, name=name, ok=True, latency_ms=latency, detail=detail, data_date=data_date)
    if data_date is not None:
        result.age_days = (_today() - data_date).days
        limit = MAX_AGE_DAYS.get(sid)
        if limit is not None:
            result.freshness = "current" if result.age_days <= limit else "older_than_expected"
            result.freshness_rule = f"GlobeTax expects data at most {limit} days old from this source."
    return result


@router.post("/check", response_model=CheckResponse, summary="Check every live source now")
async def check(request: Request) -> CheckResponse:
    st = request.app.state

    async def ecb():
        r = await st.frankfurter.get_rates("USD", ["EUR"])
        return f"Newest ECB reference rates are dated {r.rate_date.isoformat()}.", r.rate_date

    async def market():
        r = await st.market.get_rates("USD")
        return f"Newest market snapshot is dated {r.rate_date.isoformat()} ({len(r.rates)} currencies).", r.rate_date

    async def tedb():
        r = await st.tedb.get_vat_rates("DE", _today())
        return f"Answered for Germany: standard rate {r.standard_rate}% (record {r.record_date or 'n/a'}).", None

    async def uk_tariff():
        hits = await st.uk_tariff.search("6109")
        return f"Answered a code search (heading 6109: {len(hits)} codes).", None

    async def us_hts():
        hits = await st.us_hts.search("6109.10")
        return f"Answered a code search (6109.10: {len(hits)} lines).", None

    results = await asyncio.gather(
        _probe("ecb", ecb), _probe("market", market), _probe("tedb", tedb),
        _probe("uk_tariff", uk_tariff), _probe("us_hts", us_hts),
    )
    return CheckResponse(
        checked_at=datetime.now(timezone.utc),
        all_ok=all(r.ok for r in results),
        results=list(results),
        notes=[
            "Each source is asked for a small piece of real data. Answers may come from GlobeTax's short "
            "in-memory cache (up to 1 hour for rates, 6 hours for tariffs); the data dates are those the "
            "sources returned.",
        ],
    )
