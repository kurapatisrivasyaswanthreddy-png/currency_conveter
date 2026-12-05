# GlobeTax

**Explainable Global Currency Conversion and Cross-Border Tax Intelligence Platform**

GlobeTax estimates the full cost of international transactions (exchange rates, VAT/GST,
customs duties and fees) and shows **where every number came from and how it was calculated**.
It is built in phases. **Phase 1 (current): real-time currency converter.**

> GlobeTax gives estimates for information only. It is not financial, legal or tax advice.

---

## Phase 1 status

| Feature | Status |
|---|---|
| FastAPI backend with Frankfurter API integration | ✅ |
| Simple flow: enter amount → pick **From country** and **To country** → press **Convert** | ✅ |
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
| 39 automated backend tests + 4 live API tests | ✅ |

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
│   │   │   └── country_currencies.json ← country → currency snapshot (ISO 4217 + ISO 3166), with sources
│   │   ├── services/
│   │   │   ├── frankfurter.py    ← HTTP client for Frankfurter: timeouts, Decimal parsing, caching
│   │   │   ├── countries.py      ← loads the country snapshot, picks the convertible currency
│   │   │   └── money.py          ← pure Decimal maths: C = A × R, ISO 4217 rounding
│   │   ├── schemas/currency.py   ← exact JSON response shapes (Pydantic models)
│   │   └── api/
│   │       ├── deps.py           ← shared helpers (currency-code validation)
│   │       └── routes/
│   │           ├── health.py     ← GET /api/health
│   │           └── currency.py   ← GET /api/countries, /api/currencies, /api/exchange-rates, /api/convert
│   ├── scripts/
│   │   └── build_country_data.py ← regenerates data/country_currencies.json from SIX + pycountry
│   └── tests/
│       ├── conftest.py           ← test fixtures (clearly labelled MOCK data, tests only)
│       ├── test_money.py         ← Decimal precision + rounding
│       ├── test_api.py           ← endpoints, validation, timeouts, provider errors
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
        ├── features/converter/   ← ConversionResult (explanation), LatestRates
        └── pages/                ← ConverterPage, NotFoundPage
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
| 1 | Open the page | Amount box, **From country** (United States), **To country** (India), a blue **Convert** button. Latest rates on the right. |
| 2 | Press **Convert** with the amount empty | Red hint "Enter an amount." Nothing is calculated. |
| 3 | Type `1000`, press **Convert** (or Enter) | "1,000 USD = … INR" with both flags, within about a second. |
| 4 | Read "How this was calculated" | Formula `C = A × R`, values of A and R, exact result, rounding rule, final amount. |
| 5 | Look at the date boxes | Reference-rate date (the last ECB working day) and the "Retrieved by GlobeTax" time. |
| 6 | Click **To country**, type `germ`, press Enter | Germany (EUR) selected. A blue hint says "You changed the inputs. Press Convert…". |
| 7 | Press **Convert** | Result updates to EUR. |
| 8 | Click the swap button (⇄), then **Convert** | Germany → United States; the amount is now in EUR. |
| 9 | Open a picker and type `nigeria` | Nigeria is listed but greyed out with "no rate" (its currency NGN has no rate source yet). |
| 10 | Pick **Japan**, press **Convert** | The result has **no decimals** (JPY has 0 minor units). |
| 11 | Type `12abc` and press **Convert** | Red hint "Enter a positive number…". No request is sent. |
| 12 | Click "Use a past date…", choose `13/01/2024` (a Saturday), **Convert** | Reference-rate date 12 Jan 2024, plus an amber note explaining why. |
| 13 | Stop the backend and reload | Red alert "Cannot reach the GlobeTax backend…" with a Retry button. |
| 14 | Start the backend again, click **Retry** | Countries load again. |
| 15 | Narrow the window or use phone view (F12 → device toolbar) | Layout stacks into one column; nothing overflows. |

API documentation (interactive): **http://127.0.0.1:8000/docs**

### Example API calls

```bash
curl "http://127.0.0.1:8000/api/health"
curl "http://127.0.0.1:8000/api/countries"
curl "http://127.0.0.1:8000/api/currencies"
curl "http://127.0.0.1:8000/api/exchange-rates?base=USD&symbols=EUR,INR"
curl "http://127.0.0.1:8000/api/convert?from=USD&to=EUR&amount=100"
curl "http://127.0.0.1:8000/api/convert?from=USD&to=EUR&amount=100&date=2024-01-13"
```
(In Windows PowerShell use `curl.exe` instead of `curl`, or open the URLs in a browser.)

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
Expected: `39 passed, 4 skipped`. The 4 skipped are the live tests.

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
| Rate date is a few days old | Weekend or holiday: the ECB publishes only on working days | Expected behaviour; the date shown is the one the rate applies to |

---

## 8. Data sources (Phase 1)

| Source | Used for | Coverage | Update frequency | Notes |
|---|---|---|---|---|
| [Frankfurter](https://frankfurter.dev/) (`api.frankfurter.dev/v1`) | Exchange rates, currency list | About 30 currencies (ECB reference set) | Once per working day, around 16:00 CET | Free, no API key. Reference rates, not retail/bank rates. |
| ISO 4217 List One ([SIX Group](https://www.six-group.com/en/products-services/financial-information/data-standards.html)), published 2026-09-17 | Which currency each country uses | 246 countries and territories | Updated by SIX when currencies change | Snapshot in `backend/app/data/country_currencies.json`, with source and generation date inside. |
| ISO 3166-1 via [pycountry](https://pypi.org/project/pycountry/) 26.2.16 | Country codes (for flags) and display names | All ISO countries | Package releases | Used only when building the snapshot. |
| ISO 4217 minor units (SIX Group) | Decimal places per currency for rounding | Frankfurter's currencies | Changes rarely | Table in `backend/app/services/money.py`. Unknown codes fall back to 2 decimals and are flagged. |
| [country-flag-icons](https://www.npmjs.com/package/country-flag-icons) (MIT) | Flag images | ~265 flags | Package releases | Bundled offline, no external requests. |

**Refreshing the country data** (from `backend`, venv active):
```bash
python scripts/build_country_data.py
```
It downloads the latest ISO 4217 list from SIX and prints anything it could not match.

**Why some countries show "no rate":** the country data covers 246 countries, but
Frankfurter publishes rates for only ~30 currencies. Today 105 countries can be converted
(including the eurozone and other countries that use USD, EUR, INR and so on). The rest are shown but
cannot be selected, so GlobeTax never makes up a rate.

Frankfurter **does not** cover every world currency. Wider coverage is planned through
additional verified sources in later phases. GlobeTax will always say which source a number came from.

---

## 9. Roadmap

1. ✅ Real-time currency converter
2. Historical currency analytics (charts with Recharts)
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
