"""Currency endpoints:

    GET /api/countries        countries with their ISO 4217 currencies and tax coverage
    GET /api/currencies       list of supported currencies
    GET /api/exchange-rates   latest (or historical) rates for a base currency
    GET /api/convert          convert an amount, with a full calculation breakdown
"""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_frankfurter, get_market, normalize_code
from app.core.errors import InvalidRequestError
from app.schemas.currency import (
    ConversionResponse,
    CountriesResponse,
    Country,
    CountryCurrency,
    CurrenciesResponse,
    Currency,
    DataSourceRef,
    ExchangeRatesResponse,
    RateItem,
)
from app.services import eu_vat, market_rates, money, tax_rules
from app.services.conversion import (
    MAX_AMOUNT,
    frankfurter_source,
    perform_conversion,
    supported_currencies,
    validate_date,
)
from app.services.market_rates import MarketRatesClient
from app.services.countries import load_country_data, pick_rate_currency
from app.services.frankfurter import SOURCE_NAME, SOURCE_URL, FrankfurterClient

router = APIRouter(tags=["Currency"])


def _tax_source(country: str) -> str | None:
    """eu_tedb (live EU API), official_rule, reference (PwC), no_national_tax, or None."""
    if eu_vat.covers(country):
        return "eu_tedb"
    rule = tax_rules.get_rule(country)
    if rule is None:
        return None
    if rule.kind == "none":
        return "no_national_tax"
    return "reference" if rule.tier == "reference" else "official_rule"


@router.get("/countries", response_model=CountriesResponse, summary="List countries and their currencies")
async def list_countries(
    client: FrankfurterClient = Depends(get_frankfurter),
    market: MarketRatesClient = Depends(get_market),
) -> CountriesResponse:
    data = load_country_data()
    ecb, market_only = await supported_currencies(client, market)

    items: list[Country] = []
    for c in data["countries"]:
        # Prefer a currency with an ECB reference rate; fall back to market rates.
        rate_currency = pick_rate_currency(c["currencies"], ecb) or pick_rate_currency(
            c["currencies"], market_only
        )
        rate_source = None if rate_currency is None else ("ecb" if rate_currency in ecb else "market")
        codes = [cur["code"] for cur in c["currencies"]]
        note = None
        if rate_currency is None:
            note = f"No exchange-rate source yet for {', '.join(codes)}; tax is shown in the original currency."
        elif len(codes) > 1:
            others = ", ".join(x for x in codes if x != rate_currency)
            note = f"Also uses {others}; conversion uses {rate_currency}."
        items.append(
            Country(
                code=c["code"],
                name=c["name"],
                currencies=[CountryCurrency(**cur) for cur in c["currencies"]],
                rate_currency=rate_currency,
                rate_available=rate_currency is not None,
                rate_source=rate_source,
                tax_source=_tax_source(c["code"]),
                note=note,
            )
        )

    meta = data["meta"]
    return CountriesResponse(
        count=len(items),
        available_count=sum(1 for i in items if i.rate_available),
        tax_verified_count=sum(1 for i in items if i.tax_source in ("eu_tedb", "official_rule")),
        tax_reference_count=sum(1 for i in items if i.tax_source == "reference"),
        market_rate_count=sum(1 for i in items if i.rate_source == "market"),
        countries=items,
        sources=[
            DataSourceRef(
                name=s["name"], url=s["url"], published=s.get("published"), version=s.get("version")
            )
            for s in meta["sources"]
        ]
        + [
            DataSourceRef(name=SOURCE_NAME, url=SOURCE_URL),
            DataSourceRef(name=market_rates.SOURCE_NAME, url=market_rates.SOURCE_URL),
            DataSourceRef(name=eu_vat.SOURCE_NAME, url=eu_vat.SOURCE_URL),
            DataSourceRef(name=tax_rules.REFERENCE_SOURCE_NAME, url=tax_rules.REFERENCE_SOURCE_URL),
        ],
        data_generated_at=meta["generated_at"],
    )


@router.get("/currencies", response_model=CurrenciesResponse, summary="List supported currencies")
async def list_currencies(
    client: FrankfurterClient = Depends(get_frankfurter),
) -> CurrenciesResponse:
    currencies, retrieved_at = await client.get_currencies()
    items = []
    for code, name in sorted(currencies.items()):
        places, verified = money.minor_units(code)
        items.append(
            Currency(code=code, name=name, minor_units=places, minor_units_verified=verified)
        )
    return CurrenciesResponse(
        count=len(items), currencies=items, retrieved_at=retrieved_at, source=frankfurter_source()
    )


@router.get(
    "/exchange-rates",
    response_model=ExchangeRatesResponse,
    summary="Reference exchange rates for a base currency",
)
async def exchange_rates(
    base: str = Query("EUR", description="Base currency code, e.g. USD"),
    symbols: str | None = Query(
        None, description="Optional comma-separated target codes, e.g. EUR,GBP,INR"
    ),
    on_date: date | None = Query(None, alias="date", description="Historical date (YYYY-MM-DD)"),
    client: FrankfurterClient = Depends(get_frankfurter),
) -> ExchangeRatesResponse:
    base_code = normalize_code(base, "base")
    targets: list[str] = []
    if symbols:
        targets = [normalize_code(s, "symbols") for s in symbols.split(",") if s.strip()]
        targets = [t for t in dict.fromkeys(targets) if t != base_code]  # dedupe, drop base
    validate_date(on_date)

    currencies = await client.ensure_supported(base_code, *targets)
    if symbols and not targets:
        raise InvalidRequestError("Choose at least one target currency different from the base.")

    result = await client.get_rates(base_code, targets or None, on_date)
    items = [
        RateItem(currency=code, name=currencies.get(code), rate=rate)
        for code, rate in sorted(result.rates.items())
    ]
    return ExchangeRatesResponse(
        base=result.base,
        rate_date=result.rate_date,
        retrieved_at=result.retrieved_at,
        rates=items,
        source=frankfurter_source(),
    )


@router.get("/convert", response_model=ConversionResponse, summary="Convert an amount")
async def convert(
    from_currency: str = Query(..., alias="from", description="Currency to convert from, e.g. USD"),
    to_currency: str = Query(..., alias="to", description="Currency to convert to, e.g. EUR"),
    amount: Decimal = Query(
        ...,
        gt=0,
        le=MAX_AMOUNT,
        decimal_places=8,
        description="Amount to convert (A). Positive, at most 8 decimal places.",
    ),
    on_date: date | None = Query(
        None, alias="date", description="Optional historical date (YYYY-MM-DD)"
    ),
    client: FrankfurterClient = Depends(get_frankfurter),
    market: MarketRatesClient = Depends(get_market),
) -> ConversionResponse:
    src = normalize_code(from_currency, "from")
    dst = normalize_code(to_currency, "to")
    return await perform_conversion(client, src, dst, amount, on_date, market)
