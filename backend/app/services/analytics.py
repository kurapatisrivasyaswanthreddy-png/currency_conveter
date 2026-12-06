"""Historical exchange-rate analytics (Phase 2).

Pure functions over a daily series {date: {currency: rate}}. Everything is
Decimal; nothing here talks to the network, so it is easy to test.

Definitions (shown to the user in the app):
  * monthly value  = the last published rate of each calendar month (month-end rate)
  * change         = end rate - start rate
  * change %       = (end - start) / start × 100
  * high / low     = highest / lowest published rate in the range (with its date)
  * average        = arithmetic mean of the points in the range
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from app.services.money import CALC_PRECISION

PCT_PLACES = Decimal("0.0001")
AVG_PLACES = Decimal("0.000001")

Series = dict[date, dict[str, Decimal]]


def monthly(series: Series) -> Series:
    """Keep the last published day of each calendar month (input must be sorted by date)."""
    by_month: dict[tuple[int, int], date] = {}
    for d in series:
        by_month[(d.year, d.month)] = d  # later dates overwrite earlier ones
    return {d: series[d] for d in sorted(by_month.values())}


def pct_change(start: Decimal, end: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        value = (end - start) / start * 100
    return value.quantize(PCT_PLACES, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CurrencyStats:
    currency: str
    start_date: date
    start_rate: Decimal
    end_date: date
    end_rate: Decimal
    change: Decimal
    change_pct: Decimal
    high: Decimal
    high_date: date
    low: Decimal
    low_date: date
    average: Decimal
    observations: int


def stats_for(series: Series, currency: str) -> CurrencyStats | None:
    """Statistics for one currency over the series; None if it has no data points."""
    points = [(d, r[currency]) for d, r in series.items() if currency in r]
    if not points:
        return None
    (start_date, start_rate), (end_date, end_rate) = points[0], points[-1]
    high_date, high = max(points, key=lambda p: (p[1], p[0]))  # latest date wins ties
    low_date, low = min(points, key=lambda p: (p[1], -p[0].toordinal()))
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        average = (sum(r for _, r in points) / len(points)).quantize(AVG_PLACES, rounding=ROUND_HALF_UP)
        change = end_rate - start_rate
    return CurrencyStats(
        currency=currency,
        start_date=start_date,
        start_rate=start_rate,
        end_date=end_date,
        end_rate=end_rate,
        change=change,
        change_pct=pct_change(start_rate, end_rate),
        high=high,
        high_date=high_date,
        low=low,
        low_date=low_date,
        average=average,
        observations=len(points),
    )


def changes_from_start(series: Series, currencies: list[str]) -> dict[date, dict[str, Decimal]]:
    """% change of every point versus the first point of the same currency (for comparison charts)."""
    first: dict[str, Decimal] = {}
    out: dict[date, dict[str, Decimal]] = {}
    for d, rates in series.items():
        row: dict[str, Decimal] = {}
        for c in currencies:
            if c not in rates:
                continue
            first.setdefault(c, rates[c])
            row[c] = pct_change(first[c], rates[c])
        out[d] = row
    return out
