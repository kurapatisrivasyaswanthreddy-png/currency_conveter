"""Phase 5: HS codes and import duty from official tariffs.

    GET  /api/tariff/search?destination=GB&q=t-shirt    find declarable codes (by words or code prefix)
    GET  /api/tariff/{destination}/{code}?origin=CN     every published measure for one code
    POST /api/import-duty/calculate                     duty (+ UK import VAT) on a customs value

Connected official tariffs: United Kingdom (HMRC UK Trade Tariff, live) and United States
(USITC HTS, live). Other destinations: no duty is estimated; the user may type a rate,
which is labelled as their own.

    D  = V × d / 100                (rounded to the currency's minor units)
    UK import VAT = (V + D) × v / 100   (GOV.UK: the value for VAT includes customs duty)
"""

from datetime import date, datetime, timezone
from decimal import Decimal, localcontext

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_frankfurter, get_market
from app.api.routes.vat import _default_currency
from app.core.errors import InvalidRequestError
from app.schemas.currency import SourceInfo
from app.schemas.duty import (
    ImportDutyRequest,
    ImportDutyResponse,
    ImportVat,
    MeasureOut,
    TariffHitOut,
    TariffLineOut,
    TariffSearchResponse,
)
from app.schemas.total_cost import CountryRef
from app.schemas.vat import Step
from app.services.conversion import perform_conversion, plain
from app.services.countries import find_country
from app.services.frankfurter import FrankfurterClient
from app.services.market_rates import MarketRatesClient
from app.services.money import CALC_PRECISION, minor_units, round_to_currency
from app.services.tariffs import uk, us
from app.services.tariffs.common import DutyMeasure, TariffLine

router = APIRouter(tags=["Import duty"])

SUPPORTED = {"GB": (uk.SOURCE_NAME, uk.SOURCE_URL, uk.SOURCE_DESCRIPTION), "US": (us.SOURCE_NAME, us.SOURCE_URL, us.SOURCE_DESCRIPTION)}
UK_IMPORT_VAT_SOURCE = SourceInfo(
    name="GOV.UK: VAT on imports, acquisitions and purchases from abroad",
    url="https://www.gov.uk/guidance/vat-imports-acquisitions-and-purchases-from-abroad",
    description="The value for VAT of imported goods is their customs value plus incidental expenses "
    "and any customs duty payable on importation. Rate: VAT measure in the UK Trade Tariff for the code.",
)
ASSUMPTIONS = [
    "The customs value is the value you enter. For the UK it should include transport and insurance up to "
    "the UK border (GOV.UK: delivery costs to include in the customs value).",
    "The duty that applies to all countries is used unless you choose to claim a preferential rate.",
    "Additional duties (anti-dumping, US Chapter 99 measures, etc.) are listed where published but not added.",
    "Excise duties and fees are not included.",
]
DISCLAIMER = (
    "Estimate for information only, not customs advice. The correct commodity code, origin and value are "
    "your responsibility; check the official tariff before importing."
)


def _client(request: Request, destination: str):
    return request.app.state.uk_tariff if destination == "GB" else request.app.state.us_hts


def _country(code: str, field: str) -> CountryRef:
    c = find_country(code)
    if c is None:
        raise InvalidRequestError(f"Unknown country code '{code.strip().upper()}' for {field}.", details={"field": field})
    return CountryRef(code=c["code"], name=c["name"])


def _source(destination: str) -> SourceInfo:
    name, url, desc = SUPPORTED[destination]
    return SourceInfo(name=name, url=url, description=desc)


def _require_supported(dest: CountryRef) -> None:
    if dest.code not in SUPPORTED:
        raise InvalidRequestError(
            f"No official tariff is connected for {dest.name} yet (connected: United Kingdom, United States). "
            "GlobeTax does not estimate duty; you can enter your own duty rate instead.",
            details={"field": "destination", "supported": sorted(SUPPORTED)},
        )


def _measure_out(m: DutyMeasure) -> MeasureOut:
    return MeasureOut(
        kind=m.kind, expression=m.expression, rate=m.rate, area=m.area,  # type: ignore[arg-type]
        applies_to_origin=m.applies_to_origin, note=m.note,
    )


def _line_out(line: TariffLine, dest: CountryRef) -> TariffLineOut:
    return TariffLineOut(
        destination=dest, code=line.code, description=line.description,
        measures=[_measure_out(m) for m in line.measures], source=_source(dest.code),
        page_url=line.source_url, retrieved_at=line.retrieved_at, as_of=line.as_of,
        footnotes=line.footnotes, coverage_notes=line.coverage_notes,
    )


