# GlobeTax

**Explainable Global Currency Conversion and Cross-Border Tax Intelligence Platform**

GlobeTax estimates the full cost of international transactions (exchange rates, VAT/GST,
customs duties and fees) and shows **where every number came from and how it was calculated**.
It is built in phases. **Done: Phase 1 (currency converter + destination tax), Phase 2 (currency analytics) and
Phase 3 (country & tax-rule database).**

> GlobeTax gives estimates for information only. It is not financial, legal or tax advice.

---

## Phase 1 status

| Feature | Status |
|---|---|
| FastAPI backend with Frankfurter API integration | âœ… |
| Simple flow: enter amount â†’ pick **From country** and **To country** â†’ press **Convert** | âœ… |
| **Converted amount + tax = total**, with every step explained | âœ… |
| Verified VAT for the 27 EU countries, **live from the European Commission (TEDB)** | âœ… |
| Destination tax for 36 more countries (UK, India, Japan, Canada, Australia, TÃ¼rkiye, Thailand, â€¦) from **official government sources**, with source link, in-force date and check date | âœ… |
| "tax âœ“" / "no VAT" badges in the country picker; result shows the country name with the tax and total | âœ… |
| All 246 countries convertible: ECB rates first, market-rate fallback (labelled) for other currencies | âœ… |
| Only exact rates from official sources; no estimated or third-party (PwC) tax rates (removed in Phase 3) | âœ… |
| Every amount shown rounded **and** as its exact unrounded value | âœ… |
| No exchange rate at all: destination tax still applied to the original amount | âœ… |
| Other countries: tax marked "unavailable", or a rate the user types (labelled unverified) | âœ… |
| 246 countries with flags; currency per country from ISO 4217 (SIX Group) | âœ… |
| Countries whose currency has no rate source are shown as "no rate" (never guessed) | âœ… |
| Currency conversion using `Decimal` arithmetic | âœ… |
| Swap countries | âœ… |
| Exchange rate + inverse rate display | âœ… |
| Rate date, retrieval timestamp, source | âœ… |
| Optional historical date (weekend/holiday fallback is explained) | âœ… |
| Step-by-step calculation explanation (`C = A Ã— R`, rounding) | âœ… |
| Latest rates for popular currencies | âœ… |
| Error handling (invalid input, provider timeout/offline, backend offline) | âœ… |
| Responsive navy/white UI with blue and teal accents | âœ… |
| 59 automated backend tests + 5 live API tests (Phase 1) | âœ… |

## Phase 2 status: Currency analytics (page **Analytics**, `/analytics`)

| Feature | Status |
|---|---|
| `GET /api/historical-rates`: real ECB time series from Frankfurter (no invented or interpolated values) | âœ… |
| Historical exchange-rate line chart (Recharts), crosshair tooltip with the exact published values | âœ… |
| Compare up to 5 currencies against any ECB base currency; each currency keeps its own colour | âœ… |
| **% change** view (all currencies on one axis, 0% = first date) and **Rate** view (one currency) | âœ… |
| Daily and monthly (month-end) trends | âœ… |
| Range presets 1M / 3M / 6M / 1Y / 5Y / 10Y and a custom date range (back to 4 Jan 1999) | âœ… |
| Per currency: latest rate, change and % change, high / low with dates, average | âœ… |
| Historical data table (newest first) + **CSV download** of the exact values | âœ… |
| Source, retrieval time, definitions of every figure, and notes (e.g. weekend start date moved) | âœ… |
| Loading state that keeps the old chart visible, readable error messages with Retry, phone layout | âœ… |
| 91 automated backend tests + 8 live API tests (in total) | âœ… |

Analytics covers only currencies with official ECB rates (about 30). Market-rate currencies
(e.g. NGN, KES) are refused with a clear message instead of a made-up history.

## Phase 3 status: Country & tax-rule database (page **Countries**, `/countries`)

