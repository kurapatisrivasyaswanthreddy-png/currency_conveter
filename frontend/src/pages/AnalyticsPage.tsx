import { BarChart3, Info, Loader2, Plus, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { ErrorAlert } from "../components/ErrorAlert";
import { HistoryTable } from "../features/analytics/HistoryTable";
import { RateChart, type ChartView } from "../features/analytics/RateChart";
import { StatsTiles } from "../features/analytics/StatsTiles";
import {
  api,
  isCancelled,
  type Currency,
  type HistoricalRatesResponse,
  type Interval,
} from "../lib/api";
import { formatCalendarDate, formatDateTime, todayIso } from "../lib/format";

/** Categorical series palette (validated for colour-blind separation). Max 5 series. */
const PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"];
const MAX_SERIES = PALETTE.length;
const EARLIEST = "1999-01-04"; // first ECB reference rate

type Preset = "1M" | "3M" | "6M" | "1Y" | "5Y" | "10Y" | "custom";
const PRESET_MONTHS: Record<Exclude<Preset, "custom">, number> = { "1M": 1, "3M": 3, "6M": 6, "1Y": 12, "5Y": 60, "10Y": 120 };

/** ISO date `months` months before `iso` (UTC, clamped to the month's last day). */
function monthsBefore(iso: string, months: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const target = new Date(Date.UTC(y, m - 1 - months, 1));
  const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(d, lastDay));
  return target.toISOString().slice(0, 10);
}

