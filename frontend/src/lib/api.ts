/**
 * Typed client for the GlobeTax backend.
 *
 * Money values arrive as strings (e.g. "92.58") so no precision is lost.
 * Never convert them to JavaScript numbers for calculations.
 */

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";
const DEFAULT_TIMEOUT_MS = 15_000;

export interface SourceInfo {
  name: string;
  url: string;
  description: string;
}

export interface Currency {
  code: string;
  name: string;
  minor_units: number;
  minor_units_verified: boolean;
}

export interface CurrenciesResponse {
  count: number;
  currencies: Currency[];
  retrieved_at: string;
  source: SourceInfo;
}

export interface Country {
  code: string; // ISO 3166-1 alpha-2
  name: string;
  currencies: { code: string; name: string; minor_units: number | null }[];
  rate_currency: string | null;
  rate_available: boolean;
  rate_source: "ecb" | "market" | null;
  tax_source: "eu_tedb" | "official_rule" | "no_national_tax" | null;
  note: string | null;
}

export interface CountriesResponse {
  count: number;
  available_count: number;
  tax_verified_count: number;
  market_rate_count: number;
  countries: Country[];
  sources: { name: string; url: string; published: string | null; version: string | null }[];
  data_generated_at: string;
}

export interface RateItem {
  currency: string;
  name: string | null;
  rate: string;
}

export interface ExchangeRatesResponse {
  base: string;
  rate_date: string;
  retrieved_at: string;
  rates: RateItem[];
  source: SourceInfo;
}

export interface ConversionResponse {
  from_currency: string;
  to_currency: string;
  amount: string;
  rate: string;
  inverse_rate: string;
  converted_amount: string;
  converted_amount_unrounded: string;
  formula: string;
  calculation: string;
  rounding: { decimals: number; method: string; minor_units_verified: boolean };
  requested_date: string | null;
  rate_date: string | null;
  retrieved_at: string;
  source: SourceInfo;
  rate_kind: "central_bank_reference" | "market" | "same_currency";
  notes: string[];
}

export interface TotalCostRequest {
  amount: string;
  from_country: string;
  to_country: string;
  date?: string;
  manual_tax_rate?: string;
}

export interface CountryRef {
  code: string;
  name: string;
}

export interface TaxBlock {
  status: "verified" | "user_entered" | "unavailable";
  tax_name: string;
  country: CountryRef;
  rate: string | null;
  rate_type: string | null;
  taxable_amount: string | null;
  tax_amount: string | null;
  tax_amount_unrounded: string | null;
  currency: string;
  formula: string;
  calculation: string | null;
  rate_situation_date: string | null;
  rate_record_date: string | null;
  retrieved_at: string | null;
  source: SourceInfo | null;
  /** live_api: EU TEDB; official_rule: stored rule from an official publication; user: typed by the user */
  source_type: "live_api" | "official_rule" | "user" | null;
  effective_from: string | null;
  verified_on: string | null;
  valid_until: string | null;
  stale: boolean;
  coverage: "complete" | "partial" | null;
  coverage_note: string | null;
  reduced_rates: string[];
  special_regimes: string[];
  source_comment: string | null;
  reason: string | null;
}

export interface TotalCostResponse {
  from_country: CountryRef;
  to_country: CountryRef;
  conversion: ConversionResponse;
  converted: boolean;
  tax: TaxBlock;
  total: { amount: string; currency: string; includes_tax: boolean; formula: string; calculation: string };
  assumptions: string[];
  disclaimer: string;
}

export type Interval = "daily" | "monthly";

export interface HistoricalPoint {
  date: string;
  rates: Record<string, string>;
  change_pct: Record<string, string>;
}

export interface HistoricalStats {
  currency: string;
  name: string | null;
  start_date: string;
  start_rate: string;
  end_date: string;
  end_rate: string;
  change: string;
  change_pct: string;
  high: string;
  high_date: string;
  low: string;
  low_date: string;
  average: string;
  observations: number;
}

export interface HistoricalRatesResponse {
  base: string;
  symbols: string[];
  interval: Interval;
  requested_start: string;
  requested_end: string;
  first_date: string;
  last_date: string;
  points: HistoricalPoint[];
  stats: HistoricalStats[];
  retrieved_at: string;
  source: SourceInfo;
  definitions: Record<string, string>;
  notes: string[];
}

// ---- Phase 3: country / tax-rule database ----

