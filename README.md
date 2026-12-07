# GlobeTax

**Explainable Global Currency Conversion and Cross-Border Tax Intelligence Platform**

GlobeTax estimates the full cost of international transactions (exchange rates, VAT/GST,
customs duties and fees) and shows **where every number came from and how it was calculated**.
It is built in phases. **Done: Phase 1 (currency converter + destination tax), Phase 2 (currency analytics),
Phase 3 (country & tax-rule database), Phase 4 (VAT/GST calculator), Phase 5 (import duty & HS codes),
Phase 8 (data freshness & source monitoring) and Phase 9 (multi-country comparison).**

> GlobeTax gives estimates for information only. It is not financial, legal or tax advice.

- **GitHub repository:** https://github.com/kurapatisrivasyaswanthreddy-png/currency_conveter
- What changed and when: see [CHANGELOG.md](CHANGELOG.md).

### Deployment

- **Website (Netlify):** https://globetax.netlify.app
- **API (Railway):** https://globetax-production-44478a96.up.railway.app/api/health
- **API proxy:** Netlify forwards `/api/*` to the Railway API (`netlify.toml` → `API_ORIGIN`).

---

## Phase 1 status

| Feature | Status |
|---|---|
| FastAPI backend with Frankfurter API integration | ✅ |
| Simple flow: enter amount → pick **From country** and **To country** → press **Convert** | ✅ |
| **Converted amount + tax = total**, with every step explained | ✅ |
| Verified VAT for the 27 EU countries, **live from the European Commission (TEDB)** | ✅ |
| Destination tax for 39 more countries (UK, India, Japan, Canada, Australia, Türkiye, Thailand, …) from **official government sources**, with source link, in-force date and check date | ✅ |
| "tax ✓" / "no VAT" badges in the country picker; result shows the country name with the tax and total | ✅ |
| All 246 countries convertible: ECB rates first, market-rate fallback (labelled) for other currencies | ✅ |
| Only exact rates from official sources; no estimated or third-party (PwC) tax rates (removed in Phase 3) | ✅ |
| Every amount shown rounded **and** as its exact unrounded value | ✅ |
| No exchange rate at all: destination tax still applied to the original amount | ✅ |
| Other countries: tax marked "unavailable", or a rate the user types (labelled unverified) | ✅ |
| 246 countries with flags; currency per country from ISO 4217 (SIX Group) | ✅ |
| Countries whose currency has no rate source are shown as "no rate" (never guessed) | ✅ |
| Currency conversion using `Decimal` arithmetic | ✅ |
| Swap countries | ✅ |
| Exchange rate + inverse rate display | ✅ |
| Rate date, retrieval timestamp, source | ✅ |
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

Analytics covers only currencies with official ECB rates (about 30). Market-rate currencies
(e.g. NGN, KES) are refused with a clear message instead of a made-up history.

## Phase 3 status: Country & tax-rule database (page **Countries**, `/countries`)

| Feature | Status |
|---|---|
| SQLAlchemy models + Alembic migrations: `countries`, `currencies`, `country_currencies`, `tax_rules`, `data_sources`, `seed_state` | ✅ |
| SQLite file by default (nothing to install); PostgreSQL by setting `DATABASE_URL` | ✅ |
| Tables created/upgraded automatically at startup; seed files re-loaded automatically when they change | ✅ |
| Tax rates stored as exact decimal text (`"8.1"`), never as floating point | ✅ |
| Database checks: valid kind/status/coverage, a rate only for "standard" rules, real country codes | ✅ |
| Rate history: several rules per country; the rule in force on the calculation date is used | ✅ |
| `GET /api/countries/{code}`, `GET /api/tax-rules`, `GET /api/data-sources`, `GET /api/database/status` | ✅ |
| Countries page: search, filters (verified / no VAT / no verified rate yet), country detail with rule history and source links, database status | ✅ |
| 107 automated backend tests + 9 live API tests (in total) | ✅ |

## Phase 4 status: VAT/GST calculator (page **Tax**, `/tax`)

