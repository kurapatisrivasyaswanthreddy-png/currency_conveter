"""GET /api/historical-rates: historical exchange rates, trends and statistics (Phase 2).

Data: European Central Bank reference rates via Frankfurter (daily, working days).
Market-rate currencies (Phase 1 fallback) are not supported here yet, because
their history would need one request per day.
"""

from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_frankfurter, normalize_code
from app.core.errors import InvalidCurrencyError, InvalidRequestError
from app.schemas.analytics import HistoricalPoint, HistoricalRatesResponse, HistoricalStats
from app.services import analytics
from app.services.conversion import EARLIEST_RATE_DATE, frankfurter_source
from app.services.frankfurter import FrankfurterClient

router = APIRouter(tags=["Currency analytics"])

MAX_SYMBOLS = 5
MAX_DAILY_DAYS = 366 * 10  # daily data for up to ~10 years (~2,600 points)

DEFINITIONS = {
    "rate": "Units of the currency per 1 unit of the base currency (ECB reference rate).",
    "monthly": "Monthly view uses the last published rate of each calendar month (month-end rate).",
    "change": "End rate minus start rate.",
    "change_pct": "(end rate − start rate) / start rate × 100.",
    "high_low": "Highest and lowest published rate in the range, with the date.",
    "average": "Arithmetic mean of the points shown (daily or month-end).",
}


@router.get(
    "/historical-rates",
    response_model=HistoricalRatesResponse,
    summary="Historical exchange rates with trend statistics",
)
async def historical_rates(
    base: str = Query("USD", description="Base currency, e.g. USD"),
    symbols: str = Query(..., description=f"1-{MAX_SYMBOLS} comma-separated currencies, e.g. EUR,GBP,INR"),
    start: date = Query(..., description="First date (YYYY-MM-DD)"),
    end: date | None = Query(None, description="Last date (YYYY-MM-DD); default today"),
    interval: Literal["daily", "monthly"] = Query("daily"),
    client: FrankfurterClient = Depends(get_frankfurter),
) -> HistoricalRatesResponse:
    base_code = normalize_code(base, "base")
    targets = list(dict.fromkeys(normalize_code(s, "symbols") for s in symbols.split(",") if s.strip()))
    targets = [t for t in targets if t != base_code]
    if not targets:
        raise InvalidRequestError("Choose at least one currency different from the base.")
    if len(targets) > MAX_SYMBOLS:
        raise InvalidRequestError(f"Compare at most {MAX_SYMBOLS} currencies at once.")

    today = datetime.now(timezone.utc).date()
    end = end or today
    if end > today:
        raise InvalidRequestError("The end date cannot be in the future.", details={"end": end.isoformat()})
    if start > end:
        raise InvalidRequestError("The start date must be before the end date.")
    if start < EARLIEST_RATE_DATE:
        raise InvalidRequestError(f"Reference rates are available from {EARLIEST_RATE_DATE.isoformat()} onwards.")
    if interval == "daily" and (end - start).days > MAX_DAILY_DAYS:
        raise InvalidRequestError(
            "Daily data is limited to 10 years per request. Choose the monthly view for longer ranges."
        )

    currencies, _ = await client.get_currencies()
    unsupported = [c for c in [base_code, *targets] if c not in currencies]
    if unsupported:
        raise InvalidCurrencyError(
            f"Historical analytics uses ECB reference rates, which do not cover: {', '.join(unsupported)}.",
            details={"unsupported": unsupported},
        )

    result = await client.get_time_series(base_code, targets, start, end)
    series = analytics.monthly(result.series) if interval == "monthly" else result.series
    changes = analytics.changes_from_start(series, targets)

    notes: list[str] = []
    if result.start_date < start:
        notes.append(
            f"No rate was published on {start.isoformat()}; the range starts at the previous "
            f"published rate ({result.start_date.isoformat()})."
        )
    if interval == "monthly" and result.end_date.month == today.month and result.end_date.year == today.year:
        notes.append("The current month is not finished; its value is the latest published rate so far.")

    stats = []
    for code in targets:
        s = analytics.stats_for(series, code)
        if s is None:
            notes.append(f"No data for {code} in this range.")
            continue
        stats.append(HistoricalStats(name=currencies.get(code), **s.__dict__))

    return HistoricalRatesResponse(
        base=base_code,
        symbols=targets,
        interval=interval,
        requested_start=start,
        requested_end=end,
        first_date=result.start_date,
        last_date=result.end_date,
        points=[HistoricalPoint(date=d, rates=r, change_pct=changes[d]) for d, r in series.items()],
        stats=stats,
        retrieved_at=result.retrieved_at,
        source=frankfurter_source(),
        definitions=DEFINITIONS,
        notes=notes,
    )
