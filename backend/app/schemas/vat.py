"""Request/response shapes for the Phase 4 VAT/GST calculator (/api/vat/...)."""

from datetime import date
from datetime import date as Date  # alias: a field below is itself called "date"
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.currency import CountryCurrency, SourceInfo
from app.schemas.total_cost import CountryRef
from app.services.conversion import MAX_AMOUNT


class RateOption(BaseModel):
    rate: Decimal = Field(description="Exact rate in percent")
    kind: Literal["standard", "other"]
    label: str


class VatRatesResponse(BaseModel):
    country: CountryRef
    on_date: date = Field(description="Date the rates apply to")
    status: Literal["verified", "no_national_tax", "unavailable"] = Field(
        description="verified = official rate known; no_national_tax = the official source says there "
        "is none; unavailable = GlobeTax has no verified rate (it never estimates one)"
    )
    tax_name: str | None = Field(examples=["VAT"])
    standard_rate: Decimal | None
    options: list[RateOption] = Field(
        description="Standard rate first, then the other official rates (reduced / zero / higher)"
    )
    currencies: list[CountryCurrency]
    default_currency: str | None = Field(description="Currency used when none is chosen")
    source: SourceInfo | None = None
    source_type: Literal["live_api", "official_rule"] | None = None
    rate_record_date: date | None = Field(default=None, description="TEDB record date (EU)")
    retrieved_at: datetime | None = None
    effective_from: date | None = None
    valid_until: date | None = None
    verified_on: date | None = None
    stale: bool = False
    coverage: Literal["complete", "partial"] | None = None
    note: str | None = None
    special_regimes: list[str] = Field(default_factory=list)
    reason: str | None = Field(default=None, description="Why no verified rate can be used")


class VatCalculateRequest(BaseModel):
    country: str = Field(min_length=2, max_length=2, examples=["DE"])
    amount: Decimal = Field(gt=0, le=MAX_AMOUNT, decimal_places=8, examples=["100"])
    mode: Literal["add", "remove"] = Field(
        default="add",
        description="add = amount is a net price, tax is added; remove = amount already includes tax, "
        "tax is taken out",
    )
    rate_choice: Literal["standard", "other", "custom"] = Field(
        default="standard",
        description="standard = official standard rate; other = one of the official other rates "
        "(give it in `rate`); custom = a rate you type (labelled unverified)",
    )
    rate: Decimal | None = Field(
        default=None, ge=0, le=100, decimal_places=4,
        description="Required for rate_choice other / custom: the rate in percent",
    )
    currency: str | None = Field(
        default=None, min_length=3, max_length=3,
        description="One of the country's currencies (default: its main currency)",
    )
    date: Date | None = Field(default=None, description="Date for the rate (default today)")


class Step(BaseModel):
    title: str
    formula: str
    calculation: str


class VatCalculateResponse(BaseModel):
    country: CountryRef
    mode: Literal["add", "remove"]
    currency: str
    minor_units: int = Field(description="Decimal places of the currency (ISO 4217)")
    status: Literal["verified", "user_entered"] = Field(
        description="verified = official rate; user_entered = rate typed by the user, not verified"
    )
    tax_name: str
    rate: Decimal
    rate_label: str
    net: Decimal = Field(description="N, price without tax")
    tax: Decimal = Field(description="T, rounded to the currency's minor units (half up)")
    gross: Decimal = Field(description="G = N + T, price including tax")
    tax_unrounded: Decimal = Field(description="T before rounding, exact")
    net_unrounded: Decimal | None = Field(
        default=None, description="remove mode: G × 100 / (100 + v) before rounding, exact"
    )
    steps: list[Step]
    rates: VatRatesResponse
    assumptions: list[str]
    disclaimer: str
