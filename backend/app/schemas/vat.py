"""Request/response shapes for the Phase 4 VAT/GST calculator (/api/vat/...)."""

from datetime import date
from datetime import date as Date  # alias: a field below is itself called "date"
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.schemas.currency import ConversionResponse, CountryCurrency, SourceInfo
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
    # Only official rates are used: unknown fields (e.g. an old "manual" rate) are refused, not ignored.
    model_config = ConfigDict(extra="forbid")

    to_country: str = Field(
        min_length=2, max_length=2, examples=["DE"],
        validation_alias=AliasChoices("to_country", "country"),
        description="Destination country: its VAT/GST is applied (alias: country)",
    )
    from_country: str | None = Field(
        default=None, min_length=2, max_length=2, examples=["US"],
        description="Source country (where the seller / goods come from). Default: same as to_country "
        "(a domestic sale)",
    )
    amount_currency: str | None = Field(
        default=None, min_length=3, max_length=3,
        description="Currency of the amount you type (default: the source country's currency). If it "
        "differs from the tax currency, the amount is converted first",
    )
    amount: Decimal = Field(gt=0, le=MAX_AMOUNT, decimal_places=8, examples=["100"])
    mode: Literal["add", "remove"] = Field(
        default="add",
        description="add = amount is a net price, tax is added; remove = amount already includes tax, "
        "tax is taken out",
    )
    rate_choice: Literal["standard", "other"] = Field(
        default="standard",
        description="standard = official standard rate; other = one of the official other rates "
        "(give it in `rate`). Only the country's official rates can be used.",
    )
    rate: Decimal | None = Field(
        default=None, ge=0, le=100, decimal_places=4,
        description="Required for rate_choice other: one of the country's official other rates, in percent",
    )
    currency: str | None = Field(
        default=None, min_length=3, max_length=3,
        description="Tax currency: one of the destination country's currencies (default: its main "
        "currency with an exchange rate)",
    )
    date: Date | None = Field(default=None, description="Date for the rate (default today)")


class Step(BaseModel):
    title: str
    formula: str
    calculation: str


class OriginInfo(BaseModel):
    """How the source country treats the sale. Shown for information; its tax is not added."""

    status: Literal["domestic", "export_zero_rated", "not_verified"] = Field(
        description="domestic = same country; export_zero_rated = the source country's official source "
        "states exports are taxed at 0%; not_verified = GlobeTax has no verified rule for this"
    )
    summary: str
    rates: VatRatesResponse | None = Field(default=None, description="Source country's rates (cross-border only)")


class VatCalculateResponse(BaseModel):
    country: CountryRef = Field(description="Destination country (same as to_country)")
    from_country: CountryRef
    to_country: CountryRef
    cross_border: bool
    amount: Decimal = Field(description="Amount as typed")
    amount_currency: str
    conversion: ConversionResponse | None = Field(
        default=None, description="Present when the amount was converted into the tax currency"
    )
    notes: list[str] = Field(default_factory=list)
    origin: OriginInfo
    mode: Literal["add", "remove"]
    currency: str
    minor_units: int = Field(description="Decimal places of the currency (ISO 4217)")
    status: Literal["verified"] = Field(description="Always verified: only official rates are used")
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
