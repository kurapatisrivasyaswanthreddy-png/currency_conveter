import {
  ArrowRight,
  BadgeCheck,
  CalendarDays,
  ExternalLink,
  Info,
  Loader2,
  Package,
  Search,
  TriangleAlert,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { CountrySelect } from "../components/CountrySelect";
import { RestoredNote } from "../components/RestoredNote";
import { useRestored } from "../lib/history";
import { recordDuty } from "../lib/historyEntries";
import { ErrorAlert } from "../components/ErrorAlert";
import { Flag } from "../components/Flag";
import { useCountries } from "../hooks/useCountries";
import {
  api,
  isCancelled,
  type ImportDutyRequest,
  type ImportDutyResponse,
  type TariffHit,
  type TariffLine,
  type TariffMeasure,
} from "../lib/api";
import { formatCalendarDate, formatDecimal, normalizeAmountInput, todayIso, trimZeros } from "../lib/format";

/** Destinations with a connected official tariff. */
const CONNECTED: Record<string, { tariff: string; codeHint: string }> = {
  GB: { tariff: "UK Trade Tariff (HMRC)", codeHint: "10-digit commodity code, e.g. 6109100010" },
  US: { tariff: "US Harmonized Tariff Schedule (USITC)", codeHint: "8- or 10-digit HTS code, e.g. 6109100004" },
};

const KIND_LABEL: Record<TariffMeasure["kind"], string> = {
  third_country: "Third-country duty",
  preferential: "Tariff preference",
  additional: "Additional duty",
  vat: "Import VAT",
  general: "General rate",
  special: "Special rate",
  other: "Column 2 rate",
};

function parseRate(raw: string): string | undefined | null {
  const v = raw.trim().replace("%", "");
  if (v === "") return undefined;
  if (!/^\d{1,4}(\.\d{1,4})?$/.test(v) || Number(v) > 1000) return null;
  return v;
}

export function ImportDutyPage() {
  const ids = { value: useId(), currency: useId(), code: useId(), search: useId(), rate: useId(), date: useId() };
  const countries = useCountries();
  const list = countries.data?.countries ?? [];

  const restored = useRestored<ImportDutyRequest>();
  const saved = restored?.restore;
  const [destination, setDestination] = useState(saved?.destination ?? "GB");
  const [origin, setOrigin] = useState(saved?.origin ?? "CN");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<TariffHit[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [code, setCode] = useState(saved?.hs_code ?? "");
  const [line, setLine] = useState<TariffLine | null>(null);
  const [lineError, setLineError] = useState<string | null>(null);
  const [lineLoading, setLineLoading] = useState(false);

  const [valueInput, setValueInput] = useState(saved?.customs_value ?? "");
  const [valueCurrency, setValueCurrency] = useState(saved?.value_currency ?? "");
  const [claim, setClaim] = useState(saved?.claim_preference ?? false);
  const [manualInput, setManualInput] = useState(saved?.manual_duty_rate ?? "");
  const [showDate, setShowDate] = useState(!!saved?.date);
  const [date, setDate] = useState(saved?.date ?? "");
  const prevDestination = useRef(saved?.destination ?? "GB");

  const [result, setResult] = useState<ImportDutyResponse | null>(null);
  const [resultKey, setResultKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [touched, setTouched] = useState(false);

  const connected = CONNECTED[destination];
  const destCountry = list.find((c) => c.code === destination);
  const originCountry = list.find((c) => c.code === origin);
  const destCurrency = destCountry?.currencies.find((c) => c.minor_units !== null)?.code ?? "";
  const currencies = [
    ...new Set([destCurrency, ...(originCountry?.currencies ?? []).map((c) => c.code), "USD", "EUR"].filter(Boolean)),
  ];
  const effectiveCurrency = currencies.includes(valueCurrency) ? valueCurrency : destCurrency;
  const effectiveDate = connected && destination === "GB" && showDate ? date : "";

  // Reset code/search when the destination changes (codes differ between tariffs).
  useEffect(() => {
    if (prevDestination.current === destination) return; // first render: keep restored inputs
    prevDestination.current = destination;
    setHits(null);
    setCode("");
    setLine(null);
    setSearchError(null);
    setValueCurrency("");
  }, [destination]);

  // Load the published measures for the chosen code.
  const digits = code.replace(/\D/g, "");
  const codeComplete = destination === "GB" ? digits.length === 10 : digits.length === 8 || digits.length === 10;
  useEffect(() => {
    if (!connected || !codeComplete) {
      setLine(null);
      setLineError(null);
      return;
    }
    const controller = new AbortController();
    setLineLoading(true);
    setLineError(null);
    api
      .tariffLine(destination, digits, origin, effectiveDate || undefined, controller.signal)
      .then((l) => {
        setLine(l);
        setLineLoading(false);
      })
      .catch((err: unknown) => {
        if (isCancelled(err)) return;
        setLine(null);
        setLineError((err as Error).message);
        setLineLoading(false);
      });
    return () => controller.abort();
  }, [connected, codeComplete, destination, digits, origin, effectiveDate]);

  async function runSearch() {
    if (query.trim().length < 2) return;
    setSearching(true);
    setSearchError(null);
    try {
      const r = await api.tariffSearch(destination, query.trim());
      setHits(r.results);
    } catch (err) {
      setHits(null);
      setSearchError((err as Error).message);
    } finally {
      setSearching(false);
    }
  }

  const value = normalizeAmountInput(valueInput);
  const manualRate = connected ? undefined : parseRate(manualInput);
  const valueError =
    valueInput.trim() === "" ? "Enter the customs value." : value === null ? "Enter a positive number (e.g. 1000)." : null;
  const codeError = connected && !codeComplete ? `Enter a ${connected.codeHint.split(",")[0]} or pick one from the search.` : null;
  const manualError = connected
    ? null
    : manualRate === undefined
      ? "Type the duty rate to use (from the official tariff of this country)."
      : manualRate === null
        ? "Enter a number between 0 and 1000."
        : null;

  const requestKey = `${destination}|${origin}|${digits}|${value}|${effectiveCurrency}|${claim}|${manualRate ?? ""}|${effectiveDate}`;
  const outdated = result !== null && resultKey !== requestKey;

  async function handleSubmit(e?: FormEvent) {
    e?.preventDefault();
    setTouched(true);
    if (valueError || codeError || manualError || !value) return;
    setLoading(true);
    setError(null);
    try {
      const req: ImportDutyRequest = {
        destination,
        origin,
        hs_code: connected ? digits : undefined,
        customs_value: value,
        value_currency: effectiveCurrency || undefined,
        claim_preference: claim,
        manual_duty_rate: manualRate ?? undefined,
        date: effectiveDate || undefined,
      };
      const r = await api.importDuty(req);
      setResult(r);
      recordDuty(req, r);
      setResultKey(requestKey);
    } catch (err) {
      setError((err as Error).message);
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  const ready = !!countries.data;
  const hasPreference = line?.measures.some((m) => m.kind === "preferential" && m.applies_to_origin);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Import duty</h1>
        <p className="mt-1 max-w-2xl text-slate-600">
          Find the commodity (HS) code and see the duty from the official tariff. Connected live: United Kingdom and
          United States. For other countries you can enter the rate yourself; GlobeTax never guesses one.
        </p>
      </div>

      {countries.error && <ErrorAlert title="Could not load countries" message={countries.error} onRetry={countries.retry} />}

      <div className="grid gap-6 lg:grid-cols-5">
        <section aria-labelledby="duty-heading" className="card p-5 sm:p-6 lg:col-span-3">
          <h2 id="duty-heading" className="flex items-center gap-2 font-semibold text-slate-900">
            <Package className="size-4 text-blue-700" aria-hidden />
            Calculate import duty
          </h2>

          <form className="mt-5 space-y-5" onSubmit={handleSubmit} noValidate>
            {restored && !result && <RestoredNote at={restored.at} action="Calculate" />}
            <div className="grid gap-3 sm:grid-cols-2">
              <CountrySelect
                label="Origin (goods come from)"
                value={origin}
                countries={list}
                onChange={setOrigin}
                disabled={!ready}
                allowWithoutRate
              />
              <CountrySelect
                label="Destination (importing country)"
                value={destination}
                countries={list}
                onChange={setDestination}
                disabled={!ready}
                allowWithoutRate
              />
            </div>

            {connected ? (
              <p className="flex items-start gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2.5 text-sm text-teal-900">
                <BadgeCheck className="mt-0.5 size-4 shrink-0" aria-hidden />
                <span>
                  Live official tariff: <strong>{connected.tariff}</strong>.
                </span>
              </p>
            ) : (
              <p className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-900">
                <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
                <span>
                  No official tariff is connected for {destCountry?.name ?? destination} yet (connected: United Kingdom,
                  United States). You can enter the duty rate from that country's official tariff; it is labelled as your
                  own and not verified.
                </span>
              </p>
            )}

            {connected && (
              <>
                {/* Search */}
                <div>
                  <label htmlFor={ids.search} className="field-label">
                    Find the code (words or the first digits)
                  </label>
                  <div className="flex gap-2">
                    <input
                      id={ids.search}
                      className="input"
                      value={query}
                      placeholder="e.g. t-shirt or 6109"
                      autoComplete="off"
                      onChange={(e) => setQuery(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          runSearch();
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="btn-secondary flex shrink-0 items-center gap-1.5"
                      onClick={runSearch}
                      disabled={searching || query.trim().length < 2}
                    >
                      {searching ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <Search className="size-4" aria-hidden />}
                      Search
                    </button>
                  </div>
                  {searchError && <p className="mt-2 text-sm text-red-700">{searchError}</p>}
                  {hits && (
                    <div className="mt-2 max-h-64 overflow-y-auto rounded-xl border border-slate-200">
                      {hits.length === 0 ? (
                        <p className="px-3 py-2 text-sm text-slate-500">No declarable codes found. Try other words or fewer digits.</p>
                      ) : (
                        <ul className="divide-y divide-slate-100">
                          {hits.map((h) => (
                            <li key={h.code}>
                              <button
                                type="button"
                                onClick={() => setCode(h.code)}
                                className={`flex w-full gap-3 px-3 py-2 text-left text-sm hover:bg-blue-50 ${
                                  digits === h.code ? "bg-blue-50" : ""
                                }`}
                              >
                                <span className="font-mono font-medium text-slate-900">{h.code}</span>
                                <span className="text-slate-700">{h.description}</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>

                <div>
                  <label htmlFor={ids.code} className="field-label">
                    Commodity code
                  </label>
                  <input
                    id={ids.code}
                    className={`input font-mono ${touched && codeError ? "border-red-400" : ""}`}
                    value={code}
                    inputMode="numeric"
                    autoComplete="off"
                    placeholder={connected.codeHint.split("e.g. ")[1]}
                    onChange={(e) => setCode(e.target.value)}
                  />
                  <p className={`mt-1 text-xs ${touched && codeError ? "text-red-700" : "text-slate-500"}`}>
                    {(touched && codeError) || connected.codeHint}
                  </p>
                </div>

                {lineLoading && (
                  <p className="flex items-center gap-2 text-sm text-slate-500">
                    <Loader2 className="size-4 animate-spin" aria-hidden /> Loading the official measures…
                  </p>
                )}
                {lineError && <p className="text-sm text-red-700">{lineError}</p>}
              </>
            )}

            <div className="grid gap-3 sm:grid-cols-[1fr_10rem]">
              <div>
                <label htmlFor={ids.value} className="field-label">
                  Customs value
                </label>
                <input
                  id={ids.value}
                  className={`input h-14 text-xl tabular-nums ${touched && valueError ? "border-red-400" : ""}`}
                  inputMode="decimal"
                  autoComplete="off"
                  value={valueInput}
                  onChange={(e) => setValueInput(e.target.value)}
                  placeholder="e.g. 1000"
                />
                <p className={`mt-1 text-xs ${touched && valueError ? "text-red-700" : "text-slate-500"}`}>
                  {(touched && valueError) ||
                    (destination === "GB"
                      ? "Price of the goods plus transport and insurance up to the UK border."
                      : "The value of the goods as you enter it.")}
                </p>
              </div>
              <div>
                <label htmlFor={ids.currency} className="field-label">
                  Currency
                </label>
                <select
                  id={ids.currency}
                  className="input h-14"
                  value={effectiveCurrency}
                  onChange={(e) => setValueCurrency(e.target.value)}
                >
                  {currencies.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {connected && destination === "GB" && (
              <label className="flex items-start gap-2 text-sm text-slate-700">
                <input type="checkbox" className="mt-1" checked={claim} onChange={(e) => setClaim(e.target.checked)} />
                <span>
                  Claim a preferential rate for {originCountry?.name ?? origin}, if one is published
                  {line && !hasPreference ? " (none is published for this origin)" : ""}. The goods must meet the trade
                  agreement's rules of origin.
                </span>
              </label>
            )}

            {!connected && (
              <div>
                <label htmlFor={ids.rate} className="field-label">
                  Duty rate (your own, not verified)
                </label>
                <span className="flex items-center gap-1">
                  <input
                    id={ids.rate}
                    className={`input w-32 tabular-nums ${touched && manualError ? "border-red-400" : ""}`}
                    inputMode="decimal"
                    autoComplete="off"
                    placeholder="e.g. 12"
                    value={manualInput}
                    onChange={(e) => setManualInput(e.target.value)}
                  />
                  %
                </span>
                {touched && manualError && <p className="mt-1 text-xs text-red-700">{manualError}</p>}
              </div>
            )}

            {connected && destination === "GB" && (
              <div>
                {!showDate ? (
                  <button
                    type="button"
                    onClick={() => setShowDate(true)}
                    className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-700 hover:underline"
                  >
                    <CalendarDays className="size-4" aria-hidden />
                    Use the tariff of a past date
                  </button>
                ) : (
                  <div className="flex flex-wrap items-end gap-3">
                    <div className="w-full sm:w-56">
                      <label htmlFor={ids.date} className="field-label">
                        Date
                      </label>
                      <input id={ids.date} type="date" className="input" max={todayIso()} value={date} onChange={(e) => setDate(e.target.value)} />
                    </div>
                    <button
                      type="button"
                      className="btn-secondary h-12"
                      onClick={() => {
                        setShowDate(false);
                        setDate("");
                      }}
                    >
                      Use today
                    </button>
                  </div>
                )}
              </div>
            )}

            <button
              type="submit"
              disabled={!ready || loading}
              className="flex h-14 w-full items-center justify-center gap-2 rounded-xl bg-blue-700 text-base font-semibold text-white shadow-sm transition-colors hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-400"
            >
              {loading ? (
                <>
                  <Loader2 className="size-5 animate-spin" aria-hidden /> Calculating…
                </>
              ) : (
                <>Calculate</>
              )}
            </button>
          </form>

          <div className="mt-6">
            {error ? (
              <ErrorAlert title="Calculation failed" message={error} onRetry={() => handleSubmit()} />
            ) : result ? (
              <>
                {outdated && (
                  <p className="mb-3 rounded-lg bg-blue-50 px-3 py-2 text-sm text-blue-900">
                    You changed the inputs. Press <strong>Calculate</strong> to update the result.
                  </p>
                )}
                <DutyResult data={result} stale={outdated || loading} />
              </>
            ) : (
              <div className="flex h-32 items-center justify-center rounded-xl border border-dashed border-slate-300 px-4 text-center text-sm text-slate-500">
                Your result will appear here after you press Calculate.
              </div>
            )}
          </div>
        </section>

        <div className="space-y-6 lg:col-span-2">
          {line && <MeasuresCard line={line} originName={originCountry?.name ?? origin} />}
          <section className="card p-5 text-sm text-slate-600">
            <h2 className="font-semibold text-slate-900">How it is calculated</h2>
            <dl className="mt-2 space-y-2">
              <div>
                <dt className="font-medium text-slate-800">Duty (ad-valorem rate d)</dt>
                <dd className="font-mono text-xs">D = V × d / 100</dd>
              </div>
              <div>
                <dt className="font-medium text-slate-800">UK import VAT (rate v)</dt>
                <dd className="font-mono text-xs">IV = (V + D) × v / 100</dd>
              </div>
            </dl>
            <p className="mt-2">
              V is the customs value in the destination currency. Each amount is rounded once to the currency's smallest
              unit (half up). Duties per kilogram, per litre or mixed duties are shown exactly as published and not turned
              into a guessed amount.
            </p>
            <p className="mt-2">
              Not included: anti-dumping and other additional duties, US Chapter 99 duties, excise, and fees. These are
              listed where the tariff publishes them.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}

function MeasureList({ measures, originName }: { measures: TariffMeasure[]; originName: string }) {
  return (
    <ul className="mt-3 space-y-2">
      {measures.map((m, i) => (
        <li
          key={`${m.kind}-${m.area}-${m.expression}-${i}`}
          className={`rounded-lg border border-slate-200 px-3 py-2 ${
            m.applies_to_origin === false ? "text-slate-500" : "text-slate-700"
          }`}
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <span className="font-medium">{KIND_LABEL[m.kind]}</span>
            <span className="font-mono">{m.expression}</span>
          </div>
          <p className="text-xs">
            {m.area}
            {m.applies_to_origin === true && <span className="ml-1 text-teal-800">· applies to {originName}</span>}
            {m.applies_to_origin === false && <span className="ml-1">· not for {originName}</span>}
          </p>
          {m.note && <p className="text-xs text-slate-500">{m.note}</p>}
        </li>
      ))}
    </ul>
  );
}

function MeasuresCard({ line, originName }: { line: TariffLine; originName: string }) {
  const relevant = line.measures.filter((m) => m.applies_to_origin !== false);
  const others = line.measures.filter((m) => m.applies_to_origin === false);
  return (
    <section className="card p-5 text-sm" aria-labelledby="measures-heading">
      <h2 id="measures-heading" className="font-semibold text-slate-900">
        Official measures: <span className="font-mono">{line.code}</span>
      </h2>
      <p className="mt-1 text-slate-600">{line.description}</p>
      <MeasureList measures={relevant} originName={originName} />
      {others.length > 0 && (
        <details className="mt-2">
          <summary className="cursor-pointer text-xs font-medium text-blue-700">
            {others.length} other measure{others.length === 1 ? "" : "s"} for other countries
          </summary>
          <MeasureList measures={others} originName={originName} />
        </details>
      )}
      <dl className="mt-3 space-y-1 border-t border-slate-200 pt-3 text-xs text-slate-600">
        <div>
          <dt className="inline font-medium text-slate-800">Source: </dt>
          <dd className="inline">
            <a href={line.page_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-blue-700 hover:underline">
              {line.source.name}
              <ExternalLink className="size-3" aria-hidden />
            </a>{" "}
            (live)
          </dd>
        </div>
        {line.as_of && (
          <div>
            <dt className="inline font-medium text-slate-800">Tariff on: </dt>
            <dd className="inline">{formatCalendarDate(line.as_of)}</dd>
          </div>
        )}
        <div>
          <dt className="inline font-medium text-slate-800">Retrieved: </dt>
          <dd className="inline">{new Date(line.retrieved_at).toLocaleString()}</dd>
        </div>
      </dl>
      {line.footnotes.length > 0 && (
        <details className="mt-2 text-xs text-slate-600">
          <summary className="cursor-pointer">Footnotes ({line.footnotes.length})</summary>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {line.footnotes.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

function DutyResult({ data, stale }: { data: ImportDutyResponse; stale: boolean }) {
  const cur = data.currency;
  const rows: { label: string; value: string | null; exact?: string | null; strong?: boolean }[] = [
    { label: "Customs value (V)", value: data.customs_value },
    {
      label: `Import duty${data.duty_rate !== null ? ` ${trimZeros(data.duty_rate)}%` : ""} (D)`,
      value: data.duty_amount,
      exact: data.duty_unrounded,
      strong: true,
    },
  ];
  if (data.import_vat) {
    rows.push({
      label: `Import VAT ${trimZeros(data.import_vat.rate)}% on ${formatDecimal(data.import_vat.base)} (IV)`,
      value: data.import_vat.amount,
      exact: data.import_vat.amount_unrounded,
    });
  }
  if (data.total_taxes !== null) rows.push({ label: "Total import taxes", value: data.total_taxes, strong: true });
  if (data.landed_value !== null) rows.push({ label: "Value after import taxes", value: data.landed_value });

  const tone =
    data.status === "calculated"
      ? "border-teal-200 bg-teal-50/40"
      : "border-amber-200 bg-amber-50/60";

  return (
    <div className={`space-y-4 transition-opacity ${stale ? "opacity-60" : ""}`} aria-live="polite">
      <div className="flex flex-wrap items-center gap-2 text-sm text-slate-700">
        <Flag code={data.origin.code} className="h-4 w-6" />
        <span className="font-medium text-slate-900">{data.origin.name}</span>
        <ArrowRight className="size-4 text-slate-400" aria-hidden />
        <Flag code={data.destination.code} className="h-4 w-6" />
        <span className="font-medium text-slate-900">{data.destination.name}</span>
        {data.tariff && <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-600">{data.tariff.code}</span>}
      </div>

      {data.conversion && (
        <p className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-700">
          {formatDecimal(trimZeros(data.conversion.amount))} {data.conversion.from_currency} converted to{" "}
          <strong className="tabular-nums">
            {formatDecimal(data.conversion.converted_amount)} {cur}
          </strong>{" "}
          at {trimZeros(data.conversion.rate)} (
          {data.conversion.rate_kind === "central_bank_reference" ? "official ECB rate" : "market rate"}
          {data.conversion.rate_date ? `, ${formatCalendarDate(data.conversion.rate_date)}` : ""}).
        </p>
      )}

      <div className={`rounded-xl border p-4 ${tone}`}>
        <p className={`flex items-center gap-1.5 text-xs font-medium ${data.status === "calculated" ? "text-teal-800" : "text-amber-800"}`}>
          {data.status === "calculated" ? (
            <>
              <BadgeCheck className="size-3.5" aria-hidden /> Official rate: {data.duty_measure?.expression} (
              {data.duty_measure?.area})
            </>
          ) : data.status === "user_entered" ? (
            <>
              <TriangleAlert className="size-3.5" aria-hidden /> Your own rate, not verified
            </>
          ) : (
            <>
              <TriangleAlert className="size-3.5" aria-hidden /> Official duty is "{data.duty_measure?.expression}": not a
              percentage, so no amount is calculated
            </>
          )}
        </p>
        <dl className="mt-3 divide-y divide-slate-200">
          {rows.map((r) => (
            <div key={r.label} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2">
              <dt className="text-sm text-slate-700">{r.label}</dt>
              <dd className="text-right">
                <span className={`tabular-nums ${r.strong ? "text-xl font-semibold text-slate-900" : "text-base text-slate-800"}`}>
                  {r.value === null ? "not calculated" : `${formatDecimal(r.value)} ${cur}`}
                </span>
                {r.exact && r.value && trimZeros(r.exact) !== trimZeros(r.value) && (
                  <span className="block font-mono text-xs text-slate-500">exact: {formatDecimal(trimZeros(r.exact))}</span>
                )}
              </dd>
            </div>
          ))}
        </dl>
      </div>

      {data.notes.map((n) => (
        <p key={n} className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
          {n}
        </p>
      ))}

      {data.steps.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Step by step</h3>
          <ol className="mt-2 space-y-2">
            {data.steps.map((s, i) => (
              <li key={s.title} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
                <p className="font-medium text-slate-800">
                  {i + 1}. {s.title} <span className="font-mono text-xs font-normal text-slate-500">{s.formula}</span>
                </p>
                <p className="mt-0.5 font-mono text-xs break-words text-slate-700">{s.calculation}</p>
              </li>
            ))}
          </ol>
        </div>
      )}

      <div className="text-xs text-slate-500">
        {data.import_vat && (
          <p className="mb-2">
            Import VAT rule:{" "}
            <a href={data.import_vat.source.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
              {data.import_vat.source.name}
            </a>
          </p>
        )}
        <p className="font-medium text-slate-700">Assumptions</p>
        <ul className="mt-1 list-disc space-y-0.5 pl-5">
          {data.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
        <p className="mt-2">{data.disclaimer}</p>
      </div>
    </div>
  );
}