| Feature | Status |
|---|---|
| **Source country** (seller / from) and **destination country** (buyer / to); domestic or cross-border | ✅ |
| Destination principle: the destination's tax is applied; the source country's tax is not added | ✅ |
| Amount typed in the source currency and converted first (official ECB rate, or a labelled market rate) | ✅ |
| Source country shown: "exports 0%" only where its official source states it, otherwise "not verified" | ✅ |
| **Add tax** to a price without tax (`T = N × v / 100`, `G = N + T`) | ✅ |
| **Remove tax** from a price that includes it (`T = G × v / (100 + v)`, `N = G − T`) | ✅ |
| Rates only from official sources: 27 EU countries live (TEDB), 39 others from the `tax_rules` database | ✅ |
| **Other official rates** (reduced / zero / higher) per country, only where the official source states them; you pick the one for your product | ✅ |
| Only the country's official tax: no user-typed rates. A country without a verified rate gets no tax calculated (the API refuses typed-rate fields with 422) | ✅ |
| Calculation in the country's own currency (choice where a country has several), rounded to its ISO 4217 decimals; N + T = G exactly; exact unrounded values shown | ✅ |
| Step-by-step explanation, source link, in-force date, check date, partial-coverage and re-check warnings | ✅ |
| Optional past date (uses the rate in force on that date; future dates refused) | ✅ |
| `GET /api/vat/rates/{country}`, `POST /api/vat/calculate` | ✅ |
| Migration `0002`: `other_rates` column on `tax_rules` (exact decimal strings), checked when seeding | ✅ |
| Other official rates also shown on the Countries page rule history | ✅ |
| 128 automated backend tests + 10 live API tests (in total) | ✅ |

## Phase 5 status: Import duty & HS codes (page **Import duty**, `/import-duty`)

| Feature | Status |
|---|---|
| **United Kingdom**: live from the official UK Trade Tariff (HMRC) API, any past date supported | ✅ |
| **United States**: live from the official USITC Harmonized Tariff Schedule REST service (current schedule) | ✅ |
| Code search by words ("t-shirt") or first digits ("6109"); only declarable codes are offered | ✅ |
| Every published measure for a code: third-country duty, preferences (with countries), additional duties, import VAT; marked "applies to" / "not for" the origin | ✅ |
| Duty `D = V × d / 100` only when the official duty is a plain percentage; duties per kg/litre or mixed are shown **exactly as published** and not turned into a guessed amount | ✅ |
| UK import VAT `IV = (V + D) × v / 100` (GOV.UK rule), rate taken from the tariff's VAT measure for the code | ✅ |
| UK preferential rates applied only when you tick "claim" (rules of origin), never quotas or additional-code measures | ✅ |
| Customs value in another currency converted first (ECB or labelled market rate) | ✅ |
| Other destinations: no duty estimated or calculated; user-typed duty rates are not accepted | ✅ |
| Not included (and said so): anti-dumping/additional duties, US Chapter 99 duties, excise, fees | ✅ |
| `GET /api/tariff/search`, `GET /api/tariff/{destination}/{code}`, `POST /api/import-duty/calculate` | ✅ |

## Phase 8 status: Data freshness & source monitoring (page **Transparency**, `/transparency`)

| Feature | Status |
|---|---|
| Every live source's real requests are recorded (requests, errors, last success, last error, response time) | ✅ |
| "Check all sources now": asks each of the 5 live sources for a small piece of real data | ✅ |
| Data dates as the sources return them (ECB rate date, market snapshot date) and their age in days, flagged if older than expected (ECB > 4 days, market > 2 days) | ✅ |
| Stored tax rules: when each was last checked against its official source, which are due for re-check now and within 30 days | ✅ |
| A 404 from a source ("no such code") counts as a valid answer, not an outage; 5xx, 429 and no response count as errors | ✅ |
| `GET /api/system/sources`, `POST /api/system/check` | ✅ |

## Phase 9 status: Multi-country comparison (page **Compare**, `/compare`)

| Feature | Status |
|---|---|
| One net price, 2–10 destinations, compared side by side | ✅ |
| Per destination: converted amount, official VAT/GST (or "no national tax"), total in its own currency and in the source currency (`Total ÷ R`) | ✅ |
| Optional import duty for the UK and US (commodity code per destination); for the UK, import VAT on `V + D` replaces the VAT on the price | ✅ |
| Ranked lowest first; destinations with any part not calculable from official data are shown with the reason but **not ranked** | ✅ |
| Bar chart (one series, starts at zero, value labels, hover breakdown) + full breakdown table | ✅ |
| `POST /api/compare` | ✅ |
| 164 automated backend tests + 12 live API tests (in total) | ✅ |

## Calculation history (page **History**, `/history`)

| Feature | Status |
|---|---|
| Every successful calculation on Converter, Tax, Import duty and Compare is saved automatically | ✅ |
| Each entry shows the result **as it was then**, with its rate date and sources | ✅ |
| **Open** loads the same inputs back into the calculator; you press the button to recalculate with today's official data (a blue note says rates may have changed) | ✅ |
| Filter by calculator, grouped by day, delete one entry or clear all (with confirmation) | ✅ |
| Stored only in this browser (`localStorage`, last 100 calculations); nothing is sent to a server. Accounts come in Phase 10 | ✅ |

