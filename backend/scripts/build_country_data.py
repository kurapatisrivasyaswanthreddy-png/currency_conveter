"""Build backend/app/data/country_currencies.json from official sources.

Sources
  * Country -> currency: ISO 4217 "List One", published by SIX Group (the
    ISO 4217 maintenance agency).
    https://www.six-group.com/en/products-services/financial-information/data-standards.html
  * Country codes and display names: ISO 3166-1, via the `pycountry` package
    (Debian iso-codes data).

Run from the `backend` folder whenever you want to refresh the snapshot:
    Windows:  .\\.venv\\Scripts\\python.exe scripts\\build_country_data.py
    Ubuntu:   .venv/bin/python scripts/build_country_data.py

The script prints every ISO 4217 entity it could not match to an ISO 3166 country,
so nothing is dropped silently.
"""

import argparse
import json
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pycountry

SIX_URL = (
    "https://www.six-group.com/dam/download/financial-information/data-center/"
    "iso-currrency/lists/list-one.xml"
)
OUT_PATH = Path(__file__).resolve().parents[1] / "app" / "data" / "country_currencies.json"

# ISO 4217 entity names that the automatic name matching cannot resolve.
# Each maps the SIX entity name to its ISO 3166-1 alpha-2 code.
MANUAL_MATCHES: dict[str, str] = {
    "BRITISH INDIAN OCEAN TERRITORY (THE)": "IO",
    "CONGO (THE DEMOCRATIC REPUBLIC OF THE)": "CD",
    "CONGO (THE)": "CG",
    "CÔTE D'IVOIRE": "CI",
    "HEARD ISLAND AND McDONALD ISLANDS": "HM",
    "HOLY SEE (THE)": "VA",
    "KOREA (THE DEMOCRATIC PEOPLE’S REPUBLIC OF)": "KP",
    "LAO PEOPLE’S DEMOCRATIC REPUBLIC (THE)": "LA",
    "MICRONESIA (FEDERATED STATES OF)": "FM",
    "NETHERLANDS (THE)": "NL",
    "PALESTINE, STATE OF": "PS",
    "TAIWAN (PROVINCE OF CHINA)": "TW",
    "TÜRKİYE": "TR",
    "UNITED KINGDOM OF GREAT BRITAIN AND NORTHERN IRELAND (THE)": "GB",
    "VIRGIN ISLANDS (BRITISH)": "VG",
    "VIRGIN ISLANDS (U.S.)": "VI",
}

# Short, familiar display names for a few countries whose ISO names are long.
DISPLAY_NAMES: dict[str, str] = {
    "BO": "Bolivia",
    "CD": "Congo (Democratic Republic)",
    "CG": "Congo (Republic)",
    "FM": "Micronesia",
    "GB": "United Kingdom",
    "IR": "Iran",
    "KP": "North Korea",
    "KR": "South Korea",
    "LA": "Laos",
    "MD": "Moldova",
    "PS": "Palestine",
    "RU": "Russia",
    "SY": "Syria",
    "TW": "Taiwan",
    "TZ": "Tanzania",
    "US": "United States",
    "VE": "Venezuela",
    "VN": "Vietnam",
}


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = text.upper().replace("’", "'")
    text = re.sub(r"\bTHE\b", " ", text)
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def build_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for c in pycountry.countries:
        for attr in ("name", "official_name", "common_name"):
            value = getattr(c, attr, None)
            if value:
                index.setdefault(norm(value), c.alpha_2)
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--xml", type=Path, help="Use a local list-one.xml instead of downloading")
    args = parser.parse_args()

    if args.xml:
        raw = args.xml.read_bytes()
        source_note = f"local file {args.xml.name}"
    else:
        req = urllib.request.Request(SIX_URL, headers={"User-Agent": "GlobeTax data builder"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
        source_note = SIX_URL

    root = ET.fromstring(raw)
    published = root.attrib.get("Pblshd")
    index = build_index()

    countries: dict[str, dict] = {}
    unmatched: list[str] = []
    for entry in root.iter("CcyNtry"):
        entity = (entry.findtext("CtryNm") or "").strip()
        code = (entry.findtext("Ccy") or "").strip()
        name_el = entry.find("CcyNm")
        if not code or name_el is None:
            continue  # e.g. ANTARCTICA has no universal currency
        if name_el.attrib.get("IsFund") == "true":
            continue  # fund codes (e.g. USN, CLF) are not used for payments
        if entity.startswith("ZZ"):
            continue  # supranational entries (bond units, SDR, gold, ...)

        alpha2 = MANUAL_MATCHES.get(entity) or index.get(norm(entity))
        if not alpha2:
            unmatched.append(f"{entity} ({code})")
            continue

        minor = (entry.findtext("CcyMnrUnts") or "").strip()
        country = pycountry.countries.get(alpha_2=alpha2)
        item = countries.setdefault(
            alpha2,
            {
                "code": alpha2,
                "name": DISPLAY_NAMES.get(alpha2) or getattr(country, "common_name", None) or country.name,
                "iso_name": entity,
                "currencies": [],
            },
        )
        if code not in [c["code"] for c in item["currencies"]]:
            item["currencies"].append(
                {
                    "code": code,
                    "name": (name_el.text or "").strip(),
                    "minor_units": int(minor) if minor.isdigit() else None,
                }
            )

    data = {
        "meta": {
            "description": "Country to currency mapping (ISO 4217) with ISO 3166-1 country codes.",
            "sources": [
                {
                    "name": "ISO 4217 List One (SIX Group)",
                    "url": "https://www.six-group.com/en/products-services/financial-information/data-standards.html",
                    "published": published,
                    "retrieved_from": source_note,
                },
                {
                    "name": "ISO 3166-1 via pycountry (Debian iso-codes)",
                    "url": "https://pypi.org/project/pycountry/",
                    "version": getattr(pycountry, "__version__", None),
                },
            ],
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "country_count": len(countries),
        },
        "countries": sorted(countries.values(), key=lambda c: c["name"]),
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {len(countries)} countries to {OUT_PATH} (ISO 4217 published {published})")
    if unmatched:
        print("Not matched to an ISO 3166 country (excluded):")
        for u in unmatched:
            print("  -", u)
    return 0


if __name__ == "__main__":
    sys.exit(main())
