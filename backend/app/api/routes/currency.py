"""Currency endpoints:

    GET /api/countries        countries with their ISO 4217 currencies
    GET /api/currencies      list of supported currencies
    GET /api/exchange-rates   latest (or historical) rates for a base currency
    GET /api/convert          convert an amount, with a full calculation breakdown
"""

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_frankfurter, normalize_code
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
    RoundingInfo,
    SourceInfo,
)
from app.services import money
from app.services.countries import load_country_data, pick_rate_currency
from app.services.frankfurter import (
    SOURCE_DESCRIPTION,
    SOURCE_NAME,
    SOURCE_URL,
    FrankfurterClient,
)

router = APIRouter(tags=["Currency"])

# The ECB reference-rate series that Frankfurter serves starts on this date.
EARLIEST_RATE_DATE = date(1999, 1, 4)
MAX_AMOUNT = Decimal("1000000000000000")  # 1e15, a sanity limit


def _source() -> SourceInfo:
    return SourceInfo(name=SOURCE_NAME, url=SOURCE_URL, description=SOURCE_DESCRIPTION)


def _validate_date(on_date: date | None) -> None:
    if on_date is None:
        return
    today = datetime.now(timezone.utc).date()
    if on_date > today:
        raise InvalidRequestError(
            "The date cannot be in the future.", details={"date": on_date.isoformat()}
        )
    if on_date < EARLIEST_RATE_DATE:
        raise InvalidRequestError(
            f"Reference rates are available from {EARLIEST_RATE_DATE.isoformat()} onwards.",
            details={"date": on_date.isoformat()},
        )


def _plain(value: Decimal) -> str:
    """Decimal as plain text without exponent notation (for explanations)."""
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


@router.get("/countries", response_model=CountriesResponse, summary="List countries and their currencies")
async def list_countries(
    client: FrankfurterClient = Depends(get_frankfurter),
) -> CountriesResponse:
    data = load_country_data()
    supported_map, _ = await client.get_currencies()
    supported = set(supported_map)

    items: list[Country] = []
    for c in data["countries"]:
        rate_currency = pick_rate_currency(c["currencies"], supported)
        codes = [cur["code"] for cur in c["currencies"]]
        note = None
        if rate_currency is None:
            note = f"No exchange-rate source yet for {', '.join(codes)}."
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
                note=note,
            )
        )

    meta = data["meta"]
    return CountriesResponse(
        count=len(items),
        available_count=sum(1 for i in items if i.rate_available),
        countries=items,
        sources=[
            DataSourceRef(
                name=s["name"], url=s["url"], published=s.get("published"), version=s.get("version")
            )
            for s in meta["sources"]
        ]
        + [DataSourceRef(name=SOURCE_NAME, url=SOURCE_URL)],
        data_generated_at=meta["generated_at"],
    )


@router.get("/currencies",response_model=CurrenciesResponse, summary="List supported currencies")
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
        count=len(items), currencies=items, retrieved_at=retrieved_at, source=_source()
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
    _validate_date(on_date)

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
        source=_source(),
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
) -> ConversionResponse:
    src = normalize_code(from_currency, "from")
    dst = normalize_code(to_currency, "to")
    _validate_date(on_date)
    await client.ensure_supported(src, dst)

    notes: list[str] = []
    places, verified = money.minor_units(dst)
    if not verified:
        notes.append(
            f"{dst} is not in GlobeTax's ISO 4217 table; {places} decimal places were assumed."
        )

    if src == dst:
        rate = Decimal(1)
        rate_date = None
        retrieved_at = datetime.now(timezone.utc)
        notes.append("Source and target currency are the same, so the rate is exactly 1.")
    else:
        result = await client.get_rates(src, [dst], on_date)
        if dst not in result.rates:
            raise InvalidRequestError(
                f"The provider did not return a {src}→{dst} rate.",
                details={"from": src, "to": dst},
            )
        rate = result.rates[dst]
        rate_date = result.rate_date
        retrieved_at = result.retrieved_at
        if on_date and rate_date != on_date:
            notes.append(
                f"No rate was published on {on_date.isoformat()} (weekend or holiday); "
                f"the closest earlier published rate from {rate_date.isoformat()} was used."
            )

    unrounded = money.convert_amount(amount, rate)
    rounded = money.round_to_currency(unrounded, dst)

    return ConversionResponse(
        from_currency=src,
        to_currency=dst,
        amount=amount,
        rate=rate,
        inverse_rate=money.inverse_rate(rate),
        converted_amount=rounded,
        converted_amount_unrounded=unrounded,
        formula="C = A × R",
        calculation=f"{_plain(amount)} × {_plain(rate)} = {_plain(unrounded)}",
        rounding=RoundingInfo(
            decimals=places, method=money.ROUNDING_METHOD, minor_units_verified=verified
        ),
        requested_date=on_date,
        rate_date=rate_date,
        retrieved_at=retrieved_at,
        source=_source(),
        notes=notes,
    )
