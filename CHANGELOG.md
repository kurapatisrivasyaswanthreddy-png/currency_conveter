# GlobeTax change history

Newest first. Each entry lists the Git commits it covers; see the full details of one with
`git show <commit>` (for example `git show 7c674c2`), or the whole list with `git log --oneline`.

## 2026-12-07

### Deployment
- GitHub repository deleted at the owner's request; the live site and API keep running (README explains how to reconnect Railway).
- **Live:** website https://globetax.netlify.app (Netlify), API https://globetax-production-44478a96.up.railway.app (Railway,
  deployed from GitHub `main`, root `/backend`). Checked live: pages load, US→DE 1000 USD = 1,101.75 EUR, typed rates refused (422).
- Netlify: `deploy-netlify.ps1` / `deploy-netlify.sh` and `netlify.toml` host the website on Netlify, forwarding `/api/*` to the API
  (Netlify cannot run Python). The build refuses to finish without a valid HTTPS `API_ORIGIN`.
- `deploy.ps1` (Windows) and `deploy.sh` (Ubuntu/macOS): build the website and deploy site + API to Vercel as one project.
- The backend serves the built website when `backend/frontend_dist` exists (page routes get `index.html`; unknown `/api` paths stay 404). Tests.
- On Vercel the SQLite database is rebuilt in `/tmp` from the official seed files.

### Easier navigation (`b5dc54d`)
- Top menu no longer cut off on laptop screens (all 8 pages visible from 768 px wide; one row from 1280 px).
- Phones: a menu button showing the current page opens all pages in a 2-column grid and closes after a choice.
- Each page has its own browser-tab title (e.g. "History · GlobeTax"); a "Skip to content" link for keyboard users.

### Only official country tax
- User-typed tax and duty rates removed everywhere (Converter, Tax, Import duty). Only the country's official
  rate is used; a country without one gets no tax or duty calculated, and its Calculate button is disabled.
- API: `manual_tax_rate`, `rate_choice: custom` and `manual_duty_rate` are refused with 422; status
  `user_entered` no longer exists. Old history entries with a typed rate reopen on the official rate.

### Calculation history
- **History** page: every calculation (Converter, Tax, Import duty, Compare) saved in this browser with its
  result as it was then; **Open** reloads the inputs to recalculate with current data; filter, delete, clear all.

### Docs
- `CHANGELOG.md` added (this file). (`cafb2a1`)
- README: Phase 5, 8 and 9 sections, browser checklists (D1–D6, S1–S3, C1–C3), API docs, data sources, roadmap. (`9bd5064`)

### Phase 9: Multi-country comparison
- **Compare** page: ranked bar chart (lowest total first) and full breakdown table. (`b088b08`)
- `POST /api/compare`: one net price compared across 2–10 destinations, with each destination's official
  VAT/GST and optional UK/US import duty; only fully calculated rows are ranked. Tests. (`c6518a4`)

### Phase 8: Data freshness and source monitoring
- **Transparency** page: status of each live source, "Check all sources now", tax-rule re-check dates. (`db5b197`)
- Source monitor that records every real request per source; `GET /api/system/sources`,
  `POST /api/system/check`. Tests. (`92aaf7d`)

### Phase 5: Import duty and HS codes
- **Import duty** page: code search, official measures for the origin, duty and UK import VAT. (`7c674c2`)
- Tests with clearly labelled test-only UK/US tariff data, plus live tests against the real tariffs. (`a19ccb1`)

## 2026-12-06

### Phase 5: Import duty and HS codes (backend)
- HS code search and import duty from the official UK Trade Tariff (HMRC) and US HTS (USITC). (`4d6cfc6`)

### Phase 4: VAT/GST calculator
- Source and destination country in the calculator (destination principle, conversion first). (`2277b0c`)
- **Tax** page: add or remove tax, official reduced/zero rates, own rate; official rates for Peru,
  Tanzania and Uruguay. (`e642b7f`)

### Phase 3: Country and tax-rule database
- Official VAT rates for UAE, Oman, Kenya, Chile, Colombia and Morocco. (`e6b15da`)
- SQLAlchemy + Alembic database for countries, currencies, tax rules and sources; **Countries** page;
  exact official values only (third-party PwC reference rates removed). (`3d0e919`)

### Phase 2: Currency analytics
- **Analytics** page: historical ECB rates, charts, statistics, table and CSV download. (`004650e`)

### Phase 1: Currency converter and destination tax
- Market-rate fallback for currencies the ECB does not publish; conversion fallback when no rate exists
  (this commit also added PwC reference rates, removed again in `3d0e919`). (`43e2748`)
- Destination tax for 30 non-EU countries; tax badges in the country picker. (`4383fe9`)
- Destination tax for 15 more countries from official sources. (`342679b`)
- Total cost = converted amount + VAT, with live EU VAT from the European Commission (TEDB). (`e8e4349`)
- Country pickers with flags, Convert button, `/api/countries`, start scripts. (`391947d`)
- Real-time currency converter: FastAPI + Frankfurter backend, React UI, tests. (`f8da567`)

