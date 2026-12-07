"""Request/response shapes for POST /api/total-cost/calculate."""

from datetime import date
from datetime import date as Date  # alias: a field below is itself called "date"
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.currency import ConversionResponse, SourceInfo
from app.services.conversion import MAX_AMOUNT


class TotalCostRequest(BaseModel):
    # Only official rates are used: unknown fields (e.g. an old "manual_tax_rate") are refused.
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(gt=0, le=MAX_AMOUNT, decimal_places=8, examples=["1000"])
    from_country: str = Field(min_length=2, max_length=2, examples=["US"])
    to_country: str = Field(min_length=2, max_length=2, examples=["DE"])
    date: Date | None = Field(default=None, description="Optional historical date")


class CountryRef(BaseModel):
    code: str
    name: str


class TaxBlock(BaseModel):
    status: Literal["verified", "unavailable"] = Field(
        description="verified = official source; unavailable = no official rate, so no tax is calculated "
        "(no estimate or user-typed rate is ever used)"
    )
    tax_name: str = Field(examples=["VAT"])
    country: CountryRef
    rate: Decimal | None = Field(description="Rate in percent (v)")
    rate_type: str | None = Field(default=None, examples=["standard"])
    taxable_amount: Decimal | None = Field(description="B, the converted amount")
    tax_amount: Decimal | None = Field(description="T = B × v / 100, rounded")
    tax_amount_unrounded: Decimal | None = None
    currency: str
    formula: str = "T = B × v / 100"
    calculation: str | None = None
    rate_situation_date: date | None = Field(
        default=None, description="Date for which the rate was requested"
    )
    rate_record_date: date | None = Field(
        default=None, description="Date of the source record that holds the rate"
    )
    retrieved_at: datetime | None = None
    source: SourceInfo | None = None
    source_type: Literal["live_api", "official_rule"] | None = Field(
        default=None,
        description="live_api = fetched now from an official API; official_rule = database rule "
        "checked by GlobeTax against an official publication",
    )
    effective_from: date | None = Field(default=None, description="Date the rate took effect, if known")
    verified_on: date | None = Field(default=None, description="When GlobeTax last checked a stored rule")
    valid_until: date | None = Field(default=None, description="Last date a temporary rate is confirmed for")
    stale: bool = Field(default=False, description="True if a stored rule is overdue for re-checking")
    coverage: Literal["complete", "partial"] | None = Field(
        default=None, description="partial = other taxes or product-dependent rates may also apply"
    )
    coverage_note: str | None = None
    reduced_rates: list[Decimal] = Field(default_factory=list)
    special_regimes: list[str] = Field(default_factory=list)
    source_comment: str | None = None
    reason: str | None = Field(default=None, description="Why no verified tax could be calculated")


class TotalBlock(BaseModel):
    amount: Decimal
    currency: str
    includes_tax: bool
    formula: str
    calculation: str


class TotalCostResponse(BaseModel):
    from_country: CountryRef
    to_country: CountryRef
    conversion: ConversionResponse
    converted: bool = Field(
        default=True,
        description="False if the destination currency has no exchange rate: tax is then "
        "calculated on the original amount, in the original currency",
    )
    tax: TaxBlock
    total: TotalBlock
    assumptions: list[str]
    disclaimer: str
