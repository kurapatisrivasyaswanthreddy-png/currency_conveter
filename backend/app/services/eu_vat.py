"""Client for the European Commission's Taxes in Europe Database (TEDB) VAT service.

Official, free, no API key. Covers the 27 EU member states only.
Service description: https://ec.europa.eu/taxation_customs/tedb/
SOAP endpoint:      https://ec.europa.eu/taxation_customs/tedb/ws/

What we take from it, per country and date:
  * the standard VAT rate (the main one, not regional or import-specific entries),
  * the date of the TEDB record that holds that rate,
  * the reduced rates that exist (informational; they depend on the product),
  * any comment the Commission attached to the standard rate.
"""

import logging
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from html import unescape

import httpx

from app.core.errors import UpstreamDataError, UpstreamTimeoutError, UpstreamUnavailableError

logger = logging.getLogger("globetax.tedb")

SOURCE_NAME = "European Commission – Taxes in Europe Database (TEDB)"
SOURCE_URL = "https://ec.europa.eu/taxation_customs/tedb/"
SOURCE_DESCRIPTION = (
    "Official VAT rates reported by EU member states to the European Commission, "
    "retrieved live from the TEDB VAT retrieval web service."
)

# EU membership (ISO 3166-1 alpha-2). TEDB uses "EL" for Greece.
EU_MEMBER_STATES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE",
    "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}
_TEDB_CODE = {"GR": "EL"}

_NS = "urn:ec.europa.eu:taxud:tedb:services:v1:IVatRetrievalService:types"
_SOAP_ACTION = "urn:ec.europa.eu:taxud:tedb:services:v1:VatRetrievalService/RetrieveVatRates"
# Standard-rate entries whose comment starts like "VAT - Import - " or
# "VAT - Canary Islands - " describe a special regime or region, not the main rate.
_SPECIAL_REGIME = re.compile(r"^\s*VAT\s*-\s*[^-]+-")


def covers(country: str) -> bool:
    return country.upper() in EU_MEMBER_STATES


@dataclass(frozen=True)
class VatRates:
    country: str
    situation_on: date  # the date we asked about
    standard_rate: Decimal
    record_date: date | None  # date of the TEDB record holding the rate
    reduced_rates: list[Decimal]
    comment: str | None
    special_regimes: list[str]  # e.g. "Canary Islands: 7%"
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def _q(tag: str) -> str:
    return f"{{{_NS}}}{tag}"


def _clean(text: str | None, limit: int = 400) -> str | None:
    if not text:
        return None
    plain = re.sub(r"<[^>]+>", " ", unescape(text))
    plain = re.sub(r"\s+", " ", plain).strip()
    if not plain:
        return None
    return plain if len(plain) <= limit else plain[: limit - 1].rstrip() + "…"


def _decimal(text: str | None) -> Decimal | None:
    if text is None:
        return None
    try:
        return Decimal(text.strip())
    except InvalidOperation:
        return None


def parse_response(xml_text: str, country: str, situation_on: date) -> VatRates:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise UpstreamDataError("The EU VAT database returned invalid XML.") from exc

    tedb_code = _TEDB_CODE.get(country, country)
    main: list[tuple[Decimal, date | None, str | None]] = []
    special: list[str] = []
    reduced: set[Decimal] = set()

    for res in root.iter(_q("vatRateResults")):
        if res.findtext(_q("memberState")) != tedb_code:
            continue
        rate_type = res.findtext(_q("type"))
        value_type = res.findtext(f"{_q('rate')}/{_q('type')}")
        value = _decimal(res.findtext(f"{_q('rate')}/{_q('value')}"))
        raw_comment = res.findtext(_q("comment")) or ""
        situation = res.findtext(_q("situationOn")) or ""
        record_date = date.fromisoformat(situation[:10]) if len(situation) >= 10 else None

        if rate_type == "STANDARD" and value_type == "DEFAULT" and value is not None:
            if _SPECIAL_REGIME.match(raw_comment):
                label = _clean(raw_comment.split("-")[1], 60) or "special regime"
                special.append(f"{label}: {value.normalize()}%")
            else:
                main.append((value, record_date, _clean(raw_comment)))
        elif rate_type == "REDUCED" and value_type in ("REDUCED_RATE", "SUPER_REDUCED_RATE", "PARKING_RATE"):
            if value is not None and value > 0:
                reduced.add(value)

    distinct = {v for v, _, _ in main}
    if not distinct:
        raise UpstreamDataError(f"The EU VAT database returned no standard VAT rate for {country}.")
    if len(distinct) > 1:
        raise UpstreamDataError(
            f"The EU VAT database returned several different standard rates for {country} "
            f"({', '.join(str(v.normalize()) for v in sorted(distinct))}); GlobeTax will not guess."
        )

    rate, record_date, comment = main[0]
    return VatRates(
        country=country,
        situation_on=situation_on,
        standard_rate=rate,
        record_date=record_date,
        reduced_rates=sorted(reduced),
        comment=comment,
        special_regimes=sorted(set(special)),
    )


class TedbClient:
    def __init__(
        self,
        url: str,
        timeout_seconds: float = 20.0,
        cache_ttl_seconds: int = 6 * 3600,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = url
        self._client = httpx.AsyncClient(timeout=timeout_seconds, transport=transport)
        self._ttl = cache_ttl_seconds
        self._cache: dict[tuple[str, date], tuple[float, VatRates]] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_vat_rates(self, country: str, situation_on: date) -> VatRates:
        country = country.upper()
        key = (country, situation_on)
        cached = self._cache.get(key)
        if cached and time.monotonic() - cached[0] < self._ttl:
            return cached[1]

        tedb_code = _TEDB_CODE.get(country, country)
        body = (
            '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" '
            'xmlns:urn="urn:ec.europa.eu:taxud:tedb:services:v1:IVatRetrievalService" '
            f'xmlns:urn1="{_NS}"><soapenv:Header/><soapenv:Body><urn:retrieveVatRatesReqMsg>'
            f"<urn1:memberStates><urn1:isoCode>{tedb_code}</urn1:isoCode></urn1:memberStates>"
            f"<urn1:situationOn>{situation_on.isoformat()}</urn1:situationOn>"
            "</urn:retrieveVatRatesReqMsg></soapenv:Body></soapenv:Envelope>"
        )
        started = time.perf_counter()
        try:
            response = await self._client.post(
                self._url,
                content=body,
                headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": _SOAP_ACTION},
            )
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("The EU VAT database did not respond in time.") from exc
        except httpx.RequestError as exc:
            raise UpstreamUnavailableError("Could not reach the EU VAT database.") from exc

        logger.info(
            "TEDB %s %s -> %s (%.0f ms)",
            tedb_code, situation_on, response.status_code, (time.perf_counter() - started) * 1000,
        )
        if response.status_code != 200:
            raise UpstreamUnavailableError(
                f"The EU VAT database returned an error (HTTP {response.status_code})."
            )

        rates = parse_response(response.text, country, situation_on)
        self._cache[key] = (time.monotonic(), rates)
        return rates
