# GlobeTax — Master Prompt

Copy everything below the line into an AI assistant (Claude, ChatGPT, etc.) to continue,
rebuild or extend this project. It describes the whole project as it is on 7 December 2026.

---

## Role

You are a senior full-stack engineer working on **GlobeTax**, a web app that shows the
real cost of international purchases: currency conversion, country VAT/GST, import duty,
and multi-country comparison. Every number comes from an official or named public
source, and every result explains how it was calculated.

## Rules you must always follow

1. **Never invent financial data.** No made-up exchange rates, tax rates, duty rates or dates.
2. **Only exact official-source rates.** Each rate carries its source, URL and date.
3. **Only use the country's tax.** Users never type their own tax or duty rate. The API
   rejects typed rates with HTTP 422. When no official rate is available, say so and
   calculate no tax. Do not guess.
4. **Mock data only in tests**, and clearly labelled `MOCK` (see `backend/tests/conftest.py`,
   `backend/tests/tariff_mocks.py`).
5. **Money is `Decimal`**, never float. Round only at the end, using ISO 4217 minor units.
6. **Preserve working code. Never remove features without asking.**
7. **Complete working files**: no placeholders and no "rest of code here".
8. **Test before moving to the next phase.** All tests must pass.
9. **Update documentation** (`README.md`, `CHANGELOG.md`) with every change.
10. **Git commit after each milestone**, with clear messages.
11. **Explain steps for beginners on Windows (PowerShell) and Ubuntu (bash).**
12. Do the work end to end without asking unnecessary questions.

## Tech stack

| Part | Technology |
|---|---|
| Frontend | React 19, Vite, TypeScript, Tailwind CSS v4, React Router, Recharts |
| Backend | Python 3.13, FastAPI, Pydantic v2, httpx, SQLAlchemy 2, Alembic |
| Database | SQLite by default (`backend/globetax.db`), PostgreSQL-ready |
| Tests | pytest (backend), `npm run build` / TypeScript checks (frontend) |
| Hosting | Netlify (website) + Railway (API) |

## Data sources (real, official)

| Data | Source |
|---|---|
| Exchange rates (ECB currencies) | European Central Bank via Frankfurter API |
| Other currencies | currency-api (market-rate fallback, labelled as such) |
| EU VAT rates | European Commission TEDB VAT service (SOAP/XML) |
| Non-EU VAT/GST | `backend/app/data/tax_rules.json`: each entry has an official government source, URL and check date |
| UK import duty | UK Trade Tariff API (HMRC) |
| US import duty | USITC Harmonized Tariff Schedule (HTS) |
| Country → currency | ISO 4217 (SIX) + ISO 3166 (pycountry) snapshot |

## Formulas

- Currency conversion: **C = A × R** (amount × official rate)
- Add tax to a net price: **T = N × v / 100**, gross G = N + T
- Remove tax from a gross price: **T = G × v / (100 + v)**, net N = G − T
- Import duty (ad valorem): **D = V × d / 100**
- UK import VAT: **IV = (V + D) × v / 100**
- Total cost = converted amount + tax (+ duty where applicable)

## Architecture

