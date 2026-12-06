"""US Harmonized Tariff Schedule (USITC), official, free, no API key.

API:  https://hts.usitc.gov/reststop/search?keyword=...   (JSON list of HTS rows)
Page: https://hts.usitc.gov/search?query=...

Each row has: htsno, description, indent, general (column 1 general rate), special (preference
programs), other (column 2 rate), footnotes. 10-digit statistical lines usually carry no rate:
the rate is on the 8-digit line above them, so GlobeTax uses the longest code that is a prefix
of the requested code and has a general rate.
"""

import json
import logging
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import httpx

from app.core.errors import NotFoundError, UpstreamDataError, UpstreamTimeoutError, UpstreamUnavailableError
from app.services.tariffs.common import DutyMeasure, TariffHit, TariffLine, ad_valorem, clean

logger = logging.getLogger("globetax.us_hts")

SOURCE_NAME = "US Harmonized Tariff Schedule (USITC)"
SOURCE_URL = "https://hts.usitc.gov/"
SOURCE_DESCRIPTION = "Official US tariff rates (HTS), retrieved live from the USITC HTS REST service."
PAGE_URL = "https://hts.usitc.gov/search?query={code}"


def _digits(text: str) -> str:
    return "".join(ch for ch in text if ch.isdigit())


def dotted(digits: str) -> str:
    """'61091000' -> '6109.10.00', '6109100004' -> '6109.10.00.04'."""
    parts = [digits[:4], digits[4:6], digits[6:8], digits[8:10]]
    return ".".join(p for p in parts if p)


class UsHtsClient:
    def __init__(
        self,
        base_url: str = "https://hts.usitc.gov/reststop",
        timeout_seconds: float = 20.0,
        cache_ttl_seconds: int = 6 * 3600,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            timeout=timeout_seconds,
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "GlobeTax/0.1 (educational research project)"},
        )
        self._ttl = cache_ttl_seconds
        self._cache: dict[str, tuple[float, list[dict]]] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _search(self, keyword: str) -> list[dict[str, Any]]:
        hit = self._cache.get(keyword)
        if hit and time.monotonic() - hit[0] < self._ttl:
            return hit[1]
        started = time.perf_counter()
        try:
            response = await self._client.get(f"{self._base}/search", params={"keyword": keyword})
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("The US tariff service (USITC) did not respond in time.") from exc
        except httpx.RequestError as exc:
            raise UpstreamUnavailableError("Could not reach the US tariff service (USITC).") from exc
        logger.info("USITC search %r -> %s (%.0f ms)", keyword, response.status_code, (time.perf_counter() - started) * 1000)
        if response.status_code != 200:
            raise UpstreamUnavailableError(f"The US tariff service returned an error (HTTP {response.status_code}).")
        try:
            rows = json.loads(response.text)
        except ValueError as exc:
            raise UpstreamDataError("The US tariff service returned invalid JSON.") from exc
        if not isinstance(rows, list):
            raise UpstreamDataError("Unexpected US tariff service response format.")
        self._cache[keyword] = (time.monotonic(), rows)
        return rows

    async def search(self, query: str) -> list[TariffHit]:
        q = query.strip()
        digits = _digits(q)
        keyword = dotted(digits) if digits and len(digits) >= 4 and len(digits) == len(q.replace(".", "").replace(" ", "")) else q
        rows = await self._search(keyword)
        hits = []
        for r in rows:
            code = _digits(str(r.get("htsno") or ""))
            if len(code) >= 8 and (clean(r.get("general")) or len(code) == 10):
                hits.append(TariffHit(code=code, description=clean(r.get("description"))))
        return hits[:25]

    async def commodity(self, code: str, origin: str | None = None, as_of=None) -> TariffLine:
        digits = _digits(code)
        if len(digits) not in (8, 10):
            raise NotFoundError(
                f"The US tariff needs an 8- or 10-digit HTS code (you gave '{code}'). Search for the product first."
            )
        rows = await self._search(dotted(digits[:8]))
        exact = next((r for r in rows if _digits(str(r.get("htsno") or "")) == digits), None)
        rated = [
            r for r in rows
            if digits.startswith(_digits(str(r.get("htsno") or ""))) and len(_digits(str(r.get("htsno") or ""))) >= 8
            and clean(r.get("general"))
        ]
        if exact is None or not rated:
            raise NotFoundError(f"HTS code {dotted(digits)} was not found in the US tariff schedule.")
        rate_row = max(rated, key=lambda r: len(_digits(str(r.get("htsno")))))
        general = clean(rate_row.get("general"))
        special = clean(rate_row.get("special"))
        other = clean(rate_row.get("other"))
        measures = [
            DutyMeasure(
                kind="general",
                expression=general,
                rate=ad_valorem(general),
                area="General rate (column 1), normal trade relations",
                applies_to_origin=None,
                note=f"Rate published on HTS {rate_row.get('htsno')}",
            )
        ]
        if special:
            measures.append(
                DutyMeasure(
                    kind="special", expression=special, rate=None,
                    area="Special rate (column 1): preference programs listed in the HTS",
                    note="Not applied by GlobeTax: eligibility depends on the program and rules of origin.",
                )
            )
        if other:
            measures.append(
                DutyMeasure(
                    kind="other", expression=other, rate=ad_valorem(other),
                    area="Column 2 rate: only for the countries the HTS designates for column 2",
                    note="Not applied by GlobeTax.",
                )
            )
        description = clean(rate_row.get("description"))
        if exact is not rate_row:
            description = f"{description} > {clean(exact.get('description'))}"
        footnotes = [clean(f.get("value")) for f in (rate_row.get("footnotes") or []) if clean(f.get("value"))]
        return TariffLine(
            destination="US",
            code=digits,
            description=description,
            measures=measures,
            source_name=SOURCE_NAME,
            source_url=PAGE_URL.format(code=dotted(digits)),
            api_url=f"{self._base}/search?keyword={dotted(digits[:8])}",
            retrieved_at=datetime.now(timezone.utc),
            as_of=None,
            footnotes=footnotes,
            coverage_notes=[
                "Only the general (column 1) rate is applied. Additional US duties under HTS Chapter 99 "
                "(for example Section 232, Section 301 or other tariff actions) can apply depending on the "
                "product and origin and are NOT included.",
                "The USITC service returns the current schedule only, so past dates are not supported.",
                "Fees such as the merchandise processing fee are not included.",
            ],
        )
