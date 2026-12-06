# GlobeTax

**Explainable Global Currency Conversion and Cross-Border Tax Intelligence Platform**

GlobeTax estimates the full cost of international transactions (exchange rates, VAT/GST,
customs duties and fees) and shows **where every number came from and how it was calculated**.
It is built in phases. **Done: Phase 1 (currency converter + destination tax) and Phase 2 (currency analytics).**

> GlobeTax gives estimates for information only. It is not financial, legal or tax advice.

---

## Phase 1 status

| Feature | Status |
|---|---|
| FastAPI backend with Frankfurter API integration | ✅ |
| Simple flow: enter amount → pick **From country** and **To country** → press **Convert** | ✅ |
| **Converted amount + tax = total**, with every step explained | ✅ |
| Verified VAT for the 27 EU countries, **live from the European Commission (TEDB)** | ✅ |
| Destination tax for 30 more countries (UK, India, Japan, Canada, Australia, Türkiye, Thailand, …) from **official government sources**, with source link, in-force date and check date | ✅ |
| "tax ✓" / "no VAT" badges in the country picker; result shows the country name with the tax and total | ✅ |
| All 246 countries convertible: ECB rates first, market-rate fallback (labelled) for other currencies | ✅ |
| Reference tax rates (PwC) for 80 more countries, labelled "reference" (not verified), user can override | ✅ |
| No exchange rate at all: destination tax still applied to the original amount | ✅ |
| Other countries: tax marked "unavailable", or a rate the user types (labelled unverified) | ✅ |
| 246 countries with flags; currency per country from ISO 4217 (SIX Group) | ✅ |
| Countries whose currency has no rate source are shown as "no rate" (never guessed) | ✅ |
| Currency conversion using `Decimal` arithmetic | ✅ |
| Swap countries | ✅ |
| Exchange rate + inverse rate display | ✅ |
| Reference-rate date, retrieval timestamp, source | ✅ |
| Optional historical date (weekend/holiday fallback is explained) | ✅ |
| Step-by-step calculation explanation (`C = A × R`, rounding) | ✅ |
| Latest rates for popular currencies | ✅ |
| Error handling (invalid input, provider timeout/offline, backend offline) | ✅ |
| Responsive navy/white UI with blue and teal accents | ✅ |
| 59 automated backend tests + 5 live API tests (Phase 1) | ✅ |

## Phase 2 status: Currency analytics (page **Analytics**, `/analytics`)

| Feature | Status |
|---|---|
| `GET /api/historical-rates`: real ECB time series from Frankfurter (no invented or interpolated values) | ✅ |
| Historical exchange-rate line chart (Recharts), crosshair tooltip with the exact published values | ✅ |
| Compare up to 5 currencies against any ECB base currency; each currency keeps its own colour | ✅ |
| **% change** view (all currencies on one axis, 0% = first date) and **Rate** view (one currency) | ✅ |
| Daily and monthly (month-end) trends | ✅ |
| Range presets 1M / 3M / 6M / 1Y / 5Y / 10Y and a custom date range (back to 4 Jan 1999) | ✅ |
| Per currency: latest rate, change and % change, high / low with dates, average | ✅ |
| Historical data table (newest first) + **CSV download** of the exact values | ✅ |
| Source, retrieval time, definitions of every figure, and notes (e.g. weekend start date moved) | ✅ |
| Loading state that keeps the old chart visible, readable error messages with Retry, phone layout | ✅ |
| 91 automated backend tests + 8 live API tests (in total) | ✅ |

Analytics covers only currencies with ECB reference rates (about 30). Market-rate currencies
(e.g. NGN, KES) are refused with a clear message instead of a made-up history.

---

## 1. Folder structure