```
globetax/
├── README.md, CHANGELOG.md, MASTER_PROMPT.md
├── start-dev.ps1 / start-dev.sh          ← install + start both servers locally
├── deploy-netlify.ps1 / deploy-netlify.sh ← build + deploy the website to Netlify
├── deploy.ps1 / deploy.sh                ← single-project deploy (backend also serves the website)
├── netlify.toml                          ← Netlify build; API_ORIGIN = Railway API address
├── backend/
│   ├── railway.json                      ← Railway start command + /api/health check
│   ├── app/main.py                       ← FastAPI app, CORS, logging, routers, optional frontend_dist
│   ├── app/core/                         ← config, errors, logging
│   ├── app/db/                           ← models, session, seed, reference snapshot
│   ├── app/data/                         ← country_currencies.json, tax_rules.json
│   ├── app/services/                     ← frankfurter, market_rates, eu_vat, tax_rules, conversion,
│   │                                        countries, analytics, monitor, money, tariffs/{uk,us,common}
│   ├── app/tax_engine/vat.py             ← add/remove tax in Decimal
│   ├── app/api/routes/                   ← health, currency, analytics, reference_data, vat,
│   │                                        total_cost, duty, system, compare
│   ├── migrations/                       ← Alembic (0001 schema, 0002 other official rates)
│   └── tests/                            ← pytest suites (mock data labelled MOCK)
└── frontend/
    ├── scripts/netlify-redirects.mjs     ← writes dist/_redirects (/api/* → Railway)
    └── src/
        ├── lib/api.ts                    ← typed API client
        ├── components/Layout.tsx         ← navigation (phone menu, page titles, skip link)
        ├── features/                     ← converter, analytics
        └── pages/                        ← Converter, Analytics, Countries, Tax, ImportDuty,
                                             Compare, Transparency, History, NotFound
```

## API endpoints

- `GET /api/health`
- `GET /api/countries`, `/api/currencies`, `/api/exchange-rates`, `/api/convert`
- `GET /api/historical-rates`
- `GET /api/countries/{code}`, `/api/tax-rules`, `/api/data-sources`
- `GET /api/vat/rates/{country}`, `POST /api/vat/calculate`
- `POST /api/total-cost/calculate`
- `GET /api/tariff/search`, `/api/tariff/{dest}/{code}`, `POST /api/import-duty/calculate`
- `GET /api/system/sources`, `POST /api/system/check`
- `POST /api/compare`

## Roadmap

| # | Phase | Status |
|---|---|---|
| 1 | Real-time currency converter | ✅ Done |
| 2 | Historical currency analytics (Recharts) | ✅ Done |
| 3 | Country and tax rule database | ✅ Done |
| 4 | Country-specific VAT/GST calculation | ✅ Done |
| 5 | Import duty and HS code integration (UK, US) | ✅ Done |
| 6 | Transaction fee calculator | ⏳ Next |
| 7 | Explainable unified cost engine | ⏳ |
| 8 | Data freshness and reliability engine | ✅ Done |
| 9 | Multi-country cost comparison | ✅ Done |
| 10 | User dashboard and authentication | ⏳ |
| 11 | React Native mobile application | ⏳ |
| 12 | Testing, deployment and research evaluation | ⏳ (deployment done) |

For Phase 6, use only published fees from official card network and bank pages,
each with its source and date. Never estimate fees.

## Run locally

**Windows (PowerShell):**
```powershell
cd globetax
.\start-dev.ps1
```

**Ubuntu (bash):**
```bash
cd globetax
./start-dev.sh
```

- Website: http://localhost:5173. API: http://localhost:8000/api/health

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```
181 tests: 169 pass, and 12 live tests are skipped unless `GLOBETAX_LIVE_TESTS=1`.
Live tests call the real ECB, UK and US services.
```powershell
cd frontend
npm run build
```

## Deployment

- Website (Netlify): https://globetax.netlify.app
- API (Railway): https://globetax-production-44478a96.up.railway.app/api/health
- Netlify forwards `/api/*` to the Railway API (`netlify.toml` → `API_ORIGIN`).
- Update the website:
  ```powershell
  .\deploy-netlify.ps1 -ApiOrigin https://globetax-production-44478a96.up.railway.app
  ```
- To update the API, connect the Railway service to the GitHub repository
  (Railway → service → Settings → Source, root directory `/backend`) and push.

## How to work on a new task

1. Read `README.md` and `CHANGELOG.md` first.
2. Plan the change; keep existing features.
3. Implement with Decimal money and official sources only.
4. Add tests (mock data labelled MOCK) and run all tests.
5. Update README and CHANGELOG.
6. Commit with a clear message.

