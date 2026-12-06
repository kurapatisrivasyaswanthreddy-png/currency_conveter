"""Response shapes for GET /api/historical-rates (Phase 2: currency analytics)."""

from datetime import date, datetime
from datetime import date as Date  # alias: HistoricalPoint has a field called "date"
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.currency import SourceInfo


class HistoricalPoint(BaseModel):
    date: Date = Field(description="Date the published reference rates apply to")
    rates: dict[str, Decimal] = Field(description="Units of each currency per 1 base")
    change_pct: dict[str, Decimal] = Field(
        description="% change of each rate versus the first point in the range"
    )


class HistoricalStats(BaseModel):
    currency: str
    name: str | None = None
    start_date: date
    start_rate: Decimal
    end_date: date
    end_rate: Decimal
    change: Decimal = Field(description="end_rate - start_rate")
    change_pct: Decimal = Field(description="(end - start) / start × 100, 4 decimals")
    high: Decimal
    high_date: date
    low: Decimal
    low_date: date
    average: Decimal = Field(description="Mean of the points in the range, 6 decimals")
    observations: int


class HistoricalRatesResponse(BaseModel):
    base: str
    symbols: list[str]
    interval: Literal["daily", "monthly"]
    requested_start: date
    requested_end: date
    first_date: date = Field(description="First published date in the data (may precede the requested start)")
    last_date: date
    points: list[HistoricalPoint]
    stats: list[HistoricalStats]
    retrieved_at: datetime
    source: SourceInfo
    definitions: dict[str, str]
    notes: list[str] = Field(default_factory=list)