def _tariff_date(dest: str, on: date | None) -> date | None:
    if on is None:
        return None
    today = datetime.now(timezone.utc).date()
    if on > today:
        raise InvalidRequestError("The date cannot be in the future.", details={"field": "date"})
    if dest == "US" and on != today:
        raise InvalidRequestError(
            "The US tariff service only provides the current schedule; past dates are not supported.",
            details={"field": "date"},
        )
    return on if dest == "GB" else None


@router.get("/tariff/search", response_model=TariffSearchResponse, summary="Find HS / commodity codes")
async def search(
    request: Request,
    destination: str = Query(..., min_length=2, max_length=2, description="GB or US"),
    q: str = Query(..., min_length=2, max_length=100, description="Words (e.g. 't-shirt') or a code prefix (e.g. 6109)"),
) -> TariffSearchResponse:
    dest = _country(destination, "destination")
    _require_supported(dest)
    hits = await _client(request, dest.code).search(q)
    return TariffSearchResponse(
        destination=dest, query=q, count=len(hits),
        results=[TariffHitOut(code=h.code, description=h.description) for h in hits],
        source=_source(dest.code),
    )


@router.get("/tariff/{destination}/{code}", response_model=TariffLineOut, summary="Official measures for one code")
async def tariff_line(
    request: Request,
    destination: str,
    code: str,
    origin: str | None = Query(None, min_length=2, max_length=2, description="Origin country, to mark what applies"),
    on_date: date | None = Query(None, alias="date"),
) -> TariffLineOut:
    dest = _country(destination, "destination")
    _require_supported(dest)
    origin_code = _country(origin, "origin").code if origin else None
    line = await _client(request, dest.code).commodity(code, origin_code, _tariff_date(dest.code, on_date))
    return _line_out(line, dest)


def pick_duty(line: TariffLine, claim_preference: bool) -> tuple[DutyMeasure | None, list[str]]:
    """The measure to apply for the origin: the most specific third-country duty, or (if claimed)
    the lowest applicable ad-valorem preference outside quotas."""
    notes: list[str] = []
    if line.destination == "US":
        return line.first("general"), notes
    third = [m for m in line.measures if m.kind == "third_country" and m.applies_to_origin is not False]
    base = next((m for m in third if m.area != "All countries (ERGA OMNES)"), None) or (third[0] if third else None)
    prefs = [
        m for m in line.measures
        if m.kind == "preferential" and m.applies_to_origin and m.rate is not None
        and "quota" not in (m.note or "") and "additional code" not in (m.note or "")
    ]
    best = min(prefs, key=lambda m: m.rate) if prefs else None  # type: ignore[arg-type,return-value]
    if best is not None and not claim_preference:
        notes.append(
            f"A preferential rate of {best.expression} ({best.area}) is published for this origin. It is not "
            "applied unless you claim it, because the goods must qualify under the agreement's rules of origin."
        )
    if claim_preference:
        if best is not None:
            notes.append(f"Preferential rate claimed: {best.expression} ({best.area}). Proof of origin is needed.")
            return best, notes
        notes.append("No preferential rate is published for this origin, so the third-country duty is used.")
    return base, notes


def _uk_vat(line: TariffLine) -> DutyMeasure | None:
    return next(
        (m for m in line.measures if m.kind == "vat" and m.rate is not None and "additional code" not in (m.note or "")),
        None,
    )


