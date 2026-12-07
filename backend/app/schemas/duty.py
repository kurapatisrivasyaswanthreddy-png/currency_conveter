"""Request/response shapes for Phase 5: import duty and HS codes (/api/tariff, /api/import-duty)."""

from datetime import date
from datetime import date as Date  # alias: a field below is itself called "date"
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.currency import ConversionResponse, SourceInfo
from app.schemas.total_cost import CountryRef
from app.schemas.vat import Step
from app.services.conversion import MAX_AMOUNT


class TariffHitOut(BaseModel):
    code: str = Field(examples=["6109100010"])
    description: str


class TariffSearchResponse(BaseModel):
    destination: CountryRef
    query: str
    count: int
    results: list[TariffHitOut]
    source: SourceInfo


class MeasureOut(BaseModel):
    kind: Literal["third_country", "preferential", "additional", "vat", "general", "special", "other"]
    expression: str = Field(description="Exactly as published by the official source")
    rate: Decimal | None = Field(description="Percent, only when the expression is a plain ad-valorem rate")
    area: str | None = None
    applies_to_origin: bool | None = None
    note: str | None = None


class TariffLineOut(BaseModel):
    destination: CountryRef
    code: str
    description: str
    measures: list[MeasureOut]
    source: SourceInfo
    page_url: str = Field(description="Official page for this code")
    retrieved_at: datetime
    as_of: date | None
    footnotes: list[str]
    coverage_notes: list[str]


class ImportDutyRequest(BaseModel):
    # Only official tariffs are used: unknown fields (e.g. an old "manual_duty_rate") are refused.
    model_config = ConfigDict(extra="forbid")

    destination: str = Field(min_length=2, max_length=2, examples=["GB"], description="Importing country")
    origin: str = Field(min_length=2, max_length=2, examples=["CN"], description="Country the goods come from")
    hs_code: str = Field(min_length=4, max_length=20, examples=["6109100010"])
    customs_value: Decimal = Field(gt=0, le=MAX_AMOUNT, decimal_places=8, examples=["1000"])
    value_currency: str | None = Field(
        default=None, min_length=3, max_length=3,
        description="Currency of customs_value (default: the destination's currency). Converted if different",
    )
    claim_preference: bool = Field(
        default=False, description="Use a preferential rate for the origin, if the official tariff has one"
    )
    date: Date | None = Field(default=None, description="Tariff on this date (UK only; default today)")


class ImportVat(BaseModel):
    rate: Decimal
    base: Decimal = Field(description="Customs value + duty")
    amount: Decimal
    amount_unrounded: Decimal
    source: SourceInfo


class ImportDutyResponse(BaseModel):
    destination: CountryRef
    origin: CountryRef
    status: Literal["calculated", "not_calculated"] = Field(
        description="calculated = official ad-valorem rate applied; not_calculated = the official duty "
        "is specific/compound (shown, not converted)"
    )
    tariff: TariffLineOut
    currency: str
    customs_value: Decimal = Field(description="V, in the destination currency")
    conversion: ConversionResponse | None = None
    duty_measure: MeasureOut | None = Field(description="The measure GlobeTax applied")
    duty_rate: Decimal | None
    duty_amount: Decimal | None
    duty_unrounded: Decimal | None
    import_vat: ImportVat | None
    total_taxes: Decimal | None = Field(description="Duty + import VAT")
    landed_value: Decimal | None = Field(description="V + duty + import VAT")
    steps: list[Step]
    notes: list[str]
    assumptions: list[str]
    disclaimer: str
