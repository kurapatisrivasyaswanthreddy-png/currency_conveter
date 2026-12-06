"""Currency conversion shared by /api/convert and /api/total-cost/calculate."""

import logging
from datetime import date, datetime, timezone
from decimal import Decimal

from app.core.errors import GlobeTaxError, InvalidCurrencyError, InvalidRequestError
from app.schemas.currency import ConversionResponse, RoundingInfo, SourceInfo
from app.services import market_rates, money
from app.services.frankfurter import SOURCE_DESCRIPTION, SOURCE_NAME, SOURCE_URL, FrankfurterClient
from app.services.market_rates import MarketRatesClient

logger = logging.getLogger("globetax.conversion")

# The ECB reference-rate series that Frankfurter serves starts on this date.
EARLIEST_RATE_DATE = date(1999, 1, 4)
MAX_AMOUNT = Decimal("1000000000000000")  # 1e15, a sanity limit


def frankfurter_source() -> SourceInfo:
    return SourceInfo(name=SOURCE_NAME, url=SOURCE_URL, description=SOURCE_DESCRIPTION)


def validate_date(on_date: date | None) -> None:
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


def plain(value: Decimal) -> str:
    """Decimal as plain text without exponent notation (for explanations)."""
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def market_source() -> SourceInfo:
    return SourceInfo(
        name=market_rates.SOURCE_NAME, url=market_rates.SOURCE_URL, description=market_rates.SOURCE_DESCRIPTION
    )


async def supported_currencies(
    client: FrankfurterClient, market: MarketRatesClient | None
) -> tuple[set[str], set[str]]:
    """(ECB currencies, market-only currencies). If the market source is down, the second set is empty."""
    ecb_map, _ = await client.get_currencies()
    ecb = set(ecb_map)
    if market is None:
        return ecb, set()
    try:
        return ecb, await market.get_currencies() - ecb
    except GlobeTaxError as exc:
        logger.warning("Market-rate source unavailable: %s", exc.message)
        return ecb, set()


async def perform_conversion(
    client: FrankfurterClient,
    src: str,
    dst: str,
    amount: Decimal,
    on_date: date | None,
    market: MarketRatesClient | None = None,
) -> ConversionResponse:
    """Convert with ECB reference rates when both currencies have one, else with market rates."""
    validate_date(on_date)
    ecb_map, _ = await client.get_currencies()
    ecb = set(ecb_map)
    use_market = False
    if not (src in ecb and dst in ecb):
        if market is None:
            await client.ensure_supported(src, dst)  # raises a clear "unsupported" error
        market_set = (await market.get_currencies()) | ecb if market else ecb
        missing = [c for c in (src, dst) if c not in market_set]
        if missing:
            raise InvalidCurrencyError(
                f"No exchange-rate source for: {', '.join(missing)}.", details={"unsupported": missing}
            )
        use_market = src != dst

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
    elif use_market:
        result = await market.get_rates(src, on_date)  # type: ignore[union-attr]
        if dst not in result.rates:
            raise InvalidRequestError(
                f"The market-rate provider did not return a {src}→{dst} rate.",
                details={"from": src, "to": dst},
            )
        rate = result.rates[dst]
        rate_date = result.rate_date
        retrieved_at = result.retrieved_at
        notes.append(
            f"The European Central Bank does not publish a {src}→{dst} rate, so a daily market rate "
            "from currency-api was used. It is indicative, not an official reference rate."
        )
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
        calculation=f"{plain(amount)} × {plain(rate)} = {plain(unrounded)}",
        rounding=RoundingInfo(
            decimals=places, method=money.ROUNDING_METHOD, minor_units_verified=verified
        ),
        requested_date=on_date,
        rate_date=rate_date,
        retrieved_at=retrieved_at,
        source=market_source() if use_market else frankfurter_source(),
        rate_kind="market" if use_market else ("same_currency" if src == dst else "central_bank_reference"),
        notes=notes,
    )
