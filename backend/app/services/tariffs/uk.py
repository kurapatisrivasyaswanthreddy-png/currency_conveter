"""UK Trade Tariff (HMRC), official, free, no API key.

API:  https://www.trade-tariff.service.gov.uk/api/v2/   (JSON:API format)
Page: https://www.trade-tariff.service.gov.uk/commodities/{code}

What GlobeTax takes for one 10-digit commodity code (on a date, `as_of`):
  * third-country duty (measure type 103), the duty that applies when no preference is claimed,
  * tariff preferences (142) and preferential quotas (143), each with the countries they cover,
  * additional duties (e.g. 695, anti-dumping 551-554), listed, never added automatically,
  * the import VAT rate (305) published for the code.
"""

import json
import logging
import time
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

import httpx

from app.core.errors import NotFoundError, UpstreamDataError, UpstreamTimeoutError, UpstreamUnavailableError
from app.services.tariffs.common import DutyMeasure, TariffHit, TariffLine, ad_valorem, clean

logger = logging.getLogger("globetax.uk_tariff")

SOURCE_NAME = "UK Trade Tariff (HMRC)"
SOURCE_URL = "https://www.trade-tariff.service.gov.uk/"
SOURCE_DESCRIPTION = "Official UK import duties and measures, retrieved live from the UK Trade Tariff API."
PAGE_URL = "https://www.trade-tariff.service.gov.uk/commodities/{code}"

ERGA_OMNES = "1011"  # "all third countries"
_KIND = {
    "103": "third_country",
    "142": "preferential",
    "143": "preferential",
    "305": "vat",
    "695": "additional",
    "551": "additional", "552": "additional", "553": "additional", "554": "additional",
    "555": "additional", "561": "additional", "562": "additional", "564": "additional",
    "565": "additional", "566": "additional", "570": "additional",
}


