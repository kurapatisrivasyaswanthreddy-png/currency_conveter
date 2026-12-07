import { BadgeCheck, Info, Loader2, Scale, TriangleAlert, X } from "lucide-react";
import { useId, useState, type FormEvent } from "react";

import { CountrySelect } from "../components/CountrySelect";
import { ErrorAlert } from "../components/ErrorAlert";
import { Flag } from "../components/Flag";
import { useCountries } from "../hooks/useCountries";
import { RestoredNote } from "../components/RestoredNote";
import { api, type CompareRequest, type CompareResponse, type CompareRow } from "../lib/api";
import { formatDecimal, normalizeAmountInput, trimZeros } from "../lib/format";
import { useRestored } from "../lib/history";
import { recordCompare } from "../lib/historyEntries";

const DEFAULT_TO = ["DE", "GB", "JP", "US"];
const MAX = 10;
const TARIFF_HINT: Record<string, string> = { GB: "10-digit UK code", US: "8/10-digit HTS code" };

export function ComparePage() {
  const ids = { amount: useId(), add: useId() };
  const countries = useCountries();
  const list = countries.data?.countries ?? [];

  const restored = useRestored<CompareRequest>();
  const saved = restored?.restore;
  const [from, setFrom] = useState(saved?.from_country ?? "US");
  const [to, setTo] = useState<string[]>(saved?.to_countries ?? DEFAULT_TO);
  const [amountInput, setAmountInput] = useState(saved?.amount ?? "");
  const [hs, setHs] = useState<Record<string, string>>(saved?.hs_codes ?? {});
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [touched, setTouched] = useState(false);

  const amount = normalizeAmountInput(amountInput);
  const amountError = amountInput.trim() === "" ? "Enter an amount." : amount === null ? "Enter a positive number." : null;
  const toError = to.length < 2 ? "Choose at least 2 destinations." : null;
  const fromCountry = list.find((c) => c.code === from);
  const name = (code: string) => list.find((c) => c.code === code)?.name ?? code;

  async function handleSubmit(e?: FormEvent) {
    e?.preventDefault();
    setTouched(true);
    if (amountError || toError || !amount) return;
    setLoading(true);
    setError(null);
    try {
      const codes = Object.fromEntries(
        Object.entries(hs).filter(([k, v]) => to.includes(k) && TARIFF_HINT[k] && v.trim()),
      );
      const req: CompareRequest = { amount, from_country: from, to_countries: to, hs_codes: codes };
      const r = await api.compare(req);
      setResult(r);
      recordCompare(req, r);
    } catch (err) {
      setError((err as Error).message);
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Compare countries</h1>
        <p className="mt-1 max-w-2xl text-slate-600">
          The same net price sent to several countries: converted, with each country's official VAT/GST and, for the UK
          and US, import duty if you give a commodity code. Only fully calculated totals are ranked.
        </p>
      </div>

      {countries.error && <ErrorAlert title="Could not load countries" message={countries.error} onRetry={countries.retry} />}

      <section className="card p-5 sm:p-6" aria-labelledby="cmp-heading">
        <h2 id="cmp-heading" className="flex items-center gap-2 font-semibold text-slate-900">
          <Scale className="size-4 text-blue-700" aria-hidden /> What to compare
        </h2>
        <form className="mt-5 space-y-5" onSubmit={handleSubmit} noValidate>
          {restored && !result && <RestoredNote at={restored.at} action="Compare" />}
          <div className="grid gap-3 sm:grid-cols-2">
            <CountrySelect label="Source country (seller)" value={from} countries={list} onChange={setFrom} disabled={!countries.data} />
            <div>
              <label htmlFor={ids.amount} className="field-label">
                Net price {fromCountry?.rate_currency ? `(${fromCountry.rate_currency})` : ""}
              </label>
              <input
                id={ids.amount}
                className={`input h-14 text-xl tabular-nums ${touched && amountError ? "border-red-400" : ""}`}
                inputMode="decimal"
                autoComplete="off"
                placeholder="e.g. 1000"
                value={amountInput}
                onChange={(e) => setAmountInput(e.target.value)}
              />
              {touched && amountError && <p className="mt-1 text-xs text-red-700">{amountError}</p>}
            </div>
          </div>

          <div>
            <span className="field-label">Destinations ({to.length} of up to {MAX})</span>
            <ul className="flex flex-wrap gap-2">
              {to.map((code) => (
                <li key={code} className="flex items-center gap-1.5 rounded-full border border-slate-300 bg-white py-1 pr-1 pl-2 text-sm">
                  <Flag code={code} className="h-3.5 w-5" />
                  {name(code)}
                  <button
                    type="button"
                    aria-label={`Remove ${name(code)}`}
                    className="grid size-6 place-items-center rounded-full text-slate-500 hover:bg-slate-100"
                    onClick={() => setTo((t) => t.filter((c) => c !== code))}
                  >
                    <X className="size-3.5" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
            {to.length < MAX && (
              <div className="mt-2 flex items-center gap-2">
                <label htmlFor={ids.add} className="text-sm text-slate-700">
                  Add
                </label>
                <select
                  id={ids.add}
                  className="input h-10 w-auto py-0"
                  value=""
                  onChange={(e) => e.target.value && setTo((t) => [...t, e.target.value])}
                >
                  <option value="">choose a country…</option>
                  {list
                    .filter((c) => !to.includes(c.code))
                    .map((c) => (
                      <option key={c.code} value={c.code}>
                        {c.name}
                      </option>
                    ))}
                </select>
              </div>
            )}
            {touched && toError && <p className="mt-1 text-xs text-red-700">{toError}</p>}
          </div>

          {to.some((c) => TARIFF_HINT[c]) && (
            <fieldset>
              <legend className="field-label">Import duty (optional): commodity code per connected tariff</legend>
              <div className="grid gap-3 sm:grid-cols-2">
                {to
                  .filter((c) => TARIFF_HINT[c])
                  .map((c) => (
                    <label key={c} className="text-sm text-slate-700">
                      {name(c)}
                      <input
                        className="input mt-1 font-mono"
                        inputMode="numeric"
                        autoComplete="off"
                        placeholder={TARIFF_HINT[c]}
                        value={hs[c] ?? ""}
                        onChange={(e) => setHs((h) => ({ ...h, [c]: e.target.value }))}
                      />
                    </label>
                  ))}
              </div>
              <p className="mt-1 text-xs text-slate-500">Find codes on the Import duty page. Leave empty to compare VAT/GST only.</p>
            </fieldset>
          )}

          <button
            type="submit"
            disabled={!countries.data || loading}
            className="flex h-14 w-full items-center justify-center gap-2 rounded-xl bg-blue-700 text-base font-semibold text-white shadow-sm transition-colors hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-400"
          >
            {loading ? (
              <>
                <Loader2 className="size-5 animate-spin" aria-hidden /> Comparing…
              </>
            ) : (
              <>Compare</>
            )}
          </button>
        </form>
      </section>

      {error && <ErrorAlert title="Comparison failed" message={error} onRetry={() => handleSubmit()} />}
      {result && <CompareResult data={result} />}
    </div>
  );
}

function CompareResult({ data }: { data: CompareResponse }) {
  const cur = data.source_currency;
  const ranked = data.rows.filter((r) => r.rank !== null).sort((a, b) => (a.rank ?? 0) - (b.rank ?? 0));
  const unranked = data.rows.filter((r) => r.rank === null);

  return (
    <div className="space-y-6" aria-live="polite">
      <section className="card p-5 sm:p-6" aria-labelledby="chart-heading">
        <h2 id="chart-heading" className="font-semibold text-slate-900">
          Total cost in {cur}, lowest first
        </h2>
        <p className="mt-0.5 text-sm text-slate-600">
          {formatDecimal(trimZeros(data.amount))} {cur} net price from {data.from_country.name}
        </p>
        {ranked.length === 0 ? (
          <p className="mt-4 text-sm text-slate-500">No destination could be fully calculated, so nothing is ranked.</p>
        ) : (
          <BarChart rows={ranked} currency={cur} net={data.amount} />
        )}
        {unranked.length > 0 && (
          <p className="mt-3 flex items-start gap-1.5 text-sm text-amber-800">
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
            Not ranked: {unranked.map((r) => r.country.name).join(", ")} (see the table for why).
          </p>
        )}
      </section>

      <section className="card p-5 sm:p-6" aria-labelledby="table-heading">
        <h2 id="table-heading" className="font-semibold text-slate-900">
          Breakdown
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-sm">
            <thead className="border-b border-slate-200 text-xs text-slate-500">
              <tr>
                <th className="py-2 pr-3 font-medium">#</th>
                <th className="py-2 pr-3 font-medium">Destination</th>
                <th className="py-2 pr-3 text-right font-medium">Converted (C)</th>
                <th className="py-2 pr-3 text-right font-medium">VAT/GST</th>
                <th className="py-2 pr-3 text-right font-medium">Import duty</th>
                <th className="py-2 pr-3 text-right font-medium">Total</th>
                <th className="py-2 text-right font-medium">Total in {cur}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 align-top">
              {[...ranked, ...unranked].map((r) => (
                <Row key={r.country.code} r={r} source={cur} />
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 space-y-2">
          {data.notes.map((n) => (
            <p key={n} className="flex items-start gap-2 text-sm text-slate-700">
              <Info className="mt-0.5 size-4 shrink-0 text-blue-700" aria-hidden />
              {n}
            </p>
          ))}
        </div>
        <div className="mt-4 text-xs text-slate-500">
          <p className="font-medium text-slate-700">Assumptions</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {data.assumptions.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
          <p className="mt-2">{data.disclaimer}</p>
        </div>
      </section>
    </div>
  );
}

function money(v: string | null, cur: string | null) {
  return v === null ? "–" : `${formatDecimal(v)} ${cur ?? ""}`;
}

function Row({ r, source }: { r: CompareRow; source: string }) {
  const tax =
    r.tax_status === "verified"
      ? `${money(r.tax_amount, r.currency)} (${trimZeros(r.tax_rate ?? "")}%)`
      : r.tax_status === "no_national_tax"
        ? "none (no national tax)"
        : r.tax_status === "replaced_by_import_vat"
          ? `import VAT ${money(r.import_vat_amount, r.currency)} (${trimZeros(r.import_vat_rate ?? "")}%)`
          : "not verified";
  const duty =
    r.duty_status === "calculated"
      ? `${money(r.duty_amount, r.currency)} (${trimZeros(r.duty_rate ?? "")}%)`
      : r.duty_status === "not_calculated"
        ? r.duty_expression ?? "not calculated"
        : r.duty_status === "unavailable"
          ? "not available"
          : "not included";
  return (
    <tr className={r.rank === null ? "text-slate-500" : "text-slate-800"}>
      <td className="py-2 pr-3 tabular-nums">{r.rank ?? "–"}</td>
      <td className="py-2 pr-3">
        <span className="flex items-center gap-1.5 font-medium">
          <Flag code={r.country.code} className="h-3.5 w-5" />
          {r.country.name}
        </span>
        {r.rate && r.converted && (
          <span className="block text-xs text-slate-500">
            1 {source} = {trimZeros(r.rate)} {r.currency} ({r.rate_kind === "market" ? "market rate" : "ECB"})
          </span>
        )}
        {r.issues.map((i) => (
          <span key={i} className="mt-0.5 block text-xs text-amber-800">
            {i}
          </span>
        ))}
      </td>
      <td className="py-2 pr-3 text-right tabular-nums">{money(r.base, r.currency)}</td>
      <td className="py-2 pr-3 text-right tabular-nums">
        {tax}
        {r.tax_status === "verified" && r.tax_source && (
          <span className="flex items-center justify-end gap-1 text-xs text-teal-800">
            <BadgeCheck className="size-3" aria-hidden />
            {r.tax_source}
          </span>
        )}
      </td>
      <td className="py-2 pr-3 text-right tabular-nums">{duty}</td>
      <td className="py-2 pr-3 text-right font-medium tabular-nums">{money(r.total, r.currency)}</td>
      <td className="py-2 text-right font-semibold tabular-nums">{money(r.total_in_source, source)}</td>
    </tr>
  );
}

/**
 * One series (total in the source currency), so one colour. Bars start at zero, sorted
 * lowest first, value labelled at the bar end; hover shows the breakdown.
 */
function BarChart({ rows, currency, net }: { rows: CompareRow[]; currency: string; net: string }) {
  const [hover, setHover] = useState<string | null>(null);
  const max = Math.max(...rows.map((r) => Number(r.total_in_source)));
  // Display-only geometry: widths are percentages of the largest total; values shown are the exact strings.
  return (
    <figure className="mt-4">
      <ul className="space-y-1.5">
        {rows.map((r) => {
          const pct = (Number(r.total_in_source) / max) * 100;
          const extra = Number(r.total_in_source) - Number(net);
          return (
            <li
              key={r.country.code}
              className="relative grid grid-cols-[7rem_1fr_auto] items-center gap-3 rounded-md py-1 sm:grid-cols-[11rem_1fr_auto]"
              onMouseEnter={() => setHover(r.country.code)}
              onMouseLeave={() => setHover(null)}
            >
              <span className="flex items-center gap-1.5 truncate text-sm text-slate-800">
                <Flag code={r.country.code} className="h-3.5 w-5 shrink-0" />
                <span className="truncate">{r.country.name}</span>
              </span>
              <span className="block h-5 border-l border-slate-300">
                <span
                  className="block h-5 rounded-r-[4px] bg-[#257de0] transition-opacity"
                  style={{ width: `${pct}%`, minWidth: "4px", opacity: hover && hover !== r.country.code ? 0.55 : 1 }}
                />
              </span>
              <span className="text-right text-sm whitespace-nowrap text-slate-900 tabular-nums">
                {formatDecimal(r.total_in_source ?? "")} {currency}
              </span>
              {hover === r.country.code && (
                <span
                  role="tooltip"
                  className="pointer-events-none absolute top-full left-32 z-10 mt-1 w-64 rounded-lg border border-slate-200 bg-white p-2.5 text-xs text-slate-700 shadow-lg sm:left-44"
                >
                  <span className="block font-medium text-slate-900">
                    #{r.rank} {r.country.name}
                  </span>
                  <span className="block">
                    Total: {formatDecimal(r.total ?? "")} {r.currency}
                  </span>
                  <span className="block">
                    = {formatDecimal(r.total_in_source ?? "")} {currency} ({extra >= 0 ? "+" : ""}
                    {formatDecimal(extra.toFixed(2))} over the net price)
                  </span>
                  {r.tax_status === "verified" && <span className="block">VAT/GST {trimZeros(r.tax_rate ?? "")}%</span>}
                  {r.duty_status === "calculated" && <span className="block">Duty {trimZeros(r.duty_rate ?? "")}%</span>}
                  {r.import_vat_rate && <span className="block">Import VAT {trimZeros(r.import_vat_rate)}%</span>}
                </span>
              )}
            </li>
          );
        })}
      </ul>
      <figcaption className="mt-2 text-xs text-slate-500">
        Bars start at zero. Exact values are in the table below.
      </figcaption>
    </figure>
  );
}