export interface TaxRule {
  id: number | null;
  country: CountryRef;
  tax_name: string;
  kind: "standard" | "none";
  rate: string | null;
  effective_from: string | null;
  valid_until: string | null;
  coverage: "complete" | "partial";
  note: string;
  /** Reduced / zero / higher rates stated by the same official source */
  other_rates: { rate: string; label: string }[];
  status: "verified";
  in_force: boolean;
  stale: boolean;
  verified_on: string;
  source: { name: string; url: string };
}

export interface TaxRulesResponse {
  on_date: string;
  count: number;
  countries: number;
  review_after_days: number;
  rules: TaxRule[];
  eu_note: string;
}

export interface CountryProfile {
  code: string;
  name: string;
  iso_name: string | null;
  currencies: { code: string; name: string; minor_units: number | null }[];
  rate_currency: string | null;
  rate_source: "ecb" | "market" | null;
  tax_source: "eu_tedb" | "official_rule" | "no_national_tax" | null;
  tax_summary: string;
  current_rule: TaxRule | null;
  rule_history: TaxRule[];
}

export interface DataSourceItem {
  id: number;
  name: string;
  url: string;
  kind: "standard" | "official_publication" | "live_api";
  published: string | null;
  version: string | null;
  tax_rules: number;
}

export interface DatabaseStatus {
  backend: string;
  url: string;
  schema_revision: string | null;
  seed_version: string;
  seeded_at: string;
  seed_files: string[];
  counts: Record<string, number>;
}

// ---- Phase 4: VAT/GST calculator ----

export interface VatRateOption {
  rate: string;
  kind: "standard" | "other";
  label: string;
}

export interface VatRatesResponse {
  country: CountryRef;
  on_date: string;
  /** verified: official rate; no_national_tax: the official source says there is none; unavailable: not verified yet */
  status: "verified" | "no_national_tax" | "unavailable";
  tax_name: string | null;
  standard_rate: string | null;
  options: VatRateOption[];
  currencies: { code: string; name: string; minor_units: number | null }[];
  default_currency: string | null;
  source: SourceInfo | null;
  source_type: "live_api" | "official_rule" | null;
  rate_record_date: string | null;
  retrieved_at: string | null;
  effective_from: string | null;
  valid_until: string | null;
  verified_on: string | null;
  stale: boolean;
  coverage: "complete" | "partial" | null;
  note: string | null;
  special_regimes: string[];
  reason: string | null;
}

export type VatMode = "add" | "remove";
export type RateChoice = "standard" | "other" | "custom";

export interface VatCalculateRequest {
  /** Destination country: its tax is applied */
  to_country: string;
  /** Source country (default: same as destination = domestic sale) */
  from_country?: string;
  /** Currency of the typed amount (default: source country's currency) */
  amount_currency?: string;
  amount: string;
  mode: VatMode;
  rate_choice: RateChoice;
  rate?: string;
  currency?: string;
  date?: string;
}

export interface VatCalculateResponse {
  country: CountryRef;
  from_country: CountryRef;
  to_country: CountryRef;
  cross_border: boolean;
  amount: string;
  amount_currency: string;
  conversion: ConversionResponse | null;
  notes: string[];
  origin: {
    status: "domestic" | "export_zero_rated" | "not_verified";
    summary: string;
    rates: VatRatesResponse | null;
  };
  mode: VatMode;
  currency: string;
  minor_units: number;
  status: "verified" | "user_entered";
  tax_name: string;
  rate: string;
  rate_label: string;
  net: string;
  tax: string;
  gross: string;
  tax_unrounded: string;
  net_unrounded: string | null;
  steps: { title: string; formula: string; calculation: string }[];
  rates: VatRatesResponse;
  assumptions: string[];
  disclaimer: string;
}

// ---- Phase 5: HS codes and import duty ----

export interface TariffHit {
  code: string;
  description: string;
}

export interface TariffSearchResponse {
  destination: CountryRef;
  query: string;
  count: number;
  results: TariffHit[];
  source: SourceInfo;
}

export interface TariffMeasure {
  kind: "third_country" | "preferential" | "additional" | "vat" | "general" | "special" | "other";
  /** Exactly as published by the official tariff */
  expression: string;
  /** Percent, only when the expression is a plain ad-valorem rate */
  rate: string | null;
  area: string | null;
  applies_to_origin: boolean | null;
  note: string | null;
}

export interface TariffLine {
  destination: CountryRef;
  code: string;
  description: string;
  measures: TariffMeasure[];
  source: SourceInfo;
  page_url: string;
  retrieved_at: string;
  as_of: string | null;
  footnotes: string[];
  coverage_notes: string[];
}