```
globetax/
├── README.md                     ← this file
├── .gitignore
├── start-dev.ps1                 ← Windows: install (first time) + start both servers
├── start-dev.sh                  ← Ubuntu: install (first time) + start both servers
├── backend/                      ← Python / FastAPI API server
│   ├── requirements.txt          ← runtime libraries (pinned versions)
│   ├── requirements-dev.txt      ← + test libraries
│   ├── .env.example              ← optional settings (copy to .env)
│   ├── pytest.ini                ← test configuration
│   ├── app/
│   │   ├── main.py               ← creates the FastAPI app, CORS, request logging, routers
│   │   ├── core/
│   │   │   ├── config.py         ← settings read from environment variables / .env
│   │   │   ├── errors.py         ← error classes + uniform JSON error responses
│   │   │   └── logging.py        ← log format
│   │   ├── data/
│   │   │   ├── country_currencies.json ← country → currency snapshot (ISO 4217 + ISO 3166), with sources
│   │   │   └── tax_rules.json    ← non-EU national tax rates, each with official source + check date
│   │   ├── services/
│   │   │   ├── frankfurter.py    ← HTTP client for Frankfurter: timeouts, Decimal parsing, caching, time series
│   │   │   ├── analytics.py      ← Phase 2 maths: month-end values, % change, high/low/average (Decimal)
│   │   │   ├── market_rates.py   ← market-rate fallback (currency-api) for non-ECB currencies
│   │   │   ├── eu_vat.py         ← client for the European Commission TEDB VAT service (SOAP/XML)
│   │   │   ├── tax_rules.py      ← loads tax_rules.json; in-force date and "needs re-check" logic
│   │   │   ├── conversion.py     ← shared conversion logic (used by /convert and /total-cost)
│   │   │   ├── countries.py      ← loads the country snapshot, picks the convertible currency
│   │   │   └── money.py          ← pure Decimal maths: C = A × R, ISO 4217 rounding
│   │   ├── tax_engine/
│   │   │   └── vat.py            ← T = B × v / 100, Total = B + T (Decimal, rounded per currency)
│   │   ├── schemas/currency.py   ← exact JSON response shapes (Pydantic models)
│   │   └── api/
│   │       ├── deps.py           ← shared helpers (currency-code validation)
│   │       └── routes/
│   │           ├── health.py     ← GET /api/health
│   │           ├── total_cost.py ← POST /api/total-cost/calculate (converted + tax = total)
│   │           ├── analytics.py  ← GET /api/historical-rates (Phase 2)
│   │           └── currency.py   ← GET /api/countries, /api/currencies, /api/exchange-rates, /api/convert
│   ├── scripts/
│   │   └── build_country_data.py ← regenerates data/country_currencies.json from SIX + pycountry
│   └── tests/
│       ├── conftest.py           ← test fixtures (clearly labelled MOCK data, tests only)
│       ├── test_money.py         ← Decimal precision + rounding
│       ├── test_api.py           ← endpoints, validation, timeouts, provider errors
│       ├── test_total_cost.py    ← converted + tax = total, every tax source
│       ├── test_analytics.py     ← historical-rate retrieval, monthly values, statistics, validation
│       └── test_live_frankfurter.py ← optional tests against the real API
└── frontend/                     ← React + Vite + TypeScript + Tailwind CSS
    ├── package.json              ← scripts and libraries
    ├── vite.config.ts            ← dev server; forwards /api to the backend
    ├── tsconfig.json             ← TypeScript settings
    ├── index.html                ← HTML shell
    ├── .env.example
    ├── public/favicon.svg
    └── src/
        ├── main.tsx              ← React entry point
        ├── App.tsx               ← routes
        ├── index.css             ← Tailwind + GlobeTax design tokens
        ├── lib/api.ts            ← typed API client, timeouts, readable errors
        ├── lib/format.ts         ← number/date formatting on decimal strings
        ├── hooks/useCountries.ts ← loads the country list
        ├── components/           ← Layout, CountrySelect (searchable, with flags), Flag, ErrorAlert
        ├── features/converter/   ← TotalResult (C + T = Total, step-by-step), LatestRates
        ├── features/analytics/   ← RateChart (Recharts), StatsTiles, HistoryTable (+ CSV)
        └── pages/                ← ConverterPage, AnalyticsPage (loaded on demand), NotFoundPage
```

---

## 2. Prerequisites (install once)

| Tool | Version | Check with |
|---|---|---|
| Python | 3.11 or newer | `python --version` (Windows) / `python3 --version` (Ubuntu) |
| Node.js | 20.19+ or 22+ (LTS) | `node --version` |
| Git | any recent | `git --version` |

**Windows:** install Python from https://www.python.org/downloads/ (tick **"Add python.exe to PATH"**),
Node.js LTS from https://nodejs.org/, Git from https://git-scm.com/.

