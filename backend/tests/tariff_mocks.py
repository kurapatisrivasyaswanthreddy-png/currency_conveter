"""TEST-ONLY MOCK tariff responses (Phase 5).

Shaped like the real UK Trade Tariff (JSON:API) and USITC HTS responses, with made-up but
realistic-looking numbers chosen so expected results are easy to compute by hand.
Real users always get live data from the official services.
"""

import httpx

UK_HOST = "mock.uktariff.test"
US_HOST = "mock.ushts.test"


def _measure(mid: str, type_id: str, area: str, base: str, excluded=(), conditions=False, additional_code=False):
    return [
        {
            "id": mid,
            "type": "measure",
            "attributes": {"import": True},
            "relationships": {
                "measure_type": {"data": {"id": type_id, "type": "measure_type"}},
                "geographical_area": {"data": {"id": area, "type": "geographical_area"}},
                "excluded_countries": {"data": [{"id": e, "type": "geographical_area"} for e in excluded]},
                "measure_conditions": {"data": [{"id": "c1"}] if conditions else []},
                "order_number": {"data": None},
                "additional_code": {"data": {"id": "x"} if additional_code else None},
            },
        },
        {"id": f"{mid}-duty_expression", "type": "duty_expression", "attributes": {"base": base}},
    ]


def _area(aid: str, name: str, children=()):
    return {
        "id": aid,
        "type": "geographical_area",
        "attributes": {"description": name},
        "relationships": {"children_geographical_areas": {"data": [{"id": c} for c in children]}},
    }


UK_COMMODITY = {
    "data": {"id": "1", "type": "commodity", "attributes": {"description": "T-shirts", "formatted_description": "T-shirts"}},
    "included": [
        {"id": "h", "type": "heading", "attributes": {"description": "T-shirts, singlets and other vests"}},
        {"id": "103", "type": "measure_type", "attributes": {"description": "Third country duty"}},
        {"id": "142", "type": "measure_type", "attributes": {"description": "Tariff preference"}},
        {"id": "305", "type": "measure_type", "attributes": {"description": "Value added tax"}},
        {"id": "695", "type": "measure_type", "attributes": {"description": "Additional duties"}},
        _area("1011", "ERGA OMNES"),
        _area("1080", "Channel Islands", ["JE", "GG"]),
        _area("1013", "European Union", ["DE", "FR"]),
        _area("CN", "China"),
        *_measure("m1", "103", "1011", "<span>12.00</span> %"),
        *_measure("m2", "103", "1080", "0.00 %"),
        *_measure("m3", "142", "1013", "0.00 %", conditions=True),
        *_measure("m4", "305", "1011", "20.00 %"),
        *_measure("m5", "305", "1011", "0.00 %", additional_code=True),
        *_measure("m6", "695", "CN", "£2.50 / 100 kg"),
        {"id": "f1", "type": "footnote", "attributes": {"description": "MOCK footnote"}},
    ],
}

UK_SPECIFIC = {  # a code whose third-country duty is not a plain percentage
    "data": {"id": "2", "type": "commodity", "attributes": {"description": "Sugar"}},
    "included": [
        {"id": "103", "type": "measure_type", "attributes": {"description": "Third country duty"}},
        _area("1011", "ERGA OMNES"),
        *_measure("s1", "103", "1011", "£35.00 / 100 kg"),
    ],
}

UK_HEADING = {
    "data": {"id": "h", "type": "heading", "attributes": {
        "goods_nomenclature_item_id": "6109000000", "description": "T-shirts, singlets and other vests", "declarable": False}},
    "included": [
        {"type": "commodity", "attributes": {"goods_nomenclature_sid": 1, "goods_nomenclature_item_id": "6109100000",
                                             "description": "Of cotton", "parent_sid": None, "declarable": False}},
        {"type": "commodity", "attributes": {"goods_nomenclature_sid": 2, "goods_nomenclature_item_id": "6109100010",
                                             "description": "T-shirts", "parent_sid": 1, "declarable": True}},
        {"type": "commodity", "attributes": {"goods_nomenclature_sid": 3, "goods_nomenclature_item_id": "6109900000",
                                             "description": "Other", "parent_sid": None, "declarable": True}},
    ],
}

US_ROWS = [
    {"htsno": "6109.10.00", "description": "Of cotton", "general": "16.5%", "special": "Free (AU,CL)",
     "other": "90%", "indent": "1", "footnotes": []},
    {"htsno": "6109.10.00.04", "description": "T-shirts, all white", "general": "", "special": "", "other": "",
     "indent": "3", "footnotes": []},
]


def uk_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/commodities/6109100010"):
        return httpx.Response(200, json=UK_COMMODITY)
    if path.endswith("/commodities/1701999000"):
        return httpx.Response(200, json=UK_SPECIFIC)
    if path.endswith("/headings/6109"):
        return httpx.Response(200, json=UK_HEADING)
    if path.endswith("/search"):
        return httpx.Response(200, json={"data": {"attributes": {"type": "fuzzy_match", "goods_nomenclature_match": {
            "commodities": [{"_source": {"goods_nomenclature_item_id": "6109100010", "description": "T-shirts",
                                         "declarable": True}}]}}}})
    return httpx.Response(404, json={"error": "not found"})


def us_handler(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/search") and request.url.params.get("keyword", "").startswith("6109.10"):
        return httpx.Response(200, json=US_ROWS)
    return httpx.Response(200, json=[])