---

## 1. Folder structure

```
globetax/
├── README.md                     ← this file
├── CHANGELOG.md                  ← change history by phase, with Git commit codes
├── .gitignore
├── start-dev.ps1                 ← Windows: install (first time) + start both servers
├── start-dev.sh                  ← Ubuntu: install (first time) + start both servers
├── backend/                      ← Python / FastAPI API server
│   ├── requirements.txt          ← runtime libraries (pinned versions)
│   ├── requirements-dev.txt      ← + test libraries
│   ├── .env.example              ← optional settings (copy to .env)
│   ├── pytest.ini                ← test configuration
│   ├── alembic.ini               ← database migration settings (Phase 3)
│   ├── migrations/versions/      ← database migrations (0001 = initial schema, 0002 = other official rates)
│   ├── globetax.db               ← local SQLite database (created automatically, not in Git)
│   ├── app/
│   │   ├── main.py               ← creates the FastAPI app, CORS, request logging, routers
│   │   ├── core/
│   │   │   ├── config.py         ← settings read from environment variables / .env
│   │   │   ├── errors.py         ← error classes + uniform JSON error responses
│   │   │   └── logging.py        ← log format
│   │   ├── db/                   ← Phase 3: models.py (tables), session.py, seed.py, reference.py (in-memory snapshot)
│   │   ├── data/                 ← seed files loaded into the database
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
│   │   │   ├── monitor.py        ← Phase 8: records every real request per data source
│   │   │   ├── tariffs/          ← Phase 5: uk.py (UK Trade Tariff), us.py (USITC HTS), common.py
│   │   │   └── money.py          ← pure Decimal maths: C = A × R, ISO 4217 rounding
│   │   ├── tax_engine/
│   │   │   └── vat.py            ← add tax (T = N × v / 100) and remove tax (T = G × v / (100 + v)), Decimal
│   │   ├── schemas/currency.py   ← exact JSON response shapes (Pydantic models)
│   │   └── api/
│   │       ├── deps.py           ← shared helpers (currency-code validation)
│   │       └── routes/
│   │           ├── health.py     ← GET /api/health
│   │           ├── total_cost.py ← POST /api/total-cost/calculate (converted + tax = total)
│   │           ├── analytics.py  ← GET /api/historical-rates (Phase 2)
│   │           ├── reference_data.py ← GET /api/countries/{code}, /api/tax-rules, /api/data-sources (Phase 3)
│   │           ├── vat.py        ← GET /api/vat/rates/{country}, POST /api/vat/calculate (Phase 4)
│   │           ├── duty.py       ← /api/tariff/search, /api/tariff/{dest}/{code}, /api/import-duty/calculate (Phase 5)
│   │           ├── system.py     ← GET /api/system/sources, POST /api/system/check (Phase 8)
│   │           ├── compare.py    ← POST /api/compare (Phase 9)
│   │           └── currency.py   ← GET /api/countries, /api/currencies, /api/exchange-rates, /api/convert
│   ├── scripts/
│   │   └── build_country_data.py ← regenerates data/country_currencies.json from SIX + pycountry
│   └── tests/
│       ├── conftest.py           ← test fixtures (clearly labelled MOCK data, tests only)
│       ├── test_money.py         ← Decimal precision + rounding
│       ├── test_api.py           ← endpoints, validation, timeouts, provider errors
│       ├── test_total_cost.py    ← converted + tax = total, every tax source
│       ├── test_analytics.py     ← historical-rate retrieval, monthly values, statistics, validation
│       ├── test_database.py      ← migrations, seeding, constraints, database endpoints (Phase 3)
│       ├── test_vat.py           ← add/remove tax, official other rates, typed rates refused, rounding (Phase 4)
│       ├── tariff_mocks.py       ← MOCK UK/US tariff responses (tests only)
│       ├── test_import_duty.py   ← code search, measures, duty, UK import VAT, preferences (Phase 5)
│       ├── test_system.py        ← source monitoring and freshness (Phase 8)
│       ├── test_compare.py       ← comparison, ranking, duty in comparisons (Phase 9)
│       ├── test_live_tariffs.py  ← optional tests against the real UK and US tariffs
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
        ├── lib/history.ts        ← calculation history in this browser (localStorage); historyEntries.ts builds the summaries
        ├── hooks/useCountries.ts ← loads the country list
        ├── components/           ← Layout, CountrySelect (searchable, with flags), Flag, ErrorAlert
        ├── features/converter/   ← TotalResult (C + T = Total, step-by-step), LatestRates
        ├── features/analytics/   ← RateChart (Recharts), StatsTiles, HistoryTable (+ CSV)
        └── pages/                ← ConverterPage, AnalyticsPage (loaded on demand), CountriesPage, TaxPage,
                                     ImportDutyPage, ComparePage, TransparencyPage, HistoryPage, NotFoundPage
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
| 9 | Pick **To country** Nigeria, **Convert** | Rate type "market rate" (NGN has no ECB rate). Tax "not available": no verified official rate is stored, so none is estimated (you can type one). |
| 10 | Pick **Japan**, press **Convert** | The result has **no decimals** (JPY has 0 minor units). |
| 11 | Type `12abc` and press **Convert** | Red hint "Enter a positive number…". No request is sent. |
| 12 | Click "Use a past date…", choose `13/01/2024` (a Saturday), **Convert** | Rate date 12 Jan 2024, plus an amber note explaining why. |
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

**Tax page (Phase 4):** click **Tax** in the top bar (http://localhost:5173/tax).

| # | Do this | Expected result |
|---|---|---|
| T0 | Open the page, type `100`, **Calculate** | Source United States → destination Germany, "cross-border". 100 USD converted to EUR with the official ECB rate (step 1), then German VAT 19% on the EUR amount. A "Source country: United States" box says its tax is not added and no export rule is verified. |
| T0b | Set **Source country** to United Arab Emirates, currency EUR, **Calculate** | Green box: the UAE official source lists 0% for exports. |
| T1 | Set **Source country** = **Destination country** = Germany | "Domestic sale in Germany"; "Without tax" selected; rates **19% Standard rate** and **7% Reduced rate** (official, live); an "Official rates: Germany" card with the TEDB source. |
| T2 | Type `100`, press **Calculate** | Price without tax 100 EUR, VAT 19% = **19.00 EUR**, price with tax **119.00 EUR**, three steps. |
| T3 | Pick **Switzerland** as source and destination, choose **Including tax**, type `100`, **Calculate** | Net **92.51 CHF** (exact 92.5069…), VAT 8.1% **7.49 CHF** (exact 7.4930…), gross 100 CHF. Step 2 shows `100 × 8.1 / 108.1`. |
| T4 | Choose the **2.6%** rate, **Calculate** | "Official rate: Reduced rate (e.g. food, medicines)"; tax 2.53 CHF. |
| T5 | Pick **Albania** | Amber note: no verified rate, so no tax is calculated. No rate is offered and **Calculate** is disabled. |
| T6 | Pick **Japan**, amount `1001`, **Calculate** | Tax **100 JPY**, no decimals; the step says "rounded to 0 decimal places for JPY". |
| T7 | Pick **Panama** | Currency box offers PAB and USD. |
| T8 | Pick **United States** | "No national VAT/GST, according to the official source"; **Calculate** is disabled (state sales taxes are not national tax). |

**Import duty page (Phase 5):** click **Import duty** (http://localhost:5173/import-duty). Rates are live,
so the exact numbers may differ from these (checked 7 Dec 2026).

| # | Do this | Expected result |
|---|---|---|
| D1 | Origin China, destination United Kingdom; search `6109`, press **Search** | A list of declarable codes, e.g. `6109100010` "T-shirts, singlets… > Of cotton > T-shirts". |
| D2 | Click `6109100010` | An "Official measures" card: third-country duty 12.00 % "applies to China", import VAT 20.00 %; the measures for other countries are folded under "… other measures". |
| D3 | Customs value `1000`, **Calculate** | Duty 12% = **120.00 GBP**, import VAT 20% on 1,120.00 = **224.00 GBP**, total import taxes 344.00, value after import taxes **1,344.00 GBP**; 4 steps. |
| D4 | Change origin to Germany, tick **Claim a preferential rate**, **Calculate** | "Preferential rate claimed: 0.00 % (European Union)"; duty 0.00, import VAT 200.00. |
| D5 | Destination United States, type code `6109100004`, value `1000`, **Calculate** | General rate 16.5% → **165.00 USD**; note that the US has no national VAT and that Chapter 99 duties are not included. |
| D6 | Destination Germany | Amber note: no official tariff connected, so no duty is calculated; there is no rate box and **Calculate** is disabled. |

**Transparency page (Phase 8):** click **Transparency** (http://localhost:5173/transparency).

| # | Do this | Expected result |
|---|---|---|
| S1 | Open the page right after starting the backend | 5 sources, each "Not used since start"; the stored tax-rule summary (44 rules, 0 due for re-check). |
| S2 | Press **Check all sources now** | "every source answered"; the ECB row shows the newest rate date and "N days old" (green if ≤ 4); market rates likewise (≤ 2 days); the counters go up. |
| S3 | Stop your internet connection and press it again | The rows show red "Last request failed" (or the answer is served from GlobeTax's short cache, which the note explains). |

**Compare page (Phase 9):** click **Compare** (http://localhost:5173/compare).

| # | Do this | Expected result |
|---|---|---|
| C1 | Source United States, net price `1000`, destinations Germany, United Kingdom, Japan, United States, **Compare** | Bars lowest first: United States 1,000.00 USD (no national tax), Japan 1,100.00, Germany 1,190.00, United Kingdom 1,200.00. |
| C2 | Type UK code `6109100010`, **Compare** again | United Kingdom becomes 1,344.00 USD (duty 12% + import VAT 20% on value + duty). |
| C3 | Add Nigeria | Nigeria appears in the table with "no verified tax rate" and is listed as "Not ranked". |

**History page:** click **History** (http://localhost:5173/history).

| # | Do this | Expected result |
|---|---|---|
| H1 | Do one calculation each on Converter, Tax, Import duty and Compare, then open **History** | 4 entries under "Today", newest first, each with its summary, rate date and source. Filter chips show the counts. |
| H2 | On the Tax entry (e.g. made with the Swiss 2.6% rate), press **Open** | The Tax page opens with the same countries, amount and the 2.6% official rate selected, plus a blue note "Inputs loaded from your history…". |
| H3 | Press the delete (bin) icon on one entry | It disappears; the others stay. |
| H4 | Press **Clear all** and confirm | "No calculations yet." |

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
curl "http://127.0.0.1:8000/api/vat/rates/CH"
curl -X POST "http://127.0.0.1:8000/api/vat/calculate" -H "Content-Type: application/json" -d "{\"to_country\":\"CH\",\"amount\":\"100\",\"mode\":\"remove\"}"
curl -X POST "http://127.0.0.1:8000/api/vat/calculate" -H "Content-Type: application/json" -d "{\"from_country\":\"US\",\"to_country\":\"DE\",\"amount\":\"100\"}"
curl "http://127.0.0.1:8000/api/tariff/search?destination=GB&q=t-shirt"
curl "http://127.0.0.1:8000/api/tariff/GB/6109100010?origin=CN"
curl -X POST "http://127.0.0.1:8000/api/import-duty/calculate" -H "Content-Type: application/json" -d "{\"destination\":\"GB\",\"origin\":\"CN\",\"hs_code\":\"6109100010\",\"customs_value\":\"1000\"}"
curl "http://127.0.0.1:8000/api/system/sources"
curl -X POST "http://127.0.0.1:8000/api/system/check"
curl -X POST "http://127.0.0.1:8000/api/compare" -H "Content-Type: application/json" -d "{\"amount\":\"1000\",\"from_country\":\"US\",\"to_countries\":[\"DE\",\"GB\",\"JP\"],\"hs_codes\":{\"GB\":\"6109100010\"}}"
```
Windows PowerShell version of the last one:
```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/total-cost/calculate -ContentType "application/json" -Body '{"amount":"1000","from_country":"US","to_country":"DE"}'
```