**Ubuntu:**
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl
# Node.js LTS via NodeSource (Ubuntu's own nodejs package is often too old):
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
```

---

## 3. Installation

All commands start from the `globetax` folder (the one containing this README).

### Backend

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```
If PowerShell says *"running scripts is disabled"*, run this once, then activate again:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**Ubuntu (bash):**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

When the virtual environment is active, your prompt starts with `(.venv)`.

### Frontend (same on both systems)

```bash
cd frontend
npm install
```

---

## 4. Running the app

> **Important:** open the app at **http://localhost:5173** in your browser.
> Double-clicking `frontend/index.html` will NOT work: the page needs the dev server
> and the backend to be running.

### Easiest: one command

From the `globetax` folder:

Windows (PowerShell):
```powershell
.\start-dev.ps1
```
Ubuntu:
```bash
bash start-dev.sh
```
The first run installs everything (a few minutes). The backend starts on port 8000 and the
frontend on port 5173. Then open **http://localhost:5173**.

### Manual: two terminals

You need **two terminals**, one for each server.

**Terminal 1: backend**

Windows:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```
Ubuntu:
```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```
Expected: `Uvicorn running on http://127.0.0.1:8000` and `GlobeTax API 0.1.0 started (development)`.

**Terminal 2: frontend** (both systems)
```bash
cd frontend
npm run dev
```
Expected: `VITE ... ready` and `Local: http://localhost:5173/`.

Stop either server with **Ctrl + C**.

---

## 5. Browser testing checklist

Open **http://localhost:5173**.

| # | Do this | Expected result |
|---|---|---|
| 1 | Open the page | Amount box, **From country** (United States), **To country** (Germany), a green "VAT will be fetched live from the European Commission" note, a blue **Convert** button. |
| 2 | Press **Convert** with the amount empty | Red hint "Enter an amount." Nothing is calculated. |
| 3 | Type `1000`, press **Convert** (or Enter) | Summary: Converted amount ≈ 925 EUR, **+ VAT 19% (verified)**, **= Total**. |
| 4 | Read Step 1, 2 and 3 below | Step 1 `C = A × R`; Step 2 `T = B × v / 100` with source TEDB, record date, reduced rates; Step 3 `Total = C + T`. Check the numbers add up. |
| 5 | Change **To country** to France (type `fra`) | Blue hint "You changed the inputs. Press Convert…". Convert → VAT 20%. |
| 6 | Change **To country** to India, **Convert** | Green note "national tax rate will be applied automatically". Result: **GST 18% (verified)**, "checked by GlobeTax on…", an amber "Partial coverage" note (0/5/18/40% slabs), Step 2 shows "Rate in force since 22 Sep 2025" and the GST Council source link. |
| 7 | Change **To country** to Brazil, **Convert** with the rate box empty | Amber "Tax rate for Brazil (optional)" box. Tax "not available", Total "(tax not included)". No tax is invented. |
| 8 | Type `17` in the tax-rate box, **Convert** | "Tax 17% (your rate)", amber note "entered by you and has not been verified", total includes it. (United States works the same way: no national tax, you can enter your state sales-tax rate.) |
| 9 | Pick **To country** Nigeria, **Convert** | Rate type "market rate" (NGN has no ECB rate) and a sky-blue "tax ref" PwC reference VAT that you can replace with your own rate. |
| 10 | Pick **Japan**, press **Convert** | The result has **no decimals** (JPY has 0 minor units). |
| 11 | Type `12abc` and press **Convert** | Red hint "Enter a positive number…". No request is sent. |
| 12 | Click "Use a past date…", choose `13/01/2024` (a Saturday), **Convert** | Reference-rate date 12 Jan 2024, plus an amber note explaining why. |
| 13 | Stop the backend and reload | Red alert "Cannot reach the GlobeTax backend…" with a Retry button. |
| 14 | Start the backend again, click **Retry** | Countries load again. |
| 15 | Narrow the window or use phone view (F12 → device toolbar) | Layout stacks into one column; nothing overflows. |

