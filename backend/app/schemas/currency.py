"""Response schemas (the exact JSON shapes the API returns).

Decimal fields are serialised as JSON *strings* (e.g. "92.58"), so no precision
is lost between the backend and the browser.
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class SourceInfo(BaseModel):
    name: str = Field(examples=["Frankfurter"])
    url: str = Field(examples=["https://frankfurter.dev/"])
    description: str


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])
    app: str
    version: str
    environment: str
    server_time: datetime
    upstream: dict[str, str] | None = Field(
        default=None, description="Present only when check_upstream=true"
    )


class Currency(BaseModel):
    code: str = Field(examples=["USD"])
    name: str = Field(examples=["United States Dollar"])
    minor_units: int = Field(description="Decimal places used for rounding (ISO 4217)")
    minor_units_verified: bool = Field(
        description="False if the code is not in GlobeTax's ISO 4217 table and 2 was assumed"
    )


class CurrenciesResponse(BaseModel):
    count: int
    currencies: list[Currency]
    retrieved_at: datetime
    source: SourceInfo


class CountryCurrency(BaseModel):
    code: str
    name: str
    minor_units: int | None


class Country(BaseModel):
    code: str = Field(examples=["IN"], description="ISO 3166-1 alpha-2 code")
    name: str = Field(examples=["India"])
    currencies: list[CountryCurrency] = Field(description="Currencies in use (ISO 4217)")
    rate_currency: str | None = Field(
        description="Currency GlobeTax converts with; null if the rate source does not cover it"
    )
    rate_available: bool
    rate_source: str | None = Field(
        default=None, description="ecb (central-bank reference rate), market (fallback) or null"
    )
    tax_source: str | None = Field(
        default=None,
        description="eu_tedb (live EU API), official_rule (stored rule from an official source), "
        "reference (professional reference, PwC), no_national_tax, or null (no source)",
    )
    note: str | None = None


class DataSourceRef(BaseModel):
    name: str
    url: str
    published: str | None = None
    version: str | None = None


class CountriesResponse(BaseModel):
    count: int
    available_count: int
    tax_verified_count: int
    tax_reference_count: int = 0
    market_rate_count: int = 0
    countries: list[Country]
    sources: list[DataSourceRef]
    data_generated_at: str


class RateItem(BaseModel):
    currency: str
    name: str | None = None
    rate: Decimal


class ExchangeRatesResponse(BaseModel):
    base: str
    rate_date: date = Field(description="Date the published reference rates apply to")
    retrieved_at: datetime = Field(description="When GlobeTax fetched the data (UTC)")
    rates: list[RateItem]
    source: SourceInfo


class RoundingInfo(BaseModel):
    decimals: int
    method: str
    minor_units_verified: bool


class ConversionResponse(BaseModel):
    from_currency: str = Field(examples=["USD"])
    to_currency: str = Field(examples=["EUR"])
    amount: Decimal = Field(description="A, the original amount")
    rate: Decimal = Field(description="R, units of to_currency per 1 from_currency")
    inverse_rate: Decimal = Field(description="1 / R, rounded to 6 decimals, for reference")
    converted_amount: Decimal = Field(description="C = A x R, rounded to to_currency minor units")
    converted_amount_unrounded: Decimal = Field(description="C = A x R before rounding")
    formula: str = Field(examples=["C = A × R"])
    calculation: str = Field(examples=["100 × 0.92584 = 92.584"])
    rounding: RoundingInfo
    requested_date: date | None = Field(
        default=None, description="Historical date asked for, if any"
    )
    rate_date: date | None = Field(
        default=None, description="Date the reference rate applies to (null for same-currency)"
    )
    retrieved_at: datetime
    source: SourceInfo
    rate_kind: str = Field(
        default="central_bank_reference",
        description="central_bank_reference (ECB via Frankfurter), market (currency-api fallback) or same_currency",
    )
    notes: list[str] = Field(default_factory=list)
