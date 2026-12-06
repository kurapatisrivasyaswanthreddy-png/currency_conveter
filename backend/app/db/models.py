"""Database tables.

    data_sources        where every stored fact came from (name, URL, kind)
    currencies          ISO 4217 currencies with their minor units (decimal places)
    countries           ISO 3166-1 countries and territories
    country_currencies  which currencies each country uses (in ISO order)
    tax_rules           national VAT/GST rules, each verified against an official source;
                        several rows per country are allowed (rate history: effective_from /
                        valid_until decide which one applies on a given date)
    seed_state          version of the seed files last loaded into the database

Rates are stored as TEXT holding the exact decimal (e.g. "8.1"), never as a float,
so no database can round them.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class ExactDecimal(TypeDecorator):
    """A Decimal stored as its exact text ("19", "8.1"). Works the same on SQLite and PostgreSQL."""

    impl = String(40)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else format(Decimal(value), "f")

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value)


class Base(DeclarativeBase):
    pass


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(500))
    # standard (ISO lists), official_publication (government page), live_api (queried per request)
    kind: Mapped[str] = mapped_column(String(30))
    published: Mapped[str | None] = mapped_column(String(40))
    version: Mapped[str | None] = mapped_column(String(40))
    retrieved_from: Mapped[str | None] = mapped_column(String(500))


class Currency(Base):
    __tablename__ = "currencies"

    code: Mapped[str] = mapped_column(String(3), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    minor_units: Mapped[int | None] = mapped_column(Integer)  # None = "N.A." in ISO 4217


class Country(Base):
    __tablename__ = "countries"

    code: Mapped[str] = mapped_column(String(2), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    iso_name: Mapped[str | None] = mapped_column(String(120))

    currency_links: Mapped[list["CountryCurrency"]] = relationship(
        order_by="CountryCurrency.position", cascade="all, delete-orphan"
    )
    tax_rules: Mapped[list["TaxRule"]] = relationship(cascade="all, delete-orphan")


class CountryCurrency(Base):
    __tablename__ = "country_currencies"

    country_code: Mapped[str] = mapped_column(ForeignKey("countries.code"), primary_key=True)
    currency_code: Mapped[str] = mapped_column(ForeignKey("currencies.code"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)

    currency: Mapped[Currency] = relationship()


class TaxRule(Base):
    __tablename__ = "tax_rules"
    __table_args__ = (
        CheckConstraint("kind IN ('standard', 'none')", name="ck_tax_rules_kind"),
        CheckConstraint("status IN ('verified')", name="ck_tax_rules_status"),
        CheckConstraint(
            "(kind = 'standard' AND rate IS NOT NULL) OR (kind = 'none' AND rate IS NULL)",
            name="ck_tax_rules_rate",
        ),
        CheckConstraint("coverage IN ('complete', 'partial')", name="ck_tax_rules_coverage"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    country_code: Mapped[str] = mapped_column(ForeignKey("countries.code"), index=True)
    tax_name: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(10))
    rate: Mapped[Decimal | None] = mapped_column(ExactDecimal())
    effective_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    coverage: Mapped[str] = mapped_column(String(10))
    note: Mapped[str] = mapped_column(Text, default="")
    # Other official rates as JSON text, rates as exact strings: [{"rate": "2.6", "label": "..."}]
    other_rates: Mapped[str] = mapped_column(Text, default="[]")
    # Only rules checked against an official source are stored. (No estimates, no references.)
    status: Mapped[str] = mapped_column(String(20), default="verified")
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"))
    verified_on: Mapped[date] = mapped_column(Date)

    source: Mapped[DataSource] = relationship()


class SeedState(Base):
    __tablename__ = "seed_state"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