@router.post("/import-duty/calculate", response_model=ImportDutyResponse, summary="Import duty (+ UK import VAT)")
async def calculate(
    body: ImportDutyRequest,
    request: Request,
    fx: FrankfurterClient = Depends(get_frankfurter),
    market: MarketRatesClient = Depends(get_market),
) -> ImportDutyResponse:
    dest = _country(body.destination, "destination")
    origin = _country(body.origin, "origin")
    dest_info = find_country(dest.code)
    currency = _default_currency(dest_info["currencies"]) if dest_info else None
    if not currency:
        raise InvalidRequestError(f"{dest.name} has no currency in the ISO 4217 list.")

    # Tariff (official) or the user's own rate.
    line: TariffLine | None = None
    measure: DutyMeasure | None = None
    notes: list[str] = []
    if body.manual_duty_rate is None:
        _require_supported(dest)
        if not body.hs_code:
            raise InvalidRequestError("Enter the commodity (HS) code. Use the search to find it.", details={"field": "hs_code"})
        line = await _client(request, dest.code).commodity(body.hs_code, origin.code, _tariff_date(dest.code, body.date))
        measure, notes = pick_duty(line, body.claim_preference)
        if measure is None:
            raise InvalidRequestError(f"The official tariff publishes no import duty for {line.code}.")

    # Customs value in the destination currency.
    conversion = None
    value = body.customs_value
    value_currency = (body.value_currency or currency).upper()
    steps: list[Step] = []
    if value_currency != currency:
        conversion = await perform_conversion(fx, value_currency, currency, body.customs_value, body.date, market)
        value = conversion.converted_amount
        kind = "official ECB rate" if conversion.rate_kind == "central_bank_reference" else "market rate"
        steps.append(Step(title=f"Customs value in {currency} ({kind})", formula="V = A × R",
                          calculation=f"{conversion.calculation} → {plain(value)}"))
        notes.extend(conversion.notes)

    places, _ = minor_units(currency)
    rnd = f"rounded to {places} decimal place{'s' if places != 1 else ''} for {currency}, half up"

    if body.manual_duty_rate is not None:
        status, rate = "user_entered", body.manual_duty_rate
        rate_text = f"{plain(rate)}% (entered by you, not verified)"
    elif measure is not None and measure.rate is not None:
        status, rate = "calculated", measure.rate
        rate_text = f"{measure.expression} ({measure.area}, {line.source_name if line else ''})"
    else:
        status, rate = "not_calculated", None
        rate_text = measure.expression if measure else ""

    duty = duty_unrounded = None
    if rate is not None:
        with localcontext() as ctx:
            ctx.prec = CALC_PRECISION
            duty_unrounded = value * rate / Decimal(100)
        duty = round_to_currency(duty_unrounded, currency)
        steps.append(Step(title="Duty rate", formula="d", calculation=rate_text))
        steps.append(Step(title="Import duty", formula="D = V × d / 100",
                          calculation=f"{plain(value)} × {plain(rate)} / 100 = {plain(duty_unrounded)} → {plain(duty)} ({rnd})"))
    else:
        notes.insert(0, (
            f"The official duty for this code is '{rate_text}', which is not a plain percentage (it depends on "
            "quantity, weight or other data). GlobeTax shows it but does not convert it into a guessed amount."
        ))

    import_vat = None
    if dest.code == "GB" and line is not None and duty is not None:
        vat = _uk_vat(line)
        if vat is not None:
            base = value + duty
            with localcontext() as ctx:
                ctx.prec = CALC_PRECISION
                vat_unrounded = base * vat.rate / Decimal(100)  # type: ignore[operator]
            vat_amount = round_to_currency(vat_unrounded, currency)
            import_vat = ImportVat(rate=vat.rate, base=base, amount=vat_amount, amount_unrounded=vat_unrounded,  # type: ignore[arg-type]
                                   source=UK_IMPORT_VAT_SOURCE)
            steps.append(Step(title="Import VAT", formula="IV = (V + D) × v / 100",
                              calculation=f"({plain(value)} + {plain(duty)}) × {plain(vat.rate)} / 100 = "  # type: ignore[arg-type]
                                          f"{plain(vat_unrounded)} → {plain(vat_amount)} ({rnd})"))
    elif dest.code == "US":
        notes.append("The United States has no national VAT, so no import VAT is added (state sales taxes are not included).")
    elif line is None:
        notes.append("Import VAT/GST is not calculated for destinations without a connected official tariff.")

    total_taxes = landed = None
    if duty is not None:
        total_taxes = duty + (import_vat.amount if import_vat else Decimal(0))
        landed = value + total_taxes
        steps.append(Step(title="Value after import taxes", formula="L = V + D" + (" + IV" if import_vat else ""),
                          calculation=f"{plain(value)} + {plain(duty)}"
                                      + (f" + {plain(import_vat.amount)}" if import_vat else "") + f" = {plain(landed)}"))

    return ImportDutyResponse(
        destination=dest, origin=origin, status=status,  # type: ignore[arg-type]
        tariff=_line_out(line, dest) if line else None,
        currency=currency, customs_value=value, conversion=conversion,
        duty_measure=_measure_out(measure) if measure else None,
        duty_rate=rate, duty_amount=duty, duty_unrounded=duty_unrounded,
        import_vat=import_vat, total_taxes=total_taxes, landed_value=landed,
        steps=steps, notes=notes + (line.coverage_notes if line else []),
        assumptions=ASSUMPTIONS, disclaimer=DISCLAIMER,
    )