class UkTariffClient:
    def __init__(
        self,
        base_url: str = "https://www.trade-tariff.service.gov.uk/api/v2",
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
        self._cache: dict[str, tuple[float, Any]] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        key = path + "?" + "&".join(f"{k}={v}" for k, v in sorted((params or {}).items()))
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < self._ttl:
            return hit[1]
        started = time.perf_counter()
        try:
            response = await self._client.get(f"{self._base}{path}", params=params)
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("The UK Trade Tariff did not respond in time.") from exc
        except httpx.RequestError as exc:
            raise UpstreamUnavailableError("Could not reach the UK Trade Tariff.") from exc
        logger.info("UK tariff %s -> %s (%.0f ms)", path, response.status_code, (time.perf_counter() - started) * 1000)
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise UpstreamUnavailableError(f"The UK Trade Tariff returned an error (HTTP {response.status_code}).")
        try:
            data = json.loads(response.text, parse_float=Decimal)
        except ValueError as exc:
            raise UpstreamDataError("The UK Trade Tariff returned invalid JSON.") from exc
        self._cache[key] = (time.monotonic(), data)
        return data

    # ---------- search ----------

    async def search(self, query: str) -> list[TariffHit]:
        """Declarable 10-digit codes for a code prefix ("6109", "610910") or words ("t-shirt")."""
        q = query.strip()
        digits = "".join(ch for ch in q if ch.isdigit())
        if digits and len(digits) == len(q.replace(".", "").replace(" ", "")):
            if len(digits) < 4:
                return []
            return await self._commodities_under(digits)

        data = await self._get("/search", {"q": q})
        attrs = (data or {}).get("data", {}).get("attributes", {})
        if attrs.get("type") == "exact_match":
            entry = attrs.get("entry", {})
            return await self._commodities_under("".join(ch for ch in str(entry.get("id", "")) if ch.isdigit())[:10])
        hits = []
        for item in attrs.get("goods_nomenclature_match", {}).get("commodities", []):
            src = item.get("_source", {})
            if src.get("declarable"):
                desc = clean(src.get("description_indexed") or src.get("description"))
                hits.append(TariffHit(code=src["goods_nomenclature_item_id"], description=desc))
        return hits[:25]

    async def _commodities_under(self, digits: str) -> list[TariffHit]:
        data = await self._get(f"/headings/{digits[:4]}")
        if data is None:
            return []
        prefix = digits.rstrip("0") if len(digits) == 10 else digits
        heading = data["data"]["attributes"]
        commodities = [i for i in data.get("included", []) if i.get("type") == "commodity"]
        if not commodities:  # a heading that is itself declarable
            code = heading["goods_nomenclature_item_id"]
            return [TariffHit(code=code, description=clean(heading.get("description")))] if heading.get(
                "declarable"
            ) else []
        by_sid = {c["attributes"]["goods_nomenclature_sid"]: c["attributes"] for c in commodities}

        def path(a: dict) -> str:
            parts = [clean(a.get("description"))]
            parent = by_sid.get(a.get("parent_sid"))
            while parent is not None:
                parts.insert(0, clean(parent.get("description")))
                parent = by_sid.get(parent.get("parent_sid"))
            return " > ".join([clean(heading.get("description"))] + parts)

        return [
            TariffHit(code=a["goods_nomenclature_item_id"], description=path(a))
            for a in by_sid.values()
            if a.get("declarable") and a["goods_nomenclature_item_id"].startswith(prefix)
        ]

    # ---------- one commodity ----------

    async def commodity(self, code: str, origin: str | None, as_of: date | None) -> TariffLine:
        digits = "".join(ch for ch in code if ch.isdigit())
        if len(digits) != 10:
            raise NotFoundError(
                f"The UK tariff needs a 10-digit commodity code (you gave '{code}'). Search for the product first."
            )
        params = {"as_of": as_of.isoformat()} if as_of else None
        data = await self._get(f"/commodities/{digits}", params)
        if data is None:
            raise NotFoundError(
                f"{digits} is not a declarable commodity code in the UK tariff"
                f"{' on ' + as_of.isoformat() if as_of else ''}. Search for the product to find the right code."
            )
        return parse_commodity(data, digits, origin, as_of)


def parse_commodity(data: dict, code: str, origin: str | None, as_of: date | None) -> TariffLine:
    try:
        attrs = data["data"]["attributes"]
        included = data.get("included", [])
    except (KeyError, TypeError) as exc:
        raise UpstreamDataError("Unexpected UK Trade Tariff response format.") from exc
    by_id = {(i.get("type"), str(i.get("id"))): i for i in included}

    def area(area_id: str) -> tuple[str, set[str]]:
        node = by_id.get(("geographical_area", area_id), {})
        name = clean(node.get("attributes", {}).get("description")) or area_id
        children = {
            str(c["id"]) for c in node.get("relationships", {}).get("children_geographical_areas", {}).get("data", [])
        }
        return name, children

    measures: list[DutyMeasure] = []
    for item in included:
        if item.get("type") != "measure" or not item.get("attributes", {}).get("import", True):
            continue
        rel = item.get("relationships", {})
        type_id = str(rel.get("measure_type", {}).get("data", {}).get("id", ""))
        kind = _KIND.get(type_id)
        if kind is None:
            continue
        expr_node = by_id.get(("duty_expression", f"{item['id']}-duty_expression"), {})
        expression = clean(expr_node.get("attributes", {}).get("base"))
        if not expression:
            continue
        area_id = str((rel.get("geographical_area", {}).get("data") or {}).get("id", ""))
        area_name, children = area(area_id)
        excluded = {str(e["id"]) for e in rel.get("excluded_countries", {}).get("data", [])}
        applies = None
        if origin:
            covered = area_id == ERGA_OMNES or area_id == origin or origin in children
            applies = covered and origin not in excluded
        type_node = by_id.get(("measure_type", type_id), {})
        notes = [clean(type_node.get("attributes", {}).get("description"))]
        if rel.get("measure_conditions", {}).get("data"):
            notes.append("conditions apply (e.g. certificates or proof of origin)")
        if (rel.get("order_number") or {}).get("data"):
            notes.append("within a tariff quota")
        if (rel.get("additional_code") or {}).get("data"):
            notes.append("only for a specific additional code")
        measures.append(
            DutyMeasure(
                kind=kind,
                expression=expression,
                rate=ad_valorem(expression),
                area="All countries (ERGA OMNES)" if area_id == ERGA_OMNES else area_name,
                applies_to_origin=applies,
                note="; ".join(n for n in notes if n) or None,
            )
        )

    footnotes = [
        clean(i.get("attributes", {}).get("description"))
        for i in included
        if i.get("type") == "footnote" and clean(i.get("attributes", {}).get("description"))
    ][:5]
    heading = next((i for i in included if i.get("type") == "heading"), None)
    description = clean(attrs.get("formatted_description") or attrs.get("description"))
    if heading:
        description = f"{clean(heading.get('attributes', {}).get('description'))} > {description}"
    return TariffLine(
        destination="GB",
        code=code,
        description=description,
        measures=measures,
        source_name=SOURCE_NAME,
        source_url=PAGE_URL.format(code=code),
        api_url=f"https://www.trade-tariff.service.gov.uk/api/v2/commodities/{code}",
        retrieved_at=datetime.now(timezone.utc),
        as_of=as_of,
        footnotes=footnotes,
        coverage_notes=[
            "Preferential rates need the goods to qualify under the trade agreement's rules of origin; "
            "they are applied only if you choose to claim them.",
            "Additional duties (e.g. anti-dumping) are listed but not added: they depend on the producer, "
            "additional codes or conditions.",
        ],
    )