| Feature | Status |
|---|---|
| SQLAlchemy models + Alembic migrations: `countries`, `currencies`, `country_currencies`, `tax_rules`, `data_sources`, `seed_state` | âœ… |
| SQLite file by default (nothing to install); PostgreSQL by setting `DATABASE_URL` | âœ… |
| Tables created/upgraded automatically at startup; seed files re-loaded automatically when they change | âœ… |
| Tax rates stored as exact decimal text (`"8.1"`), never as floating point | âœ… |
| Database checks: valid kind/status/coverage, a rate only for "standard" rules, real country codes | âœ… |
| Rate history: several rules per country; the rule in force on the calculation date is used | âœ… |
| `GET /api/countries/{code}`, `GET /api/tax-rules`, `GET /api/data-sources`, `GET /api/database/status` | âœ… |
| Countries page: search, filters (verified / no VAT / no verified rate yet), country detail with rule history and source links, database status | âœ… |
| 107 automated backend tests + 9 live API tests (in total) | âœ… |

---

## 1. Folder structure

```
globetax/
â”œâ”€â”€ README.md                     â† this file
â”œâ”€â”€ .gitignore
â”œâ”€â”€ start-dev.ps1                 â† Windows: install (first time) + start both servers
â”œâ”€â”€ start-dev.sh                  â† Ubuntu: install (first time) + start both servers
â”œâ”€â”€ backend/                      â† Python / FastAPI API server
â”‚   â”œâ”€â”€ requirements.txt          â† runtime libraries (pinned versions)
â”‚   â”œâ”€â”€ requirements-dev.txt      â† + test libraries
â”‚   â”œâ”€â”€ .env.example              â† optional settings (copy to .env)
â”‚   â”œâ”€â”€ pytest.ini                â† test configuration
â”‚   â”œâ”€â”€ alembic.ini               â† database migration settings (Phase 3)
â”‚   â”œâ”€â”€ migrations/versions/      â† database migrations (0001 = initial schema)
â”‚   â”œâ”€â”€ globetax.db               â† local SQLite database (created automatically, not in Git)
â”‚   â”œâ”€â”€ app/
â”‚   â”‚   â”œâ”€â”€ main.py               â† creates the FastAPI app, CORS, request logging, routers
â”‚   â”‚   â”œâ”€â”€ core/
â”‚   â”‚   â”‚   â”œâ”€â”€ config.py         â† settings read from environment variables / .env
â”‚   â”‚   â”‚   â”œâ”€â”€ errors.py         â† error classes + uniform JSON error responses
â”‚   â”‚   â”‚   â””â”€â”€ logging.py        â† log format
â”‚   â”‚   â”œâ”€â”€ db/                   â† Phase 3: models.py (tables), session.py, seed.py, reference.py (in-memory snapshot)
â”‚   â”‚   â”œâ”€â”€ data/                 â† seed files loaded into the database
â”‚   â”‚   â”‚   â”œâ”€â”€ country_currencies.json â† country â†’ currency snapshot (ISO 4217 + ISO 3166), with sources
â”‚   â”‚   â”‚   â””â”€â”€ tax_rules.json    â† non-EU national tax rates, each with official source + check date
â”‚   â”‚   â”œâ”€â”€ services/
â”‚   â”‚   â”‚   â”œâ”€â”€ frankfurter.py    â† HTTP client for Frankfurter: timeouts, Decimal parsing, caching, time series
â”‚   â”‚   â”‚   â”œâ”€â”€ analytics.py      â† Phase 2 maths: month-end values, % change, high/low/average (Decimal)
â”‚   â”‚   â”‚   â”œâ”€â”€ market_rates.py   â† market-rate fallback (currency-api) for non-ECB currencies
â”‚   â”‚   â”‚   â”œâ”€â”€ eu_vat.py         â† client for the European Commission TEDB VAT service (SOAP/XML)
â”‚   â”‚   â”‚   â”œâ”€â”€ tax_rules.py      â† loads tax_rules.json; in-force date and "needs re-check" logic
â”‚   â”‚   â”‚   â”œâ”€â”€ conversion.py     â† shared conversion logic (used by /convert and /total-cost)
â”‚   â”‚   â”‚   â”œâ”€â”€ countries.py      â† loads the country snapshot, picks the convertible currency
â”‚   â”‚   â”‚   â””â”€â”€ money.py          â† pure Decimal maths: C = A Ã— R, ISO 4217 rounding
â”‚   â”‚   â”œâ”€â”€ tax_engine/
â”‚   â”‚   â”‚   â””â”€â”€ vat.py            â† T = B Ã— v / 100, Total = B + T (Decimal, rounded per currency)
â”‚   â”‚   â”œâ”€â”€ schemas/currency.py   â† exact JSON response shapes (Pydantic models)
â”‚   â”‚   â””â”€â”€ api/
â”‚   â”‚       â”œâ”€â”€ deps.py           â† shared helpers (currency-code validation)
â”‚   â”‚       â””â”€â”€ routes/
â”‚   â”‚           â”œâ”€â”€ health.py     â† GET /api/health
â”‚   â”‚           â”œâ”€â”€ total_cost.py â† POST /api/total-cost/calculate (converted + tax = total)
â”‚   â”‚           â”œâ”€â”€ analytics.py  â† GET /api/historical-rates (Phase 2)
â”‚   â”‚           â””â”€â”€ currency.py   â† GET /api/countries, /api/currencies, /api/exchange-rates, /api/convert
â”‚   â”œâ”€â”€ scripts/
â”‚   â”‚   â””â”€â”€ build_country_data.py â† regenerates data/country_currencies.json from SIX + pycountry
â”‚   â””â”€â”€ tests/
â”‚       â”œâ”€â”€ conftest.py           â† test fixtures (clearly labelled MOCK data, tests only)
â”‚       â”œâ”€â”€ test_money.py         â† Decimal precision + rounding
â”‚       â”œâ”€â”€ test_api.py           â† endpoints, validation, timeouts, provider errors
â”‚       â”œâ”€â”€ test_total_cost.py    â† converted + tax = total, every tax source
â”‚       â”œâ”€â”€ test_analytics.py     â† historical-rate retrieval, monthly values, statistics, validation
â”‚       â””â”€â”€ test_live_frankfurter.py â† optional tests against the real API
â””â”€â”€ frontend/                     â† React + Vite + TypeScript + Tailwind CSS
    â”œâ”€â”€ package.json              â† scripts and libraries
    â”œâ”€â”€ vite.config.ts            â† dev server; forwards /api to the backend
    â”œâ”€â”€ tsconfig.json             â† TypeScript settings
    â”œâ”€â”€ index.html                â† HTML shell
    â”œâ”€â”€ .env.example
    â”œâ”€â”€ public/favicon.svg
    â””â”€â”€ src/
        â”œâ”€â”€ main.tsx              â† React entry point
        â”œâ”€â”€ App.tsx               â† routes
        â”œâ”€â”€ index.css             â† Tailwind + GlobeTax design tokens
        â”œâ”€â”€ lib/api.ts            â† typed API client, timeouts, readable errors
        â”œâ”€â”€ lib/format.ts         â† number/date formatting on decimal strings
        â”œâ”€â”€ hooks/useCountries.ts â† loads the country list
        â”œâ”€â”€ components/           â† Layout, CountrySelect (searchable, with flags), Flag, ErrorAlert
        â”œâ”€â”€ features/converter/   â† TotalResult (C + T = Total, step-by-step), LatestRates
        â”œâ”€â”€ features/analytics/   â† RateChart (Recharts), StatsTiles, HistoryTable (+ CSV)
        â””â”€â”€ pages/                â† ConverterPage, AnalyticsPage (loaded on demand), NotFoundPage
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
| 3 | Type `1000`, press **Convert** (or Enter) | Summary: Converted amount â‰ˆ 925 EUR, **+ VAT 19% (verified)**, **= Total**. |
| 4 | Read Step 1, 2 and 3 below | Step 1 `C = A Ã— R`; Step 2 `T = B Ã— v / 100` with source TEDB, record date, reduced rates; Step 3 `Total = C + T`. Check the numbers add up. |
| 5 | Change **To country** to France (type `fra`) | Blue hint "You changed the inputs. Press Convertâ€¦". Convert â†’ VAT 20%. |
| 6 | Change **To country** to India, **Convert** | Green note "national tax rate will be applied automatically". Result: **GST 18% (verified)**, "checked by GlobeTax onâ€¦", an amber "Partial coverage" note (0/5/18/40% slabs), Step 2 shows "Rate in force since 22 Sep 2025" and the GST Council source link. |
| 7 | Change **To country** to Brazil, **Convert** with the rate box empty | Amber "Tax rate for Brazil (optional)" box. Tax "not available", Total "(tax not included)". No tax is invented. |
| 8 | Type `17` in the tax-rate box, **Convert** | "Tax 17% (your rate)", amber note "entered by you and has not been verified", total includes it. (United States works the same way: no national tax, you can enter your state sales-tax rate.) |
| 9 | Pick **To country** Nigeria, **Convert** | Rate type "market rate" (NGN has no ECB rate). Tax "not available": no verified official rate is stored, so none is estimated (you can type one). |
| 10 | Pick **Japan**, press **Convert** | The result has **no decimals** (JPY has 0 minor units). |
| 11 | Type `12abc` and press **Convert** | Red hint "Enter a positive numberâ€¦". No request is sent. |
| 12 | Click "Use a past dateâ€¦", choose `13/01/2024` (a Saturday), **Convert** | Rate date 12 Jan 2024, plus an amber note explaining why. |
| 13 | Stop the backend and reload | Red alert "Cannot reach the GlobeTax backendâ€¦" with a Retry button. |
| 14 | Start the backend again, click **Retry** | Countries load again. |
| 15 | Narrow the window or use phone view (F12 â†’ device toolbar) | Layout stacks into one column; nothing overflows. |

**Analytics page (Phase 2):** click **Analytics** in the top bar (http://localhost:5173/analytics).

| # | Do this | Expected result |
|---|---|---|
| A1 | Open the page | Base USD; EUR, GBP, INR, JPY chips; range **1Y**, **Daily**, **% change**. A 4-line chart, a legend, labels at the line ends, 4 statistic cards, a data table, and a "Where these numbers come from" box. |
| A2 | Hover over the chart | A vertical line and a box with the date, each rate, and its % change since the start. |
| A3 | Remove GBP, INR and JPY (Ã— on the chips) | One line remains; **Rate** becomes clickable. Click it: the chart shows "EUR per 1 USD". |
| A4 | Click **Monthly**, then **10Y** | About 121 month-end points over 10 years. |
| A5 | Choose **Custom**, set From `2020-01-01`, To `2020-12-31` | The chart, cards and table update for 2020 only. The old chart stays (faded) while loading. |
| A6 | Choose **Daily** with Custom From `2000-01-01` | Red message "Daily data is limited to 10 years per request. Choose the monthly viewâ€¦". |
| A7 | Click **Download CSV** | A `.csv` file with date, rate and % change columns. |
| A8 | Change **Base currency** to EUR | EUR's chip turns grey (it's the base, so it isn't drawn); the other currencies are shown against EUR. |
| A9 | Add a 5th currency with "Add currencyâ€¦" | The new colour is unused; the existing currencies keep their colours. The add box disappears at 5. |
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
| `symbols` | yes | 1â€“5 comma-separated currency codes, e.g. `EUR,INR` |
| `start` | yes | First date, `YYYY-MM-DD`, not before `1999-01-04` |
| `end` | no (default today) | Last date, not in the future |
| `interval` | no (default `daily`) | `daily`, or `monthly` (last published rate of each month). Daily ranges are limited to 10 years. |

Response: `points` (date, `rates`, `change_pct` since the first point), `stats` per currency
(start/end rate, `change`, `change_pct`, `high`/`low` with dates, `average`, `observations`),
`first_date` / `last_date` (actual published dates), `source`, `retrieved_at`, `definitions`
(how each figure is computed) and `notes`. All numbers are decimal strings.
`% change = (end âˆ’ start) / start Ã— 100`, rounded to 4 decimals.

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
  "formula": "C = A Ã— R",
  "calculation": "100 Ã— 0.92584 = 92.584",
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
| 422 | `validation_error` | Amount missing, â‰¤ 0, not a number, or more than 8 decimals |
| 502 | `upstream_unavailable` / `upstream_bad_response` | Provider unreachable or returned bad data |
| 504 | `upstream_timeout` | Provider did not answer within the timeout |

---

## 6. Running the tests

From `backend` with the virtual environment active:

```bash
pytest
```
Expected: `107 passed, 9 skipped`. The 9 skipped are the live tests. The tests use their own
temporary database file, never your `globetax.db`.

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
automated tests to check GlobeTax's own logic (e.g. that 3 Ã— 150.5 JPY rounds to 452).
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
| Analytics says "ECB reference rates â€¦ do not cover: NGN" | Historical analytics only has ECB currencies | Expected: pick an ECB currency. The converter still handles NGN with market rates |
| Analytics chart starts a day or two before the chosen date | The chosen start was a weekend/holiday | Expected: the note under the chart says which published rate was used |
| Blank page + "Invalid hook call" in the browser console after `npm install` | Vite's dev cache was rebuilt while the page was open | Reload the page (Ctrl + F5); if it persists, stop `npm run dev`, delete `frontend/node_modules/.vite`, start again |

---

## 8. Data sources

| Source | Used for | Coverage | Update frequency | Notes |
|---|---|---|---|---|
| [Frankfurter](https://frankfurter.dev/) (`api.frankfurter.dev/v1`) | Exchange rates, currency list | About 30 currencies (ECB reference set) | Once per working day, around 16:00 CET | Free, no API key. Reference rates, not retail/bank rates. |
| ISO 4217 List One ([SIX Group](https://www.six-group.com/en/products-services/financial-information/data-standards.html)), published 2026-09-17 | Which currency each country uses | 246 countries and territories | Updated by SIX when currencies change | Snapshot in `backend/app/data/country_currencies.json`, with source and generation date inside. |
| ISO 3166-1 via [pycountry](https://pypi.org/project/pycountry/) 26.2.16 | Country codes (for flags) and display names | All ISO countries | Package releases | Used only when building the snapshot. |
| ISO 4217 minor units (SIX Group) | Decimal places per currency for rounding | All ISO currencies | Changes rarely | Table in `backend/app/services/money.py`, then the SIX values in the country snapshot. Unknown codes fall back to 2 decimals and are flagged. |
| [currency-api](https://github.com/fawazahmed0/exchange-api) (market rates) | Exchange rates for currencies the ECB does not publish | ~300 currencies | Daily | Free, no key. Fallback only; labelled "market rate" in results. |
| [European Commission TEDB](https://ec.europa.eu/taxation_customs/tedb/) VAT retrieval web service | Standard VAT rate of the destination country, reduced rates (info), record date | 27 EU member states | Live on every request (cached 6 h) | Official, free, no key. SOAP/XML at `https://ec.europa.eu/taxation_customs/tedb/ws/`. Greece is "EL". Regional/import entries (e.g. Canary Islands) are not used as the main rate. |
| [country-flag-icons](https://www.npmjs.com/package/country-flag-icons) (MIT) | Flag images | ~265 flags | Package releases | Bundled offline, no external requests. |

**Refreshing the country data** (from `backend`, venv active):
```bash
python scripts/build_country_data.py
```
It downloads the latest ISO 4217 list from SIX and prints anything it could not match.

**Which exchange rate is used:**

1. **Official ECB rate (Frankfurter)** whenever both currencies have one (~30 currencies,
   105 countries). The European Central Bank's published daily rate, used exactly as published
   (the ECB calls these "euro foreign exchange reference rates").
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
2. **Stored official rules (36 countries, plus 5 with no national VAT):** the `tax_rules` database
   table, loaded from `backend/app/data/tax_rules.json` (see section 10). Each rule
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
   | TÃ¼rkiye | KDV | 20% | partial: 10%/1% reduced |
   | Thailand | VAT | 7% (temporary, until 30 Sep 2027) | complete |
   | Iceland | VSK | 24% | complete |
   | Faroe Islands | MVG | 25% | complete |
   | Jersey | GST | 5% | complete |
   | Isle of Man | VAT (UK rules) | 20% | complete |
   | Monaco | TVA (French rules) | 20% | complete |
   | Liechtenstein | MWST (Swiss rules) | 8.1% | complete |
   | Andorra | IGI | 4.5% | partial: 0/1/2.5/9.5% |
   | Guadeloupe, Martinique, RÃ©union | TVA | 8.5% | complete |
   | Panama | ITBMS | 7% | partial: 10%/15% on some goods |
   | Namibia, Lesotho | VAT | 15% | complete |
   | United Arab Emirates, Oman | VAT | 5% | complete (zero-rated/exempt items exist) |
   | Kenya | VAT | 16% (since 1 Jan 2021) | complete |
   | Chile | IVA | 19% | complete |
   | Colombia | IVA | 19% | partial: 5% on some goods |
   | Morocco | TVA | 20% | partial: 7/10/14% on some goods/services |
   | United States | none (no national VAT/sales tax) | â€” | states/cities set sales tax; user can enter it |
   | Hong Kong, Guernsey, French Guiana, Mayotte | none (no VAT/GST) | â€” | stated by official source |

   In the country picker, **tax âœ“** marks countries with a verified rate and **no VAT** marks
   countries with no national VAT/GST.

   Safeguards: a rule is **not used for dates before it came into force**; a rule not re-checked
   for 180 days shows a "re-check" warning; "partial" rules show what they do not cover.
   **To update a rule:** edit `tax_rules.json` (rate, `effective_from`, `source_url`,
   `verified_on`, optional `valid_until` for temporary rates), run `python -m pytest`, then
   restart the backend: it notices the file changed and reloads the database. To record a rate
   change, **add** a second rule for the country with the new `effective_from` and set
   `valid_until` on the old one: GlobeTax then uses whichever rule was in force on the
   calculation date.
   A temporary rate (Thailand) is **not used after `valid_until`** until it is re-checked.
   Not in the official list because no government page confirmed them (checked Dec 2026):
   Indonesia, Malaysia, Montenegro, Ecuador, El Salvador, Puerto Rico, Saudi Arabia, Bahrain,
   Nigeria, Egypt, Argentina, Russia, Ukraine, Pakistan (official page unreachable or rate not
   stated in readable text), and Vietnam (temporary 8% rate with exclusions until 2026-12-31).
3. **Any other country:** tax is "not available", unless the user types a rate (shown as unverified).
   **No estimated or third-party rates are used.** (PwC reference rates were removed on
   2026-12-06 at the user's request: only exact rates from official sources are applied.)

In total, **63 countries** get a verified destination tax automatically (27 EU live + 36 official
rules), and 5 more are confirmed to have no national VAT/GST. The **Countries** page lists every
country and shows which ones still need an official rate.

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
rule, or user-entered tax. Every amount is shown rounded to the currency's decimal places **and**
as its exact unrounded value (e.g. `1,143.01 EUR`, exact `1143.0050304`).

---

## 9. Roadmap

1. âœ… Real-time currency converter
2. âœ… Historical currency analytics (charts with Recharts)
3. âœ… Country database and tax rule database (SQLAlchemy, Alembic; SQLite by default, PostgreSQL-ready)
4. Country-specific VAT/GST calculation
5. Import duty and HS code integration
6. Transaction fee calculator
7. Explainable unified cost engine
8. Data freshness and reliability engine
9. Multi-country cost comparison
10. User dashboard and authentication
11. React Native mobile application
12. Testing, deployment and research evaluation

---

## 10. Database (Phase 3)

GlobeTax stores countries, currencies, tax rules and their sources in a database.

**Where it is:** by default a single file, `backend/globetax.db` (SQLite). Nothing to install, the
same on Windows and Ubuntu. It is **created automatically** the first time the backend starts, and
is not committed to Git (it can always be rebuilt).

**Where the data comes from:** the version-controlled seed files, which you edit (never the
database by hand):

| File | Contents |
|---|---|
| `backend/app/data/country_currencies.json` | 246 countries + ISO 4217 currencies (SIX Group) |
| `backend/app/data/tax_rules.json` | National tax rules, each with its official source and check date |

When the backend starts it (1) runs the Alembic migrations, (2) compares the seed files with the
version stored in the database (SHA-256) and re-loads them if they changed, (3) reads the data
into memory for fast calculations. A seed file with a mistake (EU country, rate over 100, missing
source URL, unknown country) is refused with a clear error instead of being loaded.

| Table | What it holds |
|---|---|
| `data_sources` | Name, URL and kind (`standard`, `official_publication`, `live_api`) of every source |
| `currencies` | ISO 4217 code, name, decimal places |
| `countries` | ISO 3166-1 code and name |
| `country_currencies` | Which currencies each country uses, in order |
| `tax_rules` | Tax name, `standard`/`none`, exact rate (text), `effective_from`, `valid_until`, coverage, note, status `verified`, source, `verified_on` |
| `seed_state` | Seed version and load time |
| `alembic_version` | Migration the schema is at |

**Useful commands** (from `backend`, venv active):

```bash
python -m alembic upgrade head  # create/update the tables (also done at startup)
python -m alembic current       # show the schema version
python -m app.db.seed           # load the seed files now (only if they changed)
python -m app.db.seed --force   # always reload
```

Look inside the database: `http://127.0.0.1:8000/api/database/status`, or open `globetax.db` with
[DB Browser for SQLite](https://sqlitebrowser.org/) (Windows: installer; Ubuntu:
`sudo apt install sqlitebrowser`).

**Start from scratch:** stop the backend, delete `backend/globetax.db`, start the backend again.

**Using PostgreSQL instead** (optional):

Ubuntu:
```bash
sudo apt install postgresql
sudo -u postgres createuser --pwprompt globetax      # choose a password
sudo -u postgres createdb --owner globetax globetax
pip install "psycopg[binary]"
```
Windows: install PostgreSQL from https://www.postgresql.org/download/windows/ , then in
"SQL Shell (psql)": `CREATE USER globetax WITH PASSWORD 'your-password'; CREATE DATABASE globetax OWNER globetax;`
and in the backend venv: `pip install "psycopg[binary]"`.

Then add to `backend/.env`:
```
DATABASE_URL=postgresql+psycopg://globetax:your-password@localhost:5432/globetax
```
and restart the backend: the tables are created and filled automatically.

**API endpoints:**

```bash
curl "http://127.0.0.1:8000/api/countries/IN"              # one country: currencies, rate source, tax rules
curl "http://127.0.0.1:8000/api/tax-rules"                 # all stored rules (?country=IN&kind=standard&date=2027-10-01)
curl "http://127.0.0.1:8000/api/data-sources"              # every source + how many rules cite it
curl "http://127.0.0.1:8000/api/database/status"           # backend, schema version, seed version, row counts
```

**Browser checklist (Countries page, http://localhost:5173/countries):**

| # | Do this | Expected result |
|---|---|---|
| D1 | Open **Countries** in the top bar | 246 countries; counts on the filter buttons (Verified tax rate 63, No national VAT 5, No verified rate yet 178). |
| D2 | Type `inr` in Search | India and Bhutan (both use INR). |
| D3 | Click **India** | Detail: INR (2 decimals), official ECB rate, "GST 18% from GST Councilâ€¦", rule history with in-force date and source link. |
| D4 | Click **Germany** | "fetched live from the European Commission (TEDB)". |
| D5 | Click **No verified rate yet**, then Nigeria | Amber note: no verified official rate stored, GlobeTax does not estimate it. |
| D6 | Look at the **Database** card | sqlite Â· schema 0001 Â· load time Â· the two seed files. |

**Troubleshooting:**

| Problem | Fix |
|---|---|
| `ImportError: DLL load failed â€¦ Application Control policy has blocked this file` (Windows) | Windows Smart App Control blocked a compiled library. Use the pinned `sqlalchemy==2.0.59` from `requirements.txt` (`pip install -r requirements.txt`); it falls back to pure Python. |
| `tax_rules.json has problems: â€¦` at startup | Fix the listed line in the seed file and restart. |
| `database is locked` | Close DB Browser for SQLite (or other programs using `globetax.db`) and retry. |
| Want a clean database | Stop the backend, delete `backend/globetax.db`, start it again. |
