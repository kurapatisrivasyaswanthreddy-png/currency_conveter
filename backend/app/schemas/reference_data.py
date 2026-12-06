"""Response shapes for the Phase 3 country / tax-rule database endpoints."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.currency import CountryCurrency
from app.schemas.total_cost import CountryRef


class SourceRef(BaseModel):
    name: str
    url: str


class OtherRateOut(BaseModel):
    rate: Decimal = Field(description="Exact rate in percent")
    label: str = Field(description="What the rate applies to, as described by the source")


class TaxRuleOut(BaseModel):
    id: int | None
    country: CountryRef
    tax_name: str = Field(examples=["GST"])
    kind: Literal["standard", "none"] = Field(description="standard rate, or no national VAT/GST")
    rate: Decimal | None = Field(description="Exact rate in percent, as published (null for kind=none)")
    effective_from: date | None
    valid_until: date | None = Field(description="Last day of a temporary rate (null = open-ended)")
    coverage: Literal["complete", "partial"]
    note: str
    other_rates: list["OtherRateOut"] = Field(
        default_factory=list, description="Reduced / zero / higher rates stated by the same source"
    )
    status: Literal["verified"] = Field(description="Every stored rule was checked against an official source")
    in_force: bool = Field(description="True if the rule applies on the requested date")
    stale: bool = Field(description="True if not re-checked within the review period")
    verified_on: date
    source: SourceRef


class TaxRulesResponse(BaseModel):
    on_date: date = Field(description="Date used for in_force")
    count: int
    countries: int = Field(description="Countries with at least one stored rule")
    review_after_days: int
    rules: list[TaxRuleOut]
    eu_note: str


class CountryProfile(BaseModel):
    code: str
    name: str
    iso_name: str | None
    currencies: list[CountryCurrency]
    rate_currency: str | None = Field(description="Currency GlobeTax converts with")
    rate_source: Literal["ecb", "market"] | None
    tax_source: Literal["eu_tedb", "official_rule", "no_national_tax"] | None
    tax_summary: str = Field(description="Plain-language explanation of where the tax rate comes from")
    current_rule: TaxRuleOut | None = Field(description="Stored rule in force today (non-EU)")
    rule_history: list[TaxRuleOut] = Field(description="All stored rules for the country, oldest first")


class DataSourceOut(BaseModel):
    id: int
    name: str
    url: str
    kind: Literal["standard", "official_publication", "live_api"]
    published: str | None
    version: str | None
    tax_rules: int = Field(description="Number of stored tax rules that cite this source")


class DataSourcesResponse(BaseModel):
    count: int
    sources: list[DataSourceOut]


class DatabaseStatus(BaseModel):
    backend: str = Field(examples=["sqlite"])
    url: str = Field(description="Database URL with any password hidden")
    schema_revision: str | None = Field(description="Alembic migration the database is at")
    seed_version: str = Field(description="SHA-256 of the seed files loaded")
    seeded_at: str
    seed_files: list[str]
    counts: dict[str, int]
