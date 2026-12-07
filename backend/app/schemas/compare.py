"""Request/response shapes for Phase 9: multi-country comparison (/api/compare)."""

from datetime import date as Date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.total_cost import CountryRef
from app.services.conversion import MAX_AMOUNT


class CompareRequest(BaseModel):
    amount: Decimal = Field(gt=0, le=MAX_AMOUNT, decimal_places=8, examples=["1000"],
                            description="Net price in the source country's currency")
    from_country: str = Field(min_length=2, max_length=2, examples=["US"])
    to_countries: list[str] = Field(min_length=2, max_length=10, examples=[["DE", "GB", "JP"]])
    hs_codes: dict[str, str] = Field(
        default_factory=dict, examples=[{"GB": "6109100010", "US": "6109100004"}],
        description="Optional commodity code per destination (GB, US) to add import duty",
    )
    date: Date | None = None

    @field_validator("to_countries")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        codes = [c.strip().upper() for c in v]
        if len(set(codes)) != len(codes):
            raise ValueError("each destination may appear only once")
        return codes

    @field_validator("hs_codes")
    @classmethod
    def _upper(cls, v: dict[str, str]) -> dict[str, str]:
        return {k.strip().upper(): s.strip() for k, s in v.items() if s and s.strip()}


class CompareRow(BaseModel):
    country: CountryRef
    currency: str | None = Field(description="Currency the destination total is in")
    converted: bool
    rate: Decimal | None = Field(description="R: 1 source-currency unit = R destination units")
    rate_kind: Literal["central_bank_reference", "market", "same_currency"] | None
    rate_date: Date | None
    base: Decimal | None = Field(description="C: the amount converted to the destination currency")
    tax_status: Literal["verified", "no_national_tax", "unavailable", "replaced_by_import_vat"]
    tax_name: str | None
    tax_rate: Decimal | None
    tax_amount: Decimal | None
    tax_source: str | None
    duty_status: Literal["not_requested", "calculated", "not_calculated", "unavailable"]
    duty_code: str | None = None
    duty_rate: Decimal | None = None
    duty_amount: Decimal | None = None
    duty_expression: str | None = None
    import_vat_rate: Decimal | None = None
    import_vat_amount: Decimal | None = None
    total: Decimal | None = Field(description="Total in the destination currency")
    total_in_source: Decimal | None = Field(description="Total ÷ R, in the source currency, for comparing")
    complete: bool = Field(description="True if every requested part was calculated from official data")
    rank: int | None = Field(description="1 = lowest total in the source currency; only complete rows are ranked")
    issues: list[str]


class CompareResponse(BaseModel):
    amount: Decimal
    from_country: CountryRef
    source_currency: str
    date: Date | None
    rows: list[CompareRow]
    ranked: int
    notes: list[str]
    assumptions: list[str]
    disclaimer: str