export interface ImportDutyRequest {
  destination: string;
  origin: string;
  hs_code?: string;
  customs_value: string;
  value_currency?: string;
  claim_preference?: boolean;
  manual_duty_rate?: string;
  date?: string;
}

export interface ImportDutyResponse {
  destination: CountryRef;
  origin: CountryRef;
  status: "calculated" | "not_calculated" | "user_entered";
  tariff: TariffLine | null;
  currency: string;
  customs_value: string;
  conversion: ConversionResponse | null;
  duty_measure: TariffMeasure | null;
  duty_rate: string | null;
  duty_amount: string | null;
  duty_unrounded: string | null;
  import_vat: { rate: string; base: string; amount: string; amount_unrounded: string; source: SourceInfo } | null;
  total_taxes: string | null;
  landed_value: string | null;
  steps: { title: string; formula: string; calculation: string }[];
  notes: string[];
  assumptions: string[];
  disclaimer: string;
}

// ---- Phase 8: data freshness ----

export interface SourceStatus {
  id: string;
  name: string;
  url: string;
  used_for: string;
  status: "ok" | "error" | "not_used_yet";
  requests: number;
  errors: number;
  last_request_at: string | null;
  last_success_at: string | null;
  last_error_at: string | null;
  last_error: string | null;
  last_status: number | null;
  last_latency_ms: number | null;
}

export interface RuleFreshness {
  country: string;
  name: string;
  tax_name: string;
  verified_on: string;
  review_due_on: string;
  source_name: string;
  source_url: string;
}

export interface SourcesResponse {
  backend_started_at: string;
  now: string;
  sources: SourceStatus[];
  tax_rules: {
    review_after_days: number;
    rules: number;
    countries: number;
    stale_count: number;
    oldest_verified_on: string | null;
    newest_verified_on: string | null;
    stale: RuleFreshness[];
    due_within_30_days: RuleFreshness[];
    eu_note: string;
  };
  seed_version: string;
  seeded_at: string;
  notes: string[];
}

export interface ProbeResult {
  id: string;
  name: string;
  ok: boolean;
  latency_ms: number;
  detail: string;
  data_date: string | null;
  age_days: number | null;
  freshness: "current" | "older_than_expected" | null;
  freshness_rule: string | null;
  error: string | null;
}

export interface CheckResponse {
  checked_at: string;
  all_ok: boolean;
  results: ProbeResult[];
  notes: string[];
}

// ---- Phase 9: multi-country comparison ----

export interface CompareRequest {
  amount: string;
  from_country: string;
  to_countries: string[];
  hs_codes?: Record<string, string>;
  date?: string;
}

export interface CompareRow {
  country: CountryRef;
  currency: string | null;
  converted: boolean;
  rate: string | null;
  rate_kind: "central_bank_reference" | "market" | "same_currency" | null;
  rate_date: string | null;
  base: string | null;
  tax_status: "verified" | "no_national_tax" | "unavailable" | "replaced_by_import_vat";
  tax_name: string | null;
  tax_rate: string | null;
  tax_amount: string | null;
  tax_source: string | null;
  duty_status: "not_requested" | "calculated" | "not_calculated" | "unavailable";
  duty_code: string | null;
  duty_rate: string | null;
  duty_amount: string | null;
  duty_expression: string | null;
  import_vat_rate: string | null;
  import_vat_amount: string | null;
  total: string | null;
  total_in_source: string | null;
  complete: boolean;
  rank: number | null;
  issues: string[];
}

export interface CompareResponse {
  amount: string;
  from_country: CountryRef;
  source_currency: string;
  date: string | null;
  rows: CompareRow[];
  ranked: number;
  notes: string[];
  assumptions: string[];
  disclaimer: string;
}

/** An error with a user-readable message. `code` matches the backend error codes. */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(message: string, code: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

type Params = Record<string, string | undefined | null>;

function get<T>(path: string, params: Params = {}, signal?: AbortSignal): Promise<T> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") query.set(key, value);
  }
  return request<T>(`${path}${query.size ? `?${query}` : ""}`, { method: "GET" }, signal);
}

function post<T>(path: string, payload: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(
    path,
    { method: "POST", body: JSON.stringify(payload), headers: { "Content-Type": "application/json" } },
    signal,
  );
}