`POST /api/total-cost/calculate` body fields: `amount`, `from_country`, `to_country` (ISO 2-letter codes),
optional `date` (YYYY-MM-DD). Only the destination's official tax is used; any other field (such as
a typed tax rate) is refused with 422. Response: `conversion` (same as `/api/convert`), `tax` (status
`verified` / `unavailable`, rate, source, dates, calculation), `total`, `assumptions`, `disclaimer`.
(In Windows PowerShell use `curl.exe` instead of `curl`, or open the URLs in a browser.)

`POST /api/vat/calculate` (Phase 4) body fields:

| Field | Required | Meaning |
|---|---|---|
| `to_country` (or `country`) | yes | Destination country (ISO 2-letter code): its tax is applied |
| `from_country` | no (default = `to_country`) | Source country. Different from `to_country` = cross-border sale |
| `amount_currency` | no (default: source country's currency) | Currency of `amount`; one of the two countries' currencies. Converted into the tax currency first if different |
| `amount` | yes | Positive decimal string, up to 8 decimals |
| `mode` | no (default `add`) | `add`: amount is without tax, tax is added. `remove`: amount includes tax, tax is taken out |
| `rate_choice` | no (default `standard`) | `standard` (official standard rate), `other` (one of the official other rates, given in `rate`). Typed rates are not accepted |
| `rate` | for `other` | Percent, e.g. `"2.6"`. It must be one of the official rates, or the request is refused |
| `currency` | no | One of the country's currencies (default: its main currency) |
| `date` | no | Rate in force on that date (not in the future) |

Response: `from_country`, `to_country`, `cross_border`, `conversion` (same as `/api/convert`, or
null), `origin` (`domestic` / `export_zero_rated` / `not_verified`, with a summary and the source
country's rates), `notes`, `net`, `tax`, `gross`, `tax_unrounded`, `net_unrounded` (remove mode), `status`
(always `verified`), `rate`, `rate_label`, `steps`, `rates` (same as
`GET /api/vat/rates/{country}`: status, standard rate, `options`, source, dates, coverage),
`assumptions`, `disclaimer`. If the country has no verified rate, `standard` / `other` are refused
with a clear message (400): no tax is calculated for that country.

`POST /api/import-duty/calculate` (Phase 5) body fields: `destination` and `origin` (ISO 2-letter
codes), `hs_code` (UK: 10 digits; US: 8 or 10 digits; find it with `GET /api/tariff/search`),
`customs_value`, optional `value_currency` (converted to the destination currency if different),
`claim_preference` (UK: use a published preference for the origin) and `date` (UK only). Other
destinations are refused (no official tariff connected, so no duty is calculated), and a typed
duty rate is refused with 422. Response: `status` (`calculated` / `not_calculated` for per-kg or
mixed duties), `tariff`
(all measures with source link), `duty_measure`, `duty_rate`, `duty_amount`, `import_vat` (UK),
`total_taxes`, `landed_value`, `steps`, `notes`, `assumptions`.

`POST /api/compare` (Phase 9) body fields: `amount` (net price in the source currency),
`from_country`, `to_countries` (2–10 codes, no duplicates), optional `hs_codes` (`{"GB": "...",
"US": "..."}`) and `date`. Each row has the conversion rate, `tax_status` (`verified` /
`no_national_tax` / `unavailable` / `replaced_by_import_vat`), duty fields, `total`,
`total_in_source`, `complete`, `rank` (only complete rows) and `issues`.

`GET /api/system/sources` (Phase 8) returns per source `status` (`ok` / `error` / `not_used_yet`),
request and error counts, last success/error time and response time, plus `tax_rules` freshness
(stale rules and rules due within 30 days). `POST /api/system/check` probes every source and returns
`data_date`, `age_days` and `freshness` (`current` / `older_than_expected`).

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
Expected: `164 passed, 12 skipped`. The 12 skipped are the live tests. The tests use their own
temporary database file, never your `globetax.db`.

Live tests against the real APIs (Frankfurter, EU TEDB, UK Trade Tariff, USITC; needs internet):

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
automated tests to check GlobeTax's own logic (e.g. that 3 × 150.5 JPY rounds to 452), and
`backend/tests/tariff_mocks.py` contains made-up UK/US tariff responses for the same purpose.
The running application never uses them; it always calls the real API.

### Deploying to the internet (Vercel)

GlobeTax deploys as **one Vercel project**: the FastAPI backend also serves the built website,
so the site and the API share one address (no CORS setup, no second project). You need a free
Vercel account (https://vercel.com/signup) and Node.js (already installed for the frontend).

Windows (PowerShell, in the `globetax` folder):
```powershell
.\deploy.ps1
```
Ubuntu / macOS (in the `globetax` folder):
```bash
bash deploy.sh
```

What the script does:
1. Builds the website (`npm install`, `npm run build` in `frontend`).
2. Copies `frontend/dist` to `backend/frontend_dist` (not committed to Git).
3. Runs the Vercel command-line tool from `backend`. **The first time** it asks you to sign in
   (it opens Vercel in your browser), then creates a project named `globetax` and links the
   folder (`backend/.vercel`, not committed). Then it deploys to production and prints the address,
   e.g. `https://globetax.vercel.app`.

Run the same script again after every change to publish the new version.

How it runs on Vercel:
- Vercel detects FastAPI in `backend/app/main.py`, installs `requirements.txt` (Python 3.13,
  from `backend/.python-version`) and runs the app as a Vercel Function.
- `backend/.vercelignore` keeps the virtual environment, tests and the local database out of the upload.
- The database is SQLite in `/tmp` (the only writable folder). Each new instance rebuilds it in
  about a second from the official seed files in `backend/app/data/`, so it always matches the code.
- All rates are still fetched live from the official sources; nothing is pre-filled.
- The **Transparency** page counts requests per running instance; Vercel can run several
  instances and restarts idle ones, so the counters start again from zero after a restart.
- **History** is stored in each visitor's own browser, as before.

### Live deployment (7 Dec 2026)

| Part | Where | Address |
|---|---|---|
| Website (what visitors open) | Netlify project `globetax` | **https://globetax.netlify.app** |
| API (calculations) | Railway project `valiant-art`, service `globetax`, root directory `/backend` | https://globetax-production-44478a96.up.railway.app |

- **API updates:** the GitHub repository the Railway service was built from was deleted on
  7 Dec 2026 (at the owner's request). The running API keeps working, but Railway cannot rebuild
  it. To update it: create a new GitHub repository, push this folder, and in Railway open the
  service → Settings → Source and connect the new repository (root directory `/backend`; the
  start command and health check come from `backend/railway.json`).
- **Website updates:** run, from the `globetax` folder,
  `powershell -ExecutionPolicy Bypass -File .\deploy-netlify.ps1 -ApiOrigin https://globetax-production-44478a96.up.railway.app`
  (the folder is already linked to the Netlify project through `.netlify/`, which is not committed).
- Netlify project visibility: production **public**, Deploy Previews private (Project configuration →
  General → Visitor access). New projects in this Netlify team start private, so check this for
  any new project.

### Deploying the website to Netlify

Netlify hosts websites but **cannot run the Python API**, which every calculation needs. So the
API runs on Vercel (above) and Netlify hosts the website and forwards every `/api/...` request
to it. Visitors only see the Netlify address; no CORS setup is needed.

1. Deploy the API first with `deploy.ps1` / `deploy.sh` (above) and note its address,
   e.g. `https://globetax.vercel.app`.
2. Deploy the website (free Netlify account: https://app.netlify.com/signup).

   Windows (PowerShell, in the `globetax` folder):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\deploy-netlify.ps1 -ApiOrigin https://globetax.vercel.app
   ```
   Ubuntu / macOS:
   ```bash
   bash deploy-netlify.sh https://globetax.vercel.app
   ```
   The script checks that the API answers, builds the website, writes `frontend/dist/_redirects`
   (`/api/*` forwarded to the API, every other path to `index.html`) and runs the Netlify
   command-line tool. **The first time** it opens Netlify in your browser to sign in, then asks
   whether to create a new site (choose a name, e.g. `globetax`). It prints the
   `Production URL`, e.g. `https://globetax.netlify.app`.

If you connect the project to Netlify through a Git repository instead, `netlify.toml` already
holds the build settings; add the environment variable `API_ORIGIN` (the API address) in
Site configuration → Environment variables. Without it the build stops with a clear message,
so a site that cannot calculate is never published.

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
| "Could not get the verified VAT rate" | The European Commission service is slow or down | Retry later; conversion still works (without tax) meanwhile |
| Rate date is a few days old | Weekend or holiday: the ECB publishes only on working days | Expected behaviour; the date shown is the one the rate applies to |
| Analytics says "ECB reference rates … do not cover: NGN" | Historical analytics only has ECB currencies | Expected: pick an ECB currency. The converter still handles NGN with market rates |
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
| [UK Trade Tariff](https://www.trade-tariff.service.gov.uk/) (HMRC) API v2 | UK commodity codes, import duty measures, import VAT rate | All UK commodity codes, any date | Live (cached 6 h) | Official, free, no key. JSON:API at `https://www.trade-tariff.service.gov.uk/api/v2`. |
| [USITC HTS](https://hts.usitc.gov/) REST service | US HTS codes and general (column 1) duty rates | Current US schedule | Live (cached 6 h) | Official, free, no key. `https://hts.usitc.gov/reststop/search?keyword=`. Past dates not available. |
| [GOV.UK: VAT on imports](https://www.gov.uk/guidance/vat-imports-acquisitions-and-purchases-from-abroad) | Rule that UK import VAT is charged on value + duty | United Kingdom | Guidance page | Used for the import VAT formula. |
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
2. **Stored official rules (39 countries, plus 5 with no national VAT):** the `tax_rules` database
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
   | United Arab Emirates, Oman | VAT | 5% | complete (zero-rated/exempt items exist) |
   | Kenya | VAT | 16% (since 1 Jan 2021) | complete |
   | Chile | IVA | 19% | complete |
   | Colombia | IVA | 19% | partial: 5% on some goods |
   | Morocco | TVA | 20% | partial: 7/10/14% on some goods/services |
   | Peru | IGV + IPM | 18% (IGV 15.5% + IPM 2.5% in 2026, total stays 18% to 2029) | complete |
   | Tanzania | VAT | 18% | partial: Mainland Tanzania only (not Zanzibar) |
   | Uruguay | IVA | 22% | partial: 10% minimum rate on listed items |
   | United States | none (no national VAT/sales tax) | — | states/cities set sales tax; user can enter it |
   | Hong Kong, Guernsey, French Guiana, Mayotte | none (no VAT/GST) | — | stated by official source |

   In the country picker, **tax ✓** marks countries with a verified rate and **no VAT** marks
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
   Nigeria, Egypt, Argentina, Russia, Ukraine, Pakistan, Albania, Georgia, Serbia (official page
   unreachable or rate not stated in readable text), Ghana (its rate changed on 1 Jan 2026 and the
   official page found still shows the old rate), and Vietnam (temporary 8% rate with exclusions
   until 2026-12-31).

   **Other official rates** (`other_rates` in `tax_rules.json`, Phase 4): reduced, zero or higher
   rates are stored only where the same official source states them, each with a short label
   (e.g. Switzerland 2.6% "food, medicines", 3.8% "accommodation"). The Tax page lets the user
   pick one; GlobeTax never decides which product gets which rate.
3. **Any other country:** tax is "not available" and no tax is calculated. User-typed rates are not accepted.
   **No estimated or third-party rates are used.** (PwC reference rates were removed on
   2026-12-06 at the user's request: only exact rates from official sources are applied.)

In total, **66 countries** get a verified destination tax automatically (27 EU live + 39 official
rules), and 5 more are confirmed to have no national VAT/GST. The **Countries** page lists every
country and shows which ones still need an official rate.

There is no free, official, worldwide tax-rate API (checked December 2026). Other options:

| Option | Coverage | Limitation |
|---|---|---|
| Stripe Tax API | Many countries | Needs a Stripe account; only calculates tax where your business is registered |
| Avalara AvaTax | Worldwide | Commercial account required |
| National tax authorities | One country each | Web pages/PDFs, not APIs; added one by one to `tax_rules.json` with source and date |

**The tax model is deliberately simple** (shown as "Assumptions" in the app): destination country's
standard rate, applied to the converted amount treated as a net price. On the **Tax** page
(Phase 4) you can also take tax out of a gross price and pick an official reduced/zero rate.
Customs duty is on the **Import duty** page (Phase 5, UK and US). Exemptions, reverse charge and
fees come in later phases.

GlobeTax always says which source a number came from: ECB or market rate; EU TEDB or official
rule (never a user-typed rate). Every amount is shown rounded to the currency's decimal places **and**
as its exact unrounded value (e.g. `1,143.01 EUR`, exact `1143.0050304`).

---

## 9. Roadmap

1. ✅ Real-time currency converter
2. ✅ Historical currency analytics (charts with Recharts)
3. ✅ Country database and tax rule database (SQLAlchemy, Alembic; SQLite by default, PostgreSQL-ready)
4. ✅ Country-specific VAT/GST calculation (add/remove tax, official reduced/zero rates)
5. ✅ Import duty and HS code integration (UK and US official tariffs, live)
6. Transaction fee calculator
7. Explainable unified cost engine
8. ✅ Data freshness and reliability engine
9. ✅ Multi-country cost comparison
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
| `tax_rules` | Tax name, `standard`/`none`, exact rate (text), `effective_from`, `valid_until`, coverage, note, `other_rates` (JSON text of official reduced/zero/higher rates, added by migration 0002), status `verified`, source, `verified_on` |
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
| D1 | Open **Countries** in the top bar | 246 countries; counts on the filter buttons (Verified tax rate 66, No national VAT 5, No verified rate yet 175). |
| D2 | Type `inr` in Search | India and Bhutan (both use INR). |
| D3 | Click **India** | Detail: INR (2 decimals), official ECB rate, "GST 18% from GST Council…", rule history with in-force date and source link. |
| D4 | Click **Germany** | "fetched live from the European Commission (TEDB)". |
| D5 | Click **No verified rate yet**, then Nigeria | Amber note: no verified official rate stored, GlobeTax does not estimate it. |
| D6 | Look at the **Database** card | sqlite · schema 0002 · load time · the two seed files. |

**Troubleshooting:**

| Problem | Fix |
|---|---|
| `ImportError: DLL load failed … Application Control policy has blocked this file` (Windows) | Windows Smart App Control blocked a compiled library. Use the pinned `sqlalchemy==2.0.59` from `requirements.txt` (`pip install -r requirements.txt`); it falls back to pure Python. |
| `tax_rules.json has problems: …` at startup | Fix the listed line in the seed file and restart. |
| `database is locked` | Close DB Browser for SQLite (or other programs using `globetax.db`) and retry. |
| Want a clean database | Stop the backend, delete `backend/globetax.db`, start it again. |
