"""Request/response shapes for Phase 8: data freshness and source monitoring (/api/system)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class SourceStatus(BaseModel):
    id: str
    name: str
    url: str
    used_for: str
    status: Literal["ok", "error", "not_used_yet"] = Field(
        description="From real requests since the backend started: ok = the latest request succeeded"
    )
    requests: int
    errors: int
    last_request_at: datetime | None
    last_success_at: datetime | None
    last_error_at: datetime | None
    last_error: str | None
    last_status: int | None
    last_latency_ms: float | None


class RuleFreshness(BaseModel):
    country: str
    name: str
    tax_name: str
    verified_on: date
    review_due_on: date
    source_name: str
    source_url: str


class TaxRuleFreshness(BaseModel):
    review_after_days: int
    rules: int
    countries: int
    stale_count: int = Field(description="Rules not re-checked within review_after_days")
    oldest_verified_on: date | None
    newest_verified_on: date | None
    stale: list[RuleFreshness]
    due_within_30_days: list[RuleFreshness]
    eu_note: str


class SourcesResponse(BaseModel):
    backend_started_at: datetime
    now: datetime
    sources: list[SourceStatus]
    tax_rules: TaxRuleFreshness
    seed_version: str
    seeded_at: str
    notes: list[str]


class ProbeResult(BaseModel):
    id: str
    name: str
    ok: bool
    latency_ms: float
    detail: str
    data_date: date | None = Field(default=None, description="Date of the data the source returned, if it has one")
    age_days: int | None = None
    freshness: Literal["current", "older_than_expected"] | None = None
    freshness_rule: str | None = None
    error: str | None = None


class CheckResponse(BaseModel):
    checked_at: datetime
    all_ok: bool
    results: list[ProbeResult]
    notes: list[str]