async function request<T>(path: string, init: RequestInit, signal?: AbortSignal): Promise<T> {
  const url = `${API_BASE}${path}`;

  // Abort on timeout, or when the caller cancels (e.g. the user typed again).
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort("timeout"), DEFAULT_TIMEOUT_MS);
  const onCallerAbort = () => controller.abort("cancelled");
  signal?.addEventListener("abort", onCallerAbort);

  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers: { Accept: "application/json", ...(init.headers as Record<string, string> | undefined) },
    });
  } catch (err) {
    if (controller.signal.aborted && controller.signal.reason === "cancelled") {
      throw new ApiError("Request cancelled", "cancelled", 0);
    }
    if (controller.signal.aborted) {
      throw new ApiError("The server took too long to respond. Please try again.", "client_timeout", 0);
    }
    throw new ApiError(
      "Cannot reach the GlobeTax server. Is the backend running on port 8000?",
      "network_error",
      0,
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", onCallerAbort);
  }

  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    /* non-JSON body, handled below */
  }

  if (!response.ok) {
    const err = (body as { error?: { code?: string; message?: string } } | null)?.error;
    // No GlobeTax error body + 5xx usually means the dev proxy could not reach the backend.
    const fallback =
      response.status >= 500
        ? `Cannot reach the GlobeTax backend (HTTP ${response.status}). Make sure it is running on http://127.0.0.1:8000.`
        : `Request failed (HTTP ${response.status}).`;
    throw new ApiError(err?.message ?? fallback, err?.code ?? "http_error", response.status);
  }
  if (body === null) {
    throw new ApiError("The server returned an unreadable response.", "bad_response", response.status);
  }
  return body as T;
}

export const api = {
  countries: (signal?: AbortSignal) => get<CountriesResponse>("/api/countries", {}, signal),

  currencies: (signal?: AbortSignal) => get<CurrenciesResponse>("/api/currencies", {}, signal),

  exchangeRates: (base: string, symbols: string[], date?: string, signal?: AbortSignal) =>
    get<ExchangeRatesResponse>(
      "/api/exchange-rates",
      { base, symbols: symbols.join(","), date },
      signal,
    ),

  convert: (from: string, to: string, amount: string, date?: string, signal?: AbortSignal) =>
    get<ConversionResponse>("/api/convert", { from, to, amount, date }, signal),

  totalCost: (req: TotalCostRequest, signal?: AbortSignal) =>
    post<TotalCostResponse>("/api/total-cost/calculate", req, signal),

  historicalRates: (
    q: { base: string; symbols: string[]; start: string; end?: string; interval: Interval },
    signal?: AbortSignal,
  ) =>
    get<HistoricalRatesResponse>(
      "/api/historical-rates",
      { base: q.base, symbols: q.symbols.join(","), start: q.start, end: q.end, interval: q.interval },
      signal,
    ),

  taxRules: (signal?: AbortSignal) => get<TaxRulesResponse>("/api/tax-rules", {}, signal),

  countryProfile: (code: string, signal?: AbortSignal) =>
    get<CountryProfile>(`/api/countries/${encodeURIComponent(code)}`, {}, signal),

  dataSources: (signal?: AbortSignal) =>
    get<{ count: number; sources: DataSourceItem[] }>("/api/data-sources", {}, signal),

  databaseStatus: (signal?: AbortSignal) => get<DatabaseStatus>("/api/database/status", {}, signal),

  vatRates: (country: string, date?: string, signal?: AbortSignal) =>
    get<VatRatesResponse>(`/api/vat/rates/${encodeURIComponent(country)}`, { date }, signal),

  vatCalculate: (req: VatCalculateRequest, signal?: AbortSignal) =>
    post<VatCalculateResponse>("/api/vat/calculate", req, signal),

  tariffSearch: (destination: string, q: string, signal?: AbortSignal) =>
    get<TariffSearchResponse>("/api/tariff/search", { destination, q }, signal),

  tariffLine: (destination: string, code: string, origin?: string, date?: string, signal?: AbortSignal) =>
    get<TariffLine>(
      `/api/tariff/${encodeURIComponent(destination)}/${encodeURIComponent(code)}`,
      { origin, date },
      signal,
    ),

  importDuty: (req: ImportDutyRequest, signal?: AbortSignal) =>
    post<ImportDutyResponse>("/api/import-duty/calculate", req, signal),

  systemSources: (signal?: AbortSignal) => get<SourcesResponse>("/api/system/sources", {}, signal),

  systemCheck: (signal?: AbortSignal) => post<CheckResponse>("/api/system/check", {}, signal),

  compare: (req: CompareRequest, signal?: AbortSignal) => post<CompareResponse>("/api/compare", req, signal),
};

export function isCancelled(err: unknown): boolean {
  return err instanceof ApiError && err.code === "cancelled";
}