export function AnalyticsPage() {
  const today = todayIso();

  // --- filters -------------------------------------------------------------
  const [base, setBase] = useState("USD");
  // Colour follows the currency: each code keeps the slot it got when it was added.
  const [series, setSeries] = useState<{ code: string; color: string }[]>([
    { code: "EUR", color: PALETTE[0] },
    { code: "GBP", color: PALETTE[1] },
    { code: "INR", color: PALETTE[2] },
    { code: "JPY", color: PALETTE[3] },
  ]);
  const [preset, setPreset] = useState<Preset>("1Y");
  const [customStart, setCustomStart] = useState(monthsBefore(today, 12));
  const [customEnd, setCustomEnd] = useState(today);
  const [interval, setInterval] = useState<Interval>("daily");
  const [view, setView] = useState<ChartView>("pct");

  const start = preset === "custom" ? customStart : monthsBefore(today, PRESET_MONTHS[preset]);
  const end = preset === "custom" ? customEnd : today;
  const codes = series.map((s) => s.code).filter((c) => c !== base);
  const colors = useMemo(() => Object.fromEntries(series.map((s) => [s.code, s.color])), [series]);
  const effectiveView: ChartView = codes.length === 1 ? view : "pct";

  // --- currency list (ECB currencies only: historical data comes from the ECB) -----
  const [currencies, setCurrencies] = useState<Currency[]>([]);
  const [currencyError, setCurrencyError] = useState<string | null>(null);
  const [currencyReload, setCurrencyReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setCurrencyError(null);
    api
      .currencies(controller.signal)
      .then((r) => setCurrencies(r.currencies))
      .catch((err) => {
        if (!isCancelled(err)) setCurrencyError(err instanceof Error ? err.message : String(err));
      });
    return () => controller.abort();
  }, [currencyReload]);

  // --- historical data -------------------------------------------------------
  const [data, setData] = useState<HistoricalRatesResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const key = `${base}|${codes.join(",")}|${start}|${end}|${interval}`;

  useEffect(() => {
    if (codes.length === 0 || !start || !end) return;
    const controller = new AbortController();
    // Small delay so typing a custom date does not fire a request per keystroke.
    const timer = setTimeout(() => {
      setLoading(true);
      setError(null);
      api
        .historicalRates({ base, symbols: codes, start, end, interval }, controller.signal)
        .then((r) => setData(r))
        .catch((err) => {
          if (!isCancelled(err)) setError(err instanceof Error ? err.message : String(err));
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // `key` captures every input of the request.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, reload]);

  const addCurrency = (code: string) => {
    if (!code || series.some((s) => s.code === code) || series.length >= MAX_SERIES) return;
    const used = new Set(series.map((s) => s.color));
    setSeries([...series, { code, color: PALETTE.find((c) => !used.has(c))! }]);
  };
  const removeCurrency = (code: string) => setSeries(series.filter((s) => s.code !== code));

  const addable = currencies.filter((c) => c.code !== base && !series.some((s) => s.code === c.code));
  const shown = data && data.stats.length > 0 ? data : null;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-900">
          <BarChart3 className="size-6 text-blue-700" aria-hidden /> Currency analytics
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Historical exchange rates published by the European Central Bank. Compare up to {MAX_SERIES} currencies,
          see how much they moved over a period, and download the exact numbers.
        </p>
      </header>

      {/* One filter row scopes everything below it. */}
      <section aria-label="Filters" className="card space-y-4 p-5">
        <div className="grid gap-4 md:grid-cols-[10rem_1fr]">
          <div>
            <label htmlFor="an-base" className="field-label">
              Base currency
            </label>
            <select id="an-base" className="input" value={base} onChange={(e) => setBase(e.target.value)}>
              {(currencies.length ? currencies : [{ code: base, name: "" } as Currency]).map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} {c.name && `– ${c.name}`}
                </option>
              ))}
            </select>
          </div>

          <div>
            <span className="field-label" id="an-compare-label">
              Compare ({codes.length}/{MAX_SERIES})
            </span>
            <ul className="flex flex-wrap items-center gap-2" aria-labelledby="an-compare-label">
              {series.map((s) => (
                <li
                  key={s.code}
                  className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-sm ${
                    s.code === base ? "border-dashed border-slate-300 text-slate-400" : "border-slate-200 bg-white text-slate-800"
                  }`}
                  title={s.code === base ? "Same as the base currency, so it is not shown" : undefined}
                >
                  <span className="size-2.5 rounded-full" style={{ background: s.color }} aria-hidden />
                  <span className="font-mono font-medium">{s.code}</span>
                  <button
                    type="button"
                    onClick={() => removeCurrency(s.code)}
                    className="rounded-full p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    aria-label={`Remove ${s.code}`}
                  >
                    <X className="size-3.5" aria-hidden />
                  </button>
                </li>
              ))}
              {series.length < MAX_SERIES && (
                <li className="flex items-center gap-1">
                  <Plus className="size-4 text-slate-400" aria-hidden />
                  <select
                    aria-label="Add a currency to compare"
                    className="input w-auto py-1 text-sm"
                    value=""
                    onChange={(e) => addCurrency(e.target.value)}
                  >
                    <option value="">Add currency…</option>
                    {addable.map((c) => (
                      <option key={c.code} value={c.code}>
                        {c.code} – {c.name}
                      </option>
                    ))}
                  </select>
                </li>
              )}
            </ul>
          </div>
        </div>

        <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
          <Segmented
            label="Range"
            value={preset}
            onChange={(v) => setPreset(v as Preset)}
            options={[...Object.keys(PRESET_MONTHS), "custom"].map((p) => ({ value: p, label: p === "custom" ? "Custom" : p }))}
          />
          {preset === "custom" && (
            <div className="flex items-end gap-2">
              <div>
                <label htmlFor="an-start" className="field-label">
                  From
                </label>
                <input id="an-start" type="date" className="input" min={EARLIEST} max={customEnd || today} value={customStart} onChange={(e) => setCustomStart(e.target.value)} />
              </div>
              <div>
                <label htmlFor="an-end" className="field-label">
                  To
                </label>
                <input id="an-end" type="date" className="input" min={customStart || EARLIEST} max={today} value={customEnd} onChange={(e) => setCustomEnd(e.target.value)} />
              </div>
            </div>
          )}
          <Segmented
            label="Interval"
            value={interval}
            onChange={(v) => setInterval(v as Interval)}
            options={[
              { value: "daily", label: "Daily" },
              { value: "monthly", label: "Monthly" },
            ]}
          />
          <Segmented
            label="Chart shows"
            value={effectiveView}
            onChange={(v) => setView(v as ChartView)}
            options={[
              { value: "pct", label: "% change" },
              { value: "rate", label: "Rate", disabled: codes.length !== 1, hint: "Pick exactly one currency to chart its rate" },
            ]}
          />
        </div>
      </section>

      {currencyError && (
        <ErrorAlert title="Could not load the currency list" message={currencyError} onRetry={() => setCurrencyReload((n) => n + 1)} />
      )}

      {codes.length === 0 ? (
        <div className="card p-8 text-center text-sm text-slate-600">Add at least one currency (other than {base}) to see its history.</div>
      ) : (
        <>
          {error && <ErrorAlert title="Could not load historical rates" message={error} onRetry={() => setReload((n) => n + 1)} />}

          {!shown && loading && (
            <div className="card flex items-center justify-center gap-2 p-16 text-sm text-slate-500" role="status">
              <Loader2 className="size-5 animate-spin" aria-hidden /> Loading historical rates…
            </div>
          )}

          {shown && (
            // While new data loads, keep the old view visible but faded (no layout jump).
            <div className={`space-y-6 transition-opacity ${loading || error ? "opacity-50" : ""}`} aria-busy={loading}>
              <section aria-labelledby="chart-heading" className="card p-5">
                <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                  <h2 id="chart-heading" className="font-semibold text-slate-900">
                    {effectiveView === "pct"
                      ? `% change against ${shown.base}`
                      : `${shown.stats[0].currency} per 1 ${shown.base}`}
                  </h2>
                  <p className="text-xs text-slate-500">
                    {formatCalendarDate(shown.first_date)} – {formatCalendarDate(shown.last_date)} ·{" "}
                    {shown.interval === "monthly" ? "month-end rates" : "daily rates"}
                    {loading && (
                      <span className="ml-2 inline-flex items-center gap-1" role="status">
                        <Loader2 className="size-3 animate-spin" aria-hidden /> updating…
                      </span>
                    )}
                  </p>
                </div>
                {shown.stats.length > 1 && (
                  <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600" aria-label="Legend">
                    {shown.stats.map((s) => (
                      <li key={s.currency} className="flex items-center gap-1.5">
                        <span className="h-0.5 w-4 rounded" style={{ background: colors[s.currency] }} aria-hidden />
                        <span className="font-mono font-medium text-slate-800">{s.currency}</span> {s.name}
                      </li>
                    ))}
                  </ul>
                )}
                <RateChart data={shown} view={shown.stats.length === 1 ? effectiveView : "pct"} colors={colors} />
                {effectiveView === "pct" && (
                  <p className="mt-2 text-xs text-slate-500">
                    Above 0% means 1 {shown.base} buys more of that currency than on {formatCalendarDate(shown.first_date)} ({shown.base} got
                    stronger against it).
                  </p>
                )}
              </section>

              <StatsTiles data={shown} colors={colors} />

              <HistoryTable data={shown} />

              <SourcePanel data={shown} />
            </div>
          )}
        </>
      )}
    </div>
  );
}

function SourcePanel({ data }: { data: HistoricalRatesResponse }) {
  return (
    <section aria-labelledby="an-source-heading" className="card space-y-3 p-5 text-sm text-slate-700">
      <h2 id="an-source-heading" className="flex items-center gap-2 font-semibold text-slate-900">
        <Info className="size-4 text-blue-700" aria-hidden /> Where these numbers come from
      </h2>
      <p>
        <a href={data.source.url} target="_blank" rel="noreferrer" className="font-medium text-blue-700 hover:underline">
          {data.source.name}
        </a>{" "}
        – {data.source.description} Retrieved {formatDateTime(data.retrieved_at)}.
      </p>
      {data.notes.length > 0 && (
        <ul className="list-disc space-y-1 pl-5">
          {data.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      <details>
        <summary className="cursor-pointer font-medium text-slate-900">How each figure is calculated</summary>
        <dl className="mt-2 space-y-2">
          {Object.entries(data.definitions).map(([k, v]) => (
            <div key={k}>
              <dt className="font-mono text-xs font-semibold text-slate-800">{k}</dt>
              <dd className="text-slate-600">{v}</dd>
            </div>
          ))}
        </dl>
      </details>
      <p className="text-xs text-slate-500">
        Only currencies with ECB reference rates are available here. Currencies the converter prices with market rates (for example
        NGN or KES) have no long daily history in GlobeTax yet. Rates are mid-market reference rates, not what a bank or card will charge you.
      </p>
    </section>
  );
}

interface SegOption {
  value: string;
  label: string;
  disabled?: boolean;
  hint?: string;
}

function Segmented({ label, value, options, onChange }: { label: string; value: string; options: SegOption[]; onChange: (v: string) => void }) {
  return (
    <fieldset>
      <legend className="field-label">{label}</legend>
      <div className="inline-flex flex-wrap rounded-lg border border-slate-200 bg-slate-50 p-0.5">
        {options.map((o) => {
          const active = o.value === value;
          return (
            <button
              key={o.value}
              type="button"
              disabled={o.disabled}
              title={o.disabled ? o.hint : undefined}
              aria-pressed={active}
              onClick={() => onChange(o.value)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:text-slate-300 ${
                active ? "bg-white text-navy-900 shadow-sm ring-1 ring-slate-200" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              {o.label}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