**Analytics page (Phase 2):** click **Analytics** in the top bar (http://localhost:5173/analytics).

| # | Do this | Expected result |
|---|---|---|
| A1 | Open the page | Base USD; EUR, GBP, INR, JPY chips; range **1Y**, **Daily**, **% change**. A 4-line chart, a legend, labels at the line ends, 4 statistic cards, a data table, and a "Where these numbers come from" box. |
| A2 | Hover over the chart | A vertical line and a box with the date, each rate, and its % change since the start. |
| A3 | Remove GBP, INR and JPY (× on the chips) | One line remains; **Rate** becomes clickable. Click it: the chart shows "EUR per 1 USD". |
| A4 | Click **Monthly**, then **10Y** | About 121 month-end points over 10 years. |
| A5 | Choose **Custom**, set From `2020-01-01`, To `2020-12-31` | The chart, cards and table update for 2020 only. The old chart stays (faded) while loading. |
| A6 | Choose **Daily** with Custom From `2000-01-01` | Red message "Daily data is limited to 10 years per request. Choose the monthly view…". |
| A7 | Click **Download CSV** | A `.csv` file with date, rate and % change columns. |
| A8 | Change **Base currency** to EUR | EUR's chip turns grey (it's the base, so it isn't drawn); the other currencies are shown against EUR. |
| A9 | Add a 5th currency with "Add currency…" | The new colour is unused; the existing currencies keep their colours. The add box disappears at 5. |
| A10 | Stop the backend and change a filter | Red "Could not load historical rates" alert with **Retry**; the previous chart stays visible, faded. |

API documentation (interactive): **http://127.0.0.1:8000/docs**

### Example API calls

```bash
curl "http://127.0.0.1:8000/api/health"
curl "http://127.0.0.1:8000/api/countries"
curl "http://127.0.0.1:8000/api/currencies"
curl "http://127.0.0.1:8000/api/exchange-rates?base=USD&symbols=EUR,INR"
curl "http://127.0.0.1:8000/api/convert?from=USD&to=EUR&amount=100"
curl "http://127.0.0.1:8000/api/convert?from=USD&to=EUR&amount=100&date=2024-01-13"
curl -X POST "http://127.0.0.1:8000/api/total-cost/calculate" -H "Content-Type: application/json" -d "{\"amount\":\"1000\",\"from_country\":\"US\",\"to_country\":\"DE\"}"
curl "http://127.0.0.1:8000/api/historical-rates?base=USD&symbols=EUR,INR&start=2025-01-01&end=2025-12-31&interval=monthly"
```
Windows PowerShell version of the last one:
```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/total-cost/calculate -ContentType "application/json" -Body '{"amount":"1000","from_country":"US","to_country":"DE"}'
```

`POST /api/total-cost/calculate` body fields: `amount`, `from_country`, `to_country` (ISO 2-letter codes),
optional `date` (YYYY-MM-DD) and optional `manual_tax_rate` (percent; used **only** when no verified
source exists). Response: `conversion` (same as `/api/convert`), `tax` (status `verified` /
`user_entered` / `unavailable`, rate, source, dates, calculation), `total`, `assumptions`, `disclaimer`.
(In Windows PowerShell use `curl.exe` instead of `curl`, or open the URLs in a browser.)

`GET /api/historical-rates` (Phase 2) query parameters:

| Parameter | Required | Meaning |
|---|---|---|
| `base` | no (default `USD`) | Base currency (ECB currencies only) |
| `symbols` | yes | 1–5 comma-separated currency codes, e.g. `EUR,INR` |
| `start` | yes | First date, `YYYY-MM-DD`, not before `1999-01-04` |
| `end` | no (default today) | Last date, not in the future |
| `interval` | no (default `daily`) | `daily`, or `monthly` (last published rate of each month). Daily ranges are limited to 10 years. |

Response: `points` (date, `rates`, `change_pct` since the first point), `stats` per currency
(start/end rate, `change`, `change_pct`, `high`/`low` with dates, `average`, `observations`),
`first_date` / `last_date` (actual published dates), `source`, `retrieved_at`, `definitions`
(how each figure is computed) and `notes`. All numbers are decimal strings.
`% change = (end − start) / start × 100`, rounded to 4 decimals.

Example `/api/convert` response. The numbers depend on the day's published rate:
```json
{
  "from_currency": "USD",
  "to_currency": "EUR",
  "amount": "100",
  "rate": "0.92584",
  "inverse_rate": "1.080101",
  "converted_amount": "92.58",
  "converted_amount_unrounded": "92.58400",
  "formula": "C = A × R",
  "calculation": "100 × 0.92584 = 92.584",
  "rounding": {"decimals": 2, "method": "ROUND_HALF_UP", "minor_units_verified": true},
  "requested_date": null,
  "rate_date": "2026-12-04",
  "retrieved_at": "2026-12-06T01:34:00Z",
  "source": {"name": "Frankfurter", "url": "https://frankfurter.dev/", "description": "..."},
  "notes": []
}
```
Monetary values are JSON **strings** so no precision is lost.

Errors always look like:
```json
{"error": {"code": "invalid_currency", "message": "Unsupported currency code: XYZ.", "details": {...}}}
```

| HTTP | code | Meaning |
|---|---|---|
| 400 | `invalid_currency` | Not 3 letters, or not supported by the data source |
| 400 | `invalid_request` | Future date, date before 1999-01-04, etc. |
| 404 | `rate_not_found` | The provider has no rate for that request |
| 422 | `validation_error` | Amount missing, ≤ 0, not a number, or more than 8 decimals |
| 502 | `upstream_unavailable` / `upstream_bad_response` | Provider unreachable or returned bad data |
| 504 | `upstream_timeout` | Provider did not answer within the timeout |

---

## 6. Running the tests

From `backend` with the virtual environment active:

```bash
pytest
```
Expected: `91 passed, 8 skipped`. The 8 skipped are the live tests.

Live tests against the real Frankfurter API (needs internet):

Windows:
```powershell
$env:GLOBETAX_LIVE_TESTS="1"; pytest -m live
```
Ubuntu:
```bash
GLOBETAX_LIVE_TESTS=1 pytest -m live
```

Frontend type-check + production build:
```bash
cd frontend
npm run build
```

**About mock data:** `backend/tests/conftest.py` contains made-up rates used **only** by
automated tests to check GlobeTax's own logic (e.g. that 3 × 150.5 JPY rounds to 452).
The running application never uses them; it always calls the real API.

---

## 7. Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `python` not found (Windows) | Python not on PATH | Reinstall Python and tick "Add python.exe to PATH", or use `py -m venv .venv` |
| `python3 -m venv` fails (Ubuntu) | venv package missing | `sudo apt install python3-venv` |
| `Activate.ps1 cannot be loaded` | PowerShell execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `ModuleNotFoundError: No module named 'app'` | uvicorn started from the wrong folder | `cd backend` first, then run uvicorn |
| `ModuleNotFoundError: fastapi` | venv not active | Activate it (prompt shows `(.venv)`), then `pip install -r requirements-dev.txt` |
| `Address already in use` / `[Errno 10048]` | Port 8000 or 5173 busy | Close the other server, or use `--port 8001` and set `VITE_DEV_API_TARGET=http://127.0.0.1:8001` in `frontend/.env` |
| Page shows "Cannot reach the GlobeTax backend" | Backend not running | Start Terminal 1 (section 4) and click Retry |
| "Could not reach the exchange-rate provider" | No internet, firewall or proxy | Check your connection; open https://api.frankfurter.dev/v1/latest in a browser |
| "The exchange-rate provider did not respond in time" | Slow network | Retry, or raise `HTTP_TIMEOUT_SECONDS` in `backend/.env` |
| `npm` not found / very old Node | Node missing or old | Install Node LTS (section 2) |
| `npm install` errors on Ubuntu with EACCES | Global npm permission issue | Never use `sudo npm install` in the project; delete `node_modules` and run `npm install` as your user |
| Styles missing (plain HTML) | Dev server started before install | Stop it, run `npm install`, run `npm run dev` again |
| Backend code changed but the app still behaves the old way (Windows) | uvicorn's auto-reload sometimes keeps the old process while the browser holds a connection | Stop the backend with Ctrl + C and start it again |
| "Could not get the verified VAT rate" | The European Commission service is slow or down | Retry later; conversion still works. You can enter a rate yourself meanwhile |
| Rate date is a few days old | Weekend or holiday: the ECB publishes only on working days | Expected behaviour; the date shown is the one the rate applies to |
| Analytics says "ECB reference rates … do not cover: NGN" | Historical analytics only has ECB currencies | Expected: pick an ECB currency. The converter still handles NGN with market rates |
| Analytics chart starts a day or two before the chosen date | The chosen start was a weekend/holiday | Expected: the note under the chart says which published rate was used |
| Blank page + "Invalid hook call" in the browser console after `npm install` | Vite's dev cache was rebuilt while the page was open | Reload the page (Ctrl + F5); if it persists, stop `npm run dev`, delete `frontend/node_modules/.vite`, start again |

---

## 8. Data sources (Phase 1)

| Source | Used for | Coverage | Update frequency | Notes |
|---|---|---|---|---|
| [Frankfurter](https://frankfurter.dev/) (`api.frankfurter.dev/v1`) | Exchange rates, currency list | About 30 currencies (ECB reference set) | Once per working day, around 16:00 CET | Free, no API key. Reference rates, not retail/bank rates. |
| ISO 4217 List One ([SIX Group](https://www.six-group.com/en/products-services/financial-information/data-standards.html)), published 2026-09-17 | Which currency each country uses | 246 countries and territories | Updated by SIX when currencies change | Snapshot in `backend/app/data/country_currencies.json`, with source and generation date inside. |
| ISO 3166-1 via [pycountry](https://pypi.org/project/pycountry/) 26.2.16 | Country codes (for flags) and display names | All ISO countries | Package releases | Used only when building the snapshot. |
| ISO 4217 minor units (SIX Group) | Decimal places per currency for rounding | All ISO currencies | Changes rarely | Table in `backend/app/services/money.py`, then the SIX values in the country snapshot. Unknown codes fall back to 2 decimals and are flagged. |
| [currency-api](https://github.com/fawazahmed0/exchange-api) (market rates) | Exchange rates for currencies the ECB does not publish | ~300 currencies | Daily | Free, no key. Fallback only; labelled "market rate" in results. |
| [PwC Worldwide Tax Summaries](https://taxsummaries.pwc.com/quick-charts/value-added-tax-vat-rates) | Standard VAT/GST rate (reference) | 146 jurisdictions; used for 80 + 9 with none | Retrieved 2026-12-06 | Professional reference, not a government source. Status "reference", never "verified". |
| [European Commission TEDB](https://ec.europa.eu/taxation_customs/tedb/) VAT retrieval web service | Standard VAT rate of the destination country, reduced rates (info), record date | 27 EU member states | Live on every request (cached 6 h) | Official, free, no key. SOAP/XML at `https://ec.europa.eu/taxation_customs/tedb/ws/`. Greece is "EL". Regional/import entries (e.g. Canary Islands) are not used as the main rate. |
| [country-flag-icons](https://www.npmjs.com/package/country-flag-icons) (MIT) | Flag images | ~265 flags | Package releases | Bundled offline, no external requests. |

**Refreshing the country data** (from `backend`, venv active):
```bash
python scripts/build_country_data.py
```
It downloads the latest ISO 4217 list from SIX and prints anything it could not match.

**Which exchange rate is used:**

1. **ECB reference rate (Frankfurter)** whenever both currencies have one (~30 currencies,
   105 countries). Official central-bank rates.
2. **Market rate fallback ([currency-api](https://github.com/fawazahmed0/exchange-api))** for
   currencies the ECB does not publish (e.g. NGN, KES, AED, SAR, VND). Free, no key, ~300
   currencies, updated daily, served from jsDelivr with a Cloudflare Pages mirror. These are
   aggregated *market* rates, not official ones: the result says "Market rate (fallback)" and shows
   the source. Dated snapshots exist from 2024-03-02. Crypto and non-ISO codes are ignored.
   Settings: `MARKET_RATES_URLS` (comma-separated mirrors).
3. **No rate anywhere** (rare): the To country can still be picked. The amount is not converted, and
   the destination tax is applied to the original amount in the original currency (clearly noted).

Today all 246 countries can be converted (105 with ECB rates, 141 with market rates). Rounding
uses each currency's decimal places from the SIX ISO 4217 list (e.g. VND 0, KWD 3).

**How the destination tax is found** (in this order):

1. **EU (27 countries):** live from the European Commission TEDB (above).
2. **Stored official rules (30 countries, plus 5 with no national VAT):** `backend/app/data/tax_rules.json`. Each rule
   holds the rate, the date it came into force, an official source link (government or tax
   authority) and the date GlobeTax checked it. The app shows all of these.

   | Country | Tax | Standard rate | Coverage |
   |---|---|---|---|
   | Australia | GST | 10% | complete |
   | Canada | GST | 5% | partial: provinces add HST/PST |
   | China | VAT | 13% | partial: 9%/6% for some goods/services |
   | India | GST | 18% | partial: 0/5/18/40% slabs by product |
   | Israel | VAT | 18% | complete |
   | Japan | Consumption tax | 10% | complete |
   | Mexico | IVA | 16% | partial: 8% border region |
   | New Zealand | GST | 15% | complete |
   | Norway | MVA | 25% | complete |
   | Philippines | VAT | 12% | complete |
   | Singapore | GST | 9% | complete |
   | South Africa | VAT | 15% | complete |
   | South Korea | VAT | 10% | complete |
   | Switzerland | MWST | 8.1% | complete |
   | United Kingdom | VAT | 20% | complete |
   | Türkiye | KDV | 20% | partial: 10%/1% reduced |
   | Thailand | VAT | 7% (temporary, until 30 Sep 2027) | complete |
   | Iceland | VSK | 24% | complete |
   | Faroe Islands | MVG | 25% | complete |
   | Jersey | GST | 5% | complete |
   | Isle of Man | VAT (UK rules) | 20% | complete |
   | Monaco | TVA (French rules) | 20% | complete |
   | Liechtenstein | MWST (Swiss rules) | 8.1% | complete |
   | Andorra | IGI | 4.5% | partial: 0/1/2.5/9.5% |
   | Guadeloupe, Martinique, Réunion | TVA | 8.5% | complete |
   | Panama | ITBMS | 7% | partial: 10%/15% on some goods |
   | Namibia, Lesotho | VAT | 15% | complete |
   | United States | none (no national VAT/sales tax) | — | states/cities set sales tax; user can enter it |
   | Hong Kong, Guernsey, French Guiana, Mayotte | none (no VAT/GST) | — | stated by official source |

   In the country picker, **tax ✓** marks countries with a verified rate and **no VAT** marks
   countries with no national VAT/GST.

   Safeguards: a rule is **not used for dates before it came into force**; a rule not re-checked
   for 180 days shows a "re-check" warning; "partial" rules show what they do not cover.
   **To update a rule:** edit `tax_rules.json` (rate, `effective_from`, `source_url`,
   `verified_on`, optional `valid_until` for temporary rates), then run `python -m pytest`.
   A temporary rate (Thailand) is **not used after `valid_until`** until it is re-checked.
   Not in the official list (no government page confirmed it, checked Dec 2026), so these use PwC
   reference rates instead: Indonesia, Malaysia, Montenegro, Ecuador, El Salvador, Puerto Rico.
3. **PwC reference rates (80 countries, plus 9 with no VAT):** `backend/app/data/tax_reference.json`,
   from the PwC Worldwide Tax Summaries VAT quick chart (retrieved 2026-12-06). Used **only** when
   there is no EU or official rule. Shown with status **"reference"** and a blue "tax ref" badge,
   never as "verified". The user can type a different rate to replace it. Examples: Nigeria 7.5%,
   Kenya 16%, UAE 5%, Saudi Arabia 15%, Egypt 14%, Argentina 21%, Vietnam 10%, Indonesia 12%,
   Malaysia sales tax 10%. Brazil is not included (no single national rate).
4. **Any other country:** tax is "not available", unless the user types a rate (shown as unverified).

In total, **137 countries** get the destination tax automatically (57 verified + 80 reference),
and 14 more are known to have no national VAT/GST.

There is no free, official, worldwide tax-rate API (checked December 2026). Other options:

| Option | Coverage | Limitation |
|---|---|---|
| Stripe Tax API | Many countries | Needs a Stripe account; only calculates tax where your business is registered |
| Avalara AvaTax | Worldwide | Commercial account required |
| National tax authorities | One country each | Web pages/PDFs, not APIs; added one by one to `tax_rules.json` with source and date |

**The tax model is deliberately simple** (shown as "Assumptions" in the app): destination country's
standard rate, applied to the converted amount treated as a net price. Reduced rates, exemptions,
customs duty and fees come in later phases.

GlobeTax always says which source a number came from: ECB or market rate; EU TEDB, official
rule, PwC reference, or user-entered tax.

---

## 9. Roadmap

1. ✅ Real-time currency converter
2. ✅ Historical currency analytics (charts with Recharts)
3. Country database and tax rule database (PostgreSQL, SQLAlchemy, Alembic)
4. Country-specific VAT/GST calculation
5. Import duty and HS code integration
6. Transaction fee calculator
7. Explainable unified cost engine
8. Data freshness and reliability engine
9. Multi-country cost comparison
10. User dashboard and authentication
11. React Native mobile application
12. Testing, deployment and research evaluation
