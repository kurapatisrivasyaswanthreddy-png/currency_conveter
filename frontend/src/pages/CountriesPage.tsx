import { BadgeCheck, Database, ExternalLink, Globe2, Loader2, Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { ErrorAlert } from "../components/ErrorAlert";
import { Flag } from "../components/Flag";
import { useCountries } from "../hooks/useCountries";
import {
  api,
  isCancelled,
  type Country,
  type CountryProfile,
  type DatabaseStatus,
  type TaxRule,
  type TaxRulesResponse,
} from "../lib/api";
import { formatCalendarDate, formatDateTime, trimZeros } from "../lib/format";

type Filter = "all" | "verified" | "none" | "missing";

const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "verified", label: "Verified tax rate" },
  { value: "none", label: "No national VAT" },
  { value: "missing", label: "No verified rate yet" },
];

function matches(c: Country, f: Filter) {
  if (f === "verified") return c.tax_source === "eu_tedb" || c.tax_source === "official_rule";
  if (f === "none") return c.tax_source === "no_national_tax";
  if (f === "missing") return c.tax_source === null;
  return true;
}

/** Phase 3: browse the country / currency / tax-rule database, with the source of every rate. */
export function CountriesPage() {
  const countries = useCountries();
  const [rules, setRules] = useState<TaxRulesResponse | null>(null);
  const [status, setStatus] = useState<DatabaseStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    Promise.all([api.taxRules(controller.signal), api.databaseStatus(controller.signal)])
      .then(([r, s]) => {
        setRules(r);
        setStatus(s);
      })
      .catch((err) => {
        if (!isCancelled(err)) setError((err as Error).message);
      });
    return () => controller.abort();
  }, [reload]);

  // The rule in force today for each country (non-EU countries only).
  const ruleByCountry = useMemo(() => {
    const m = new Map<string, TaxRule>();
    for (const r of rules?.rules ?? []) if (r.in_force) m.set(r.country.code, r);
    return m;
  }, [rules]);

  const list = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (countries.data?.countries ?? [])
      .filter((c) => matches(c, filter))
      .filter(
        (c) =>
          !q ||
          c.name.toLowerCase().includes(q) ||
          c.code.toLowerCase() === q ||
          c.currencies.some((cur) => cur.code.toLowerCase().includes(q)),
      )
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [countries.data, query, filter]);

  const counts = useMemo(() => {
    const all = countries.data?.countries ?? [];
    return Object.fromEntries(FILTERS.map((f) => [f.value, all.filter((c) => matches(c, f.value)).length])) as Record<
      Filter,
      number
    >;
  }, [countries.data]);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-slate-900">
          <Globe2 className="size-6 text-blue-700" aria-hidden /> Country &amp; tax database
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-600">
          Every country and territory with its currencies and its consumption-tax source. Only exact rates from official
          sources are used: the 27 EU countries live from the European Commission, other countries from their government's
          own publication. Where no official rate is stored yet, GlobeTax does not estimate one.
        </p>
      </header>

      {(countries.error || error) && (
        <ErrorAlert
          title="Could not load the database"
          message={countries.error ?? error ?? ""}
          onRetry={() => {
            countries.retry();
            setReload((n) => n + 1);
          }}
        />
      )}

      <section aria-label="Filters" className="card flex flex-wrap items-end gap-4 p-5">
        <div className="min-w-56 flex-1">
          <label htmlFor="cty-search" className="field-label">
            Search
          </label>
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              id="cty-search"
              className="input pl-9"
              placeholder="Country, code or currency (e.g. india, IN, INR)"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
        </div>
        <fieldset>
          <legend className="field-label">Show</legend>
          <div className="inline-flex flex-wrap rounded-lg border border-slate-200 bg-slate-50 p-0.5">
            {FILTERS.map((f) => (
              <button
                key={f.value}
                type="button"
                aria-pressed={filter === f.value}
                onClick={() => setFilter(f.value)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                  filter === f.value ? "bg-white text-navy-900 shadow-sm ring-1 ring-slate-200" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {f.label} <span className="text-slate-400 tabular-nums">{counts[f.value] ?? ""}</span>
              </button>
            ))}
          </div>
        </fieldset>
      </section>

      <div className="grid gap-6 lg:grid-cols-5">
        <section aria-labelledby="cty-table" className="card overflow-hidden lg:col-span-3">
          <h2 id="cty-table" className="sr-only">
            Countries
          </h2>
          {countries.loading && !countries.data ? (
            <p className="flex items-center justify-center gap-2 p-12 text-sm text-slate-500" role="status">
              <Loader2 className="size-5 animate-spin" aria-hidden /> Loading countries…
            </p>
          ) : (
            <div className="max-h-[70vh] overflow-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-white text-left text-xs text-slate-500 shadow-[0_1px_0_#e2e8f0]">
                  <tr>
                    <th scope="col" className="px-4 py-2 font-medium">Country</th>
                    <th scope="col" className="px-2 py-2 font-medium">Currency</th>
                    <th scope="col" className="px-2 py-2 font-medium">Tax today</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {list.map((c) => (
                    <tr
                      key={c.code}
                      className={`cursor-pointer hover:bg-slate-50 ${selected === c.code ? "bg-blue-50/60" : ""}`}
                      onClick={() => setSelected(c.code)}
                    >
                      <th scope="row" className="px-4 py-2 text-left font-normal">
                        <button
                          type="button"
                          className="flex items-center gap-2 text-left text-slate-900 hover:underline"
                          onClick={() => setSelected(c.code)}
                        >
                          <Flag code={c.code} />
                          {c.name}
                          <span className="font-mono text-xs text-slate-400">{c.code}</span>
                        </button>
                      </th>
                      <td className="px-2 py-2 font-mono text-xs text-slate-700">
                        {c.currencies.map((cur) => cur.code).join(", ") || "—"}
                      </td>
                      <td className="px-2 py-2">
                        <TaxCell country={c} rule={ruleByCountry.get(c.code)} />
                      </td>
                    </tr>
                  ))}
                  {list.length === 0 && (
                    <tr>
                      <td colSpan={3} className="px-4 py-8 text-center text-slate-500">
                        No country matches.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <div className="space-y-6 lg:col-span-2">
          {selected ? (
            <CountryDetail code={selected} onClose={() => setSelected(null)} />
          ) : (
            <div className="card p-6 text-sm text-slate-500">Select a country to see its currencies, tax source and rule history.</div>
          )}
          {status && <DatabaseCard status={status} rules={rules} />}
        </div>
      </div>
    </div>
  );
}

function TaxCell({ country, rule }: { country: Country; rule?: TaxRule }) {
  if (country.tax_source === "eu_tedb") {
    return <span className="text-xs text-teal-800">EU VAT · live from the European Commission</span>;
  }
  if (country.tax_source === "no_national_tax") {
    return <span className="text-xs text-slate-600">No national VAT/GST</span>;
  }
  if (country.tax_source === "official_rule" && rule) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-slate-900">
        <BadgeCheck className="size-3.5 text-teal-600" aria-hidden />
        {rule.tax_name} <strong className="font-mono">{trimZeros(rule.rate ?? "")}%</strong>
      </span>
    );
  }
  return <span className="text-xs text-slate-400">No verified rate yet</span>;
}

function CountryDetail({ code, onClose }: { code: string; onClose: () => void }) {
  const [data, setData] = useState<CountryProfile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    api
      .countryProfile(code, controller.signal)
      .then(setData)
      .catch((err) => {
        if (!isCancelled(err)) setError((err as Error).message);
      });
    return () => controller.abort();
  }, [code, attempt]);

  if (error) return <ErrorAlert title="Could not load the country" message={error} onRetry={() => setAttempt((n) => n + 1)} />;
  const shown = data && data.code === code ? data : null;
  if (!shown) {
    return (
      <div className="card flex items-center justify-center gap-2 p-10 text-sm text-slate-500" role="status">
        <Loader2 className="size-5 animate-spin" aria-hidden /> Loading…
      </div>
    );
  }

  return (
    <section aria-labelledby="cty-detail" className="card space-y-4 p-5 text-sm">
      <div className="flex items-start justify-between gap-2">
        <h2 id="cty-detail" className="flex items-center gap-2 text-lg font-semibold text-slate-900">
          <Flag code={shown.code} className="h-5 w-7" /> {shown.name}
        </h2>
        <button type="button" onClick={onClose} className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700" aria-label="Close details">
          <X className="size-4" aria-hidden />
        </button>
      </div>

      <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1.5">
        <dt className="text-slate-500">ISO code</dt>
        <dd className="font-mono">{shown.code}</dd>
        <dt className="text-slate-500">Currencies</dt>
        <dd>
          {shown.currencies.map((c) => (
            <span key={c.code} className="block">
              <span className="font-mono font-medium">{c.code}</span> {c.name}{" "}
              <span className="text-slate-400">({c.minor_units ?? "n/a"} decimals)</span>
            </span>
          ))}
        </dd>
        <dt className="text-slate-500">Exchange rate</dt>
        <dd>
          {shown.rate_source === "ecb"
            ? `${shown.rate_currency}: official ECB rate`
            : shown.rate_source === "market"
              ? `${shown.rate_currency}: market rate (the ECB does not publish it)`
              : "No exchange-rate source"}
        </dd>
      </dl>

      <p
        className={`rounded-lg border p-3 ${
          shown.tax_source === null ? "border-amber-200 bg-amber-50 text-amber-900" : "border-teal-200 bg-teal-50 text-teal-900"
        }`}
      >
        {shown.tax_summary}
      </p>

      {shown.rule_history.length > 0 && (
        <div>
          <h3 className="font-semibold text-slate-900">Stored tax rules</h3>
          <ul className="mt-2 space-y-2">
            {shown.rule_history.map((r) => (
              <li key={r.id ?? r.effective_from ?? "rule"} className="rounded-lg border border-slate-200 p-3">
                <p className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="font-medium text-slate-900">
                    {r.kind === "none" ? `No national ${r.tax_name}` : `${r.tax_name} ${trimZeros(r.rate ?? "")}%`}
                  </span>
                  <span className={`text-xs ${r.in_force ? "text-teal-700" : "text-slate-500"}`}>
                    {r.in_force ? "in force today" : "not in force today"}
                  </span>
                </p>
                <p className="mt-1 text-xs text-slate-600">
                  {r.effective_from ? `From ${formatCalendarDate(r.effective_from)}` : "Start date not recorded"}
                  {r.valid_until && ` until ${formatCalendarDate(r.valid_until)}`} · coverage {r.coverage} · checked{" "}
                  {formatCalendarDate(r.verified_on)}
                  {r.stale && <span className="text-amber-700"> · due for re-check</span>}
                </p>
                {r.note && <p className="mt-1 text-xs text-slate-600">{r.note}</p>}
                {r.other_rates.length > 0 && (
                  <p className="mt-1 text-xs text-slate-700">
                    Other official rates:{" "}
                    {r.other_rates.map((o) => `${o.rate}% (${o.label})`).join(", ")}
                  </p>
                )}
                <a
                  href={r.source.url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:underline"
                >
                  {r.source.name} <ExternalLink className="size-3" aria-hidden />
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function DatabaseCard({ status, rules }: { status: DatabaseStatus; rules: TaxRulesResponse | null }) {
  return (
    <section aria-labelledby="db-status" className="card space-y-2 p-5 text-xs text-slate-600">
      <h2 id="db-status" className="flex items-center gap-2 text-sm font-semibold text-slate-900">
        <Database className="size-4 text-blue-700" aria-hidden /> Database
      </h2>
      <p>
        {status.counts.countries} countries · {status.counts.currencies} currencies · {status.counts.tax_rules} tax rules ·{" "}
        {status.counts.data_sources} sources
      </p>
      <p>
        {status.backend} · schema {status.schema_revision} · loaded {formatDateTime(status.seeded_at)} from{" "}
        {status.seed_files.map((f) => (
          <code key={f} className="mr-1">
            {f}
          </code>
        ))}
      </p>
      {rules && (
        <p>
          Stored rules are re-checked against their source every {rules.review_after_days} days. {rules.eu_note}
        </p>
      )}
    </section>
  );
}
