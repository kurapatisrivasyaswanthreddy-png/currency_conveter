import {
  ArrowLeftRight,
  ArrowRight,
  ArrowUpDown,
  BadgeCheck,
  Calculator,
  CalendarDays,
  ExternalLink,
  Info,
  Loader2,
  TriangleAlert,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { CountrySelect } from "../components/CountrySelect";
import { ErrorAlert } from "../components/ErrorAlert";
import { Flag } from "../components/Flag";
import { useCountries } from "../hooks/useCountries";
import {
  api,
  isCancelled,
  type RateChoice,
  type VatCalculateRequest,
  type VatCalculateResponse,
  type VatMode,
  type VatRatesResponse,
} from "../lib/api";
import { formatCalendarDate, formatDecimal, normalizeAmountInput, todayIso, trimZeros } from "../lib/format";
import { useRestored } from "../lib/history";
import { recordTax } from "../lib/historyEntries";
import { RestoredNote } from "../components/RestoredNote";

const DEFAULT_FROM = "US";
const DEFAULT_TO = "DE";

/** "18" or "18.5" -> same string; "" -> undefined; anything else -> null (invalid). */
function parseRate(raw: string): string | undefined | null {
  const v = raw.trim().replace("%", "");
  if (v === "") return undefined;
  if (!/^\d{1,3}(\.\d{1,4})?$/.test(v) || Number(v) > 100) return null;
  return v;
}

/** Which rate the user picked: "standard", "other:<rate>" or "custom". */
type Pick = "standard" | `other:${string}` | "custom";

export function TaxPage() {
  const amountId = useId();
  const currencyId = useId();
  const customId = useId();
  const dateId = useId();
  const countries = useCountries();
  const list = countries.data?.countries ?? [];

  const restored = useRestored<VatCalculateRequest>();
  const saved = restored?.restore;
  const savedPick: Pick =
    saved?.rate_choice === "custom" ? "custom" : saved?.rate_choice === "other" && saved.rate ? `other:${saved.rate}` : "standard";
  const [fromCode, setFromCode] = useState(saved?.from_country ?? DEFAULT_FROM);
  const [code, setCode] = useState(saved?.to_country ?? DEFAULT_TO); // destination: its tax is applied
  const [mode, setMode] = useState<VatMode>(saved?.mode ?? "add");
  const [amountInput, setAmountInput] = useState(saved?.amount ?? "");
  const [amountCurrency, setAmountCurrency] = useState(saved?.amount_currency ?? "");
  const [currency, setCurrency] = useState(saved?.currency ?? ""); // tax currency ("" = automatic)
  const [pick, setPick] = useState<Pick>(savedPick);
  const [customInput, setCustomInput] = useState(saved?.rate_choice === "custom" ? saved.rate ?? "" : "");
  const [showDate, setShowDate] = useState(!!saved?.date);
  const [date, setDate] = useState(saved?.date ?? "");
  // A restored "own rate" choice must survive the first rate load.
  const keepPick = useRef(saved?.rate_choice === "custom");
  const prevFrom = useRef(saved?.from_country ?? DEFAULT_FROM);

  const [rates, setRates] = useState<VatRatesResponse | null>(null);
  const [ratesError, setRatesError] = useState<string | null>(null);
  const [ratesLoading, setRatesLoading] = useState(false);
  const [ratesAttempt, setRatesAttempt] = useState(0);

  const [result, setResult] = useState<VatCalculateResponse | null>(null);
  const [resultKey, setResultKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [touched, setTouched] = useState(false);

  const effectiveDate = showDate ? date : "";

  // Load the official rates whenever the country or date changes.
  useEffect(() => {
    const controller = new AbortController();
    setRatesLoading(true);
    setRatesError(null);
    api
      .vatRates(code, effectiveDate || undefined, controller.signal)
      .then((r) => {
        setRates(r);
        setCurrency((cur) => (r.currencies.some((c) => c.code === cur) ? cur : ""));
        // A verified country starts on its standard rate; others need a typed rate.
        const keep = keepPick.current;
        keepPick.current = false;
        setPick((p) => {
          if (r.status !== "verified") return "custom";
          if (keep) return p;
          if (p.startsWith("other:") && !r.options.some((o) => o.kind === "other" && `other:${o.rate}` === p)) {
            return "standard";
          }
          return p === "custom" && r.status === "verified" ? "standard" : p;
        });
        setRatesLoading(false);
      })
      .catch((err: unknown) => {
        if (isCancelled(err)) return;
        setRates(null);
        setRatesError((err as Error).message);
        setRatesLoading(false);
      });
    return () => controller.abort();
  }, [code, effectiveDate, ratesAttempt]);

  const fromCountry = list.find((c) => c.code === fromCode);
  const toCountry = list.find((c) => c.code === code);
  const crossBorder = fromCode !== code;
  // The amount is typed in the source country's currency by default (the one with an exchange rate).
  const originDefault = fromCountry?.rate_currency ?? fromCountry?.currencies[0]?.code ?? "";
  const amountCurrencies = [
    ...new Set([...(fromCountry?.currencies ?? []), ...(toCountry?.currencies ?? [])].map((c) => c.code)),
  ];
  const effectiveAmountCurrency = amountCurrencies.includes(amountCurrency) ? amountCurrency : originDefault;
  useEffect(() => {
    if (prevFrom.current === fromCode) return; // first render: keep a restored currency
    prevFrom.current = fromCode;
    setAmountCurrency("");
  }, [fromCode]);

  const amount = normalizeAmountInput(amountInput);
  const customRate = pick === "custom" ? parseRate(customInput) : undefined;
  const amountError =
    amountInput.trim() === ""
      ? "Enter an amount."
      : amount === null
        ? "Enter a positive number with up to 8 decimal places (e.g. 1250.50)."
        : null;
  const customError =
    pick !== "custom" ? null : customRate === undefined ? "Type the rate to use." : customRate === null
      ? "Enter a number between 0 and 100 (up to 4 decimals)."
      : null;

  const choice: RateChoice = pick === "standard" ? "standard" : pick === "custom" ? "custom" : "other";
  const pickedRate = pick.startsWith("other:") ? pick.slice(6) : customRate ?? undefined;
  const requestKey = `${fromCode}|${code}|${mode}|${amount}|${effectiveAmountCurrency}|${currency}|${pick}|${customRate ?? ""}|${effectiveDate}`;
  const outdated = result !== null && resultKey !== requestKey;

  async function handleSubmit(e?: FormEvent) {
    e?.preventDefault();
    setTouched(true);
    if (amountError || customError || !amount || !rates) return;
    setLoading(true);
    setError(null);
    try {
      const req: VatCalculateRequest = {
        from_country: fromCode,
        to_country: code,
        amount_currency: effectiveAmountCurrency || undefined,
        amount,
        mode,
        rate_choice: choice,
        rate: choice === "standard" ? undefined : pickedRate,
        currency: currency || undefined,
        date: effectiveDate || undefined,
      };
      const r = await api.vatCalculate(req);
      setResult(r);
      recordTax(req, r);
      setResultKey(requestKey);
    } catch (err) {
      setError((err as Error).message);
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  const ready = !!countries.data;
  const verified = rates?.status === "verified";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">VAT / GST calculator</h1>
        <p className="mt-1 max-w-2xl text-slate-600">
          Add tax to a price, or take the tax out of a price that already includes it. Rates come only from official
          sources, and every step of the calculation is shown.
        </p>
      </div>

      {countries.error && (
        <ErrorAlert title="Could not load countries" message={countries.error} onRetry={countries.retry} />
      )}

      <div className="grid gap-6 lg:grid-cols-5">
        <section aria-labelledby="tax-heading" className="card p-5 sm:p-6 lg:col-span-3">
          <h2 id="tax-heading" className="flex items-center gap-2 font-semibold text-slate-900">
            <Calculator className="size-4 text-blue-700" aria-hidden />
            Calculate tax
          </h2>

          <form className="mt-5 space-y-5" onSubmit={handleSubmit} noValidate>
            {restored && !result && <RestoredNote at={restored.at} action="Calculate" />}
            <div className="grid items-end gap-3 sm:grid-cols-[1fr_auto_1fr]">
              <CountrySelect
                label="Source country (seller / from)"
                value={fromCode}
                countries={list}
                onChange={setFromCode}
                disabled={!ready}
                allowWithoutRate
              />
              <button
                type="button"
                onClick={() => {
                  setFromCode(code);
                  setCode(fromCode);
                }}
                disabled={!ready}
                aria-label="Swap source and destination"
                title="Swap source and destination"
                className="mx-auto mb-1 grid size-12 place-items-center rounded-full border border-slate-300 bg-white text-blue-700 transition-colors hover:border-blue-600 hover:bg-blue-50 disabled:opacity-50"
              >
                <ArrowUpDown className="size-5 sm:hidden" aria-hidden />
                <ArrowLeftRight className="hidden size-5 sm:block" aria-hidden />
              </button>
              <CountrySelect
                label="Destination country (buyer / to)"
                value={code}
                countries={list}
                onChange={setCode}
                disabled={!ready}
                allowWithoutRate
              />
            </div>

            {toCountry && fromCountry && (
              <p className="flex items-start gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm text-slate-700">
                <Info className="mt-0.5 size-4 shrink-0 text-blue-700" aria-hidden />
                <span>
                  {crossBorder ? (
                    <>
                      Cross-border sale from <strong>{fromCountry.name}</strong> to <strong>{toCountry.name}</strong>:{" "}
                      {toCountry.name}'s tax is applied (destination principle). {fromCountry.name}'s tax is not added.
                    </>
                  ) : (
                    <>
                      Domestic sale in <strong>{toCountry.name}</strong>: {toCountry.name}'s tax is applied.
                    </>
                  )}
                </span>
              </p>
            )}

            {/* Direction */}
            <fieldset>
              <legend className="field-label">The amount is</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {(
                  [
                    ["add", "Without tax", "Add tax to it (net → gross)"],
                    ["remove", "Including tax", "Take the tax out (gross → net)"],
                  ] as const
                ).map(([value, title, hint]) => (
                  <label
                    key={value}
                    className={`cursor-pointer rounded-xl border px-3 py-2.5 text-sm transition-colors ${
                      mode === value ? "border-blue-600 bg-blue-50 ring-1 ring-blue-600" : "border-slate-300 hover:border-slate-400"
                    }`}
                  >
                    <input
                      type="radio"
                      name="mode"
                      value={value}
                      checked={mode === value}
                      onChange={() => setMode(value)}
                      className="sr-only"
                    />
                    <span className="block font-medium text-slate-900">{title}</span>
                    <span className="block text-xs text-slate-600">{hint}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            {/* Amount + currency */}
            <div className="grid gap-3 sm:grid-cols-[1fr_10rem]">
              <div>
                <label htmlFor={amountId} className="field-label">
                  {mode === "add" ? "Price without tax" : "Price including tax"}
                </label>
                <input
                  id={amountId}
                  className={`input h-14 text-xl tabular-nums ${
                    touched && amountError ? "border-red-400 focus:border-red-500 focus:ring-red-500/20" : ""
                  }`}
                  inputMode="decimal"
                  autoComplete="off"
                  autoFocus
                  value={amountInput}
                  onChange={(e) => setAmountInput(e.target.value)}
                  aria-invalid={!!(touched && amountError)}
                  aria-describedby={`${amountId}-hint`}
                  placeholder="e.g. 100"
                />
                <p id={`${amountId}-hint`} className={`mt-1 text-xs ${touched && amountError ? "text-red-700" : "text-slate-500"}`}>
                  {(touched && amountError) || "Positive number, up to 8 decimal places. Commas are allowed."}
                </p>
              </div>
              <div>
                <label htmlFor={currencyId} className="field-label">
                  Currency
                </label>
                <select
                  id={currencyId}
                  className="input h-14"
                  value={effectiveAmountCurrency}
                  onChange={(e) => setAmountCurrency(e.target.value)}
                  disabled={amountCurrencies.length < 2}
                >
                  {amountCurrencies.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {rates && rates.currencies.length > 1 && (
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <label htmlFor={`${currencyId}-tax`} className="text-slate-700">
                  Calculate {rates.country.name}'s tax in
                </label>
                <select
                  id={`${currencyId}-tax`}
                  className="input h-10 w-auto py-0"
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                >
                  <option value="">automatic</option>
                  {rates.currencies.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.code}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Rate */}
            <fieldset>
              <legend className="field-label">Tax rate</legend>
              {ratesLoading && !rates ? (
                <p className="flex items-center gap-2 text-sm text-slate-500">
                  <Loader2 className="size-4 animate-spin" aria-hidden /> Loading official rates…
                </p>
              ) : ratesError ? (
                <ErrorAlert title="Could not load the rates" message={ratesError} onRetry={() => setRatesAttempt((n) => n + 1)} />
              ) : rates ? (
                <div className={`space-y-2 ${ratesLoading ? "opacity-60" : ""}`}>
                  {!verified && (
                    <p className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-900">
                      <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
                      <span>{rates.reason}</span>
                    </p>
                  )}
                  {rates.options.map((o) => {
                    const value: Pick = o.kind === "standard" ? "standard" : `other:${o.rate}`;
                    return (
                      <RateRadio
                        key={value}
                        checked={pick === value}
                        onChange={() => setPick(value)}
                        rate={o.rate}
                        title={o.kind === "standard" ? `Standard rate` : o.label}
                        badge={o.kind === "standard" ? "official" : "official · depends on the product"}
                      />
                    );
                  })}
                  <label
                    className={`flex flex-wrap items-center gap-3 rounded-xl border px-3 py-2.5 text-sm ${
                      pick === "custom" ? "border-amber-500 bg-amber-50 ring-1 ring-amber-500" : "border-slate-300"
                    }`}
                  >
                    <input type="radio" name="rate" checked={pick === "custom"} onChange={() => setPick("custom")} />
                    <span className="font-medium text-slate-900">My own rate</span>
                    <span className="text-xs text-slate-600">(not verified)</span>
                    <span className="flex items-center gap-1">
                      <input
                        id={customId}
                        aria-label="Your own rate in percent"
                        className={`input h-10 w-24 bg-white tabular-nums ${touched && customError ? "border-red-400" : ""}`}
                        inputMode="decimal"
                        autoComplete="off"
                        placeholder="e.g. 18"
                        value={customInput}
                        onFocus={() => setPick("custom")}
                        onChange={(e) => setCustomInput(e.target.value)}
                      />
                      %
                    </span>
                    {touched && customError && <span className="w-full text-xs text-red-700">{customError}</span>}
                  </label>
                </div>
              ) : null}
            </fieldset>

            {/* Optional date */}
            <div>
              {!showDate ? (
                <button
                  type="button"
                  onClick={() => setShowDate(true)}
                  className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-700 hover:underline"
                >
                  <CalendarDays className="size-4" aria-hidden />
                  Use the rate of a past date
                </button>
              ) : (
                <div className="flex flex-wrap items-end gap-3">
                  <div className="w-full sm:w-56">
                    <label htmlFor={dateId} className="field-label">
                      Date
                    </label>
                    <input id={dateId} type="date" className="input" max={todayIso()} value={date} onChange={(e) => setDate(e.target.value)} />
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

            <button
              type="submit"
              disabled={!ready || loading || !rates}
              className="flex h-14 w-full items-center justify-center gap-2 rounded-xl bg-blue-700 text-base font-semibold text-white shadow-sm transition-colors hover:bg-blue-800 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:bg-slate-400"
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
                <VatResult data={result} stale={outdated || loading} />
              </>
            ) : (
              <div className="flex h-32 items-center justify-center rounded-xl border border-dashed border-slate-300 px-4 text-center text-sm text-slate-500">
                Your result will appear here after you press Calculate.
              </div>
            )}
          </div>
        </section>

        <div className="space-y-6 lg:col-span-2">
          {rates && <RatesCard rates={rates} countryName={toCountry?.name ?? rates.country.name} />}

          <section className="card p-5 text-sm text-slate-600">
            <h2 className="font-semibold text-slate-900">How it is calculated</h2>
            <dl className="mt-2 space-y-2">
              <div>
                <dt className="font-medium text-slate-800">Add tax (price without tax N)</dt>
                <dd className="font-mono text-xs">T = N × v / 100, G = N + T</dd>
              </div>
              <div>
                <dt className="font-medium text-slate-800">Remove tax (price with tax G)</dt>
                <dd className="font-mono text-xs">T = G × v / (100 + v), N = G − T</dd>
              </div>
            </dl>
            <p className="mt-2">
              v is the rate in percent. The tax T is rounded once to the currency's smallest unit (half up), so N + T =
              G exactly. The exact unrounded value is shown too.
            </p>
            <p className="mt-2">
              Which rate applies (standard, reduced, zero) depends on the product. GlobeTax lists the rates the official
              source states; you choose the one for your product. See the{" "}
              <Link to="/countries" className="font-medium text-blue-700 hover:underline">
                Countries
              </Link>{" "}
              page for every source.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}

function RateRadio(props: { checked: boolean; onChange: () => void; rate: string; title: string; badge: string }) {
  return (
    <label
      className={`flex cursor-pointer items-center gap-3 rounded-xl border px-3 py-2.5 text-sm transition-colors ${
        props.checked ? "border-blue-600 bg-blue-50 ring-1 ring-blue-600" : "border-slate-300 hover:border-slate-400"
      }`}
    >
      <input type="radio" name="rate" checked={props.checked} onChange={props.onChange} />
      <span className="w-16 font-mono text-base font-semibold text-slate-900 tabular-nums">{trimZeros(props.rate)}%</span>
      <span className="flex-1 text-slate-800">{props.title}</span>
      <span className="hidden items-center gap-1 text-xs text-teal-800 sm:flex">
        <BadgeCheck className="size-3.5" aria-hidden />
        {props.badge}
      </span>
    </label>
  );
}

function RatesCard({ rates, countryName }: { rates: VatRatesResponse; countryName: string }) {
  return (
    <section className="card p-5 text-sm" aria-labelledby="rates-heading">
      <h2 id="rates-heading" className="font-semibold text-slate-900">
        Official rates: {countryName}
      </h2>
      {rates.status === "verified" ? (
        <>
          <p className="mt-2 flex items-center gap-1.5 text-teal-800">
            <BadgeCheck className="size-4" aria-hidden />
            {rates.tax_name} {trimZeros(rates.standard_rate ?? "")}% standard rate, verified
          </p>
          {rates.options.length > 1 && (
            <p className="mt-1 text-slate-600">
              Other official rates:{" "}
              {rates.options
                .filter((o) => o.kind === "other")
                .map((o) => `${trimZeros(o.rate)}%`)
                .join(", ")}
            </p>
          )}
        </>
      ) : rates.status === "no_national_tax" ? (
        <p className="mt-2 text-slate-700">No national VAT/GST, according to the official source.</p>
      ) : (
        <p className="mt-2 text-amber-800">No verified rate yet. GlobeTax does not estimate one.</p>
      )}

      {rates.note && <p className="mt-2 text-slate-600">{rates.note}</p>}
      {rates.special_regimes.length > 0 && (
        <p className="mt-2 text-slate-600">Special regimes (not applied): {rates.special_regimes.join("; ")}</p>
      )}
      {rates.coverage === "partial" && (
        <p className="mt-2 flex items-start gap-1.5 text-amber-800">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
          Partial: other taxes or product-dependent rates may also apply.
        </p>
      )}
      {rates.stale && (
        <p className="mt-2 text-amber-800">This rule is due to be re-checked against its source.</p>
      )}

      {rates.source && (
        <dl className="mt-3 space-y-1 border-t border-slate-200 pt-3 text-xs text-slate-600">
          <div>
            <dt className="inline font-medium text-slate-800">Source: </dt>
            <dd className="inline">
              <a href={rates.source.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-blue-700 hover:underline">
                {rates.source.name}
                <ExternalLink className="size-3" aria-hidden />
              </a>
              {rates.source_type === "live_api" ? " (live)" : ""}
            </dd>
          </div>
          <div>
            <dt className="inline font-medium text-slate-800">Rates for: </dt>
            <dd className="inline">{formatCalendarDate(rates.on_date)}</dd>
          </div>
          {rates.effective_from && (
            <div>
              <dt className="inline font-medium text-slate-800">In force since: </dt>
              <dd className="inline">{formatCalendarDate(rates.effective_from)}</dd>
            </div>
          )}
          {rates.valid_until && (
            <div>
              <dt className="inline font-medium text-slate-800">Confirmed until: </dt>
              <dd className="inline">{formatCalendarDate(rates.valid_until)}</dd>
            </div>
          )}
          {rates.verified_on && (
            <div>
              <dt className="inline font-medium text-slate-800">Checked by GlobeTax: </dt>
              <dd className="inline">{formatCalendarDate(rates.verified_on)}</dd>
            </div>
          )}
          {rates.rate_record_date && (
            <div>
              <dt className="inline font-medium text-slate-800">EU record date: </dt>
              <dd className="inline">{formatCalendarDate(rates.rate_record_date)}</dd>
            </div>
          )}
        </dl>
      )}
    </section>
  );
}

function VatResult({ data, stale }: { data: VatCalculateResponse; stale: boolean }) {
  const cur = data.currency;
  const rows: { label: string; value: string; exact?: string; strong: boolean }[] = [
    { label: "Price without tax (N)", value: data.net, exact: data.net_unrounded ?? undefined, strong: data.mode === "remove" },
    {
      label: `${data.tax_name} ${trimZeros(data.rate)}% (T)`,
      value: data.tax,
      exact: data.tax_unrounded,
      strong: true,
    },
    { label: "Price with tax (G)", value: data.gross, strong: data.mode === "add" },
  ];

  return (
    <div className={`space-y-4 transition-opacity ${stale ? "opacity-60" : ""}`} aria-live="polite">
      <div className="flex flex-wrap items-center gap-2 text-sm text-slate-700">
        <Flag code={data.from_country.code} className="h-4 w-6" />
        <span className="font-medium text-slate-900">{data.from_country.name}</span>
        <ArrowRight className="size-4 text-slate-400" aria-hidden />
        <Flag code={data.to_country.code} className="h-4 w-6" />
        <span className="font-medium text-slate-900">{data.to_country.name}</span>
        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">
          {data.cross_border ? "cross-border" : "domestic"}
        </span>
      </div>

      {data.conversion && (
        <p className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-700">
          {formatDecimal(trimZeros(data.amount))} {data.amount_currency} converted to{" "}
          <strong className="tabular-nums">
            {formatDecimal(data.conversion.converted_amount)} {data.currency}
          </strong>{" "}
          at {trimZeros(data.conversion.rate)} (
          {data.conversion.rate_kind === "central_bank_reference" ? "official ECB rate" : "market rate"}
          {data.conversion.rate_date ? `, ${formatCalendarDate(data.conversion.rate_date)}` : ""},{" "}
          <a href={data.conversion.source.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
            {data.conversion.source.name}
          </a>
          ).
        </p>
      )}

      {data.notes.map((n) => (
        <p key={n} className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
          {n}
        </p>
      ))}

      {data.cross_border && (
        <div
          className={`rounded-xl border px-3 py-2.5 text-sm ${
            data.origin.status === "export_zero_rated"
              ? "border-teal-200 bg-teal-50 text-teal-900"
              : "border-slate-200 bg-slate-50 text-slate-700"
          }`}
        >
          <p className="font-medium">Source country: {data.from_country.name}</p>
          <p className="mt-0.5">{data.origin.summary}</p>
          {data.origin.rates?.source && (
            <a
              href={data.origin.rates.source.url}
              target="_blank"
              rel="noreferrer"
              className="mt-1 inline-flex items-center gap-1 text-xs text-blue-700 hover:underline"
            >
              {data.origin.rates.source.name}
              <ExternalLink className="size-3" aria-hidden />
            </a>
          )}
        </div>
      )}

      <div
        className={`rounded-xl border p-4 ${
          data.status === "verified" ? "border-teal-200 bg-teal-50/40" : "border-amber-200 bg-amber-50/60"
        }`}
      >
        <p className={`flex items-center gap-1.5 text-xs font-medium ${data.status === "verified" ? "text-teal-800" : "text-amber-800"}`}>
          {data.status === "verified" ? (
            <>
              <BadgeCheck className="size-3.5" aria-hidden /> Official rate: {data.rate_label}
            </>
          ) : (
            <>
              <TriangleAlert className="size-3.5" aria-hidden /> Your own rate, not verified
            </>
          )}
        </p>
        <dl className="mt-3 divide-y divide-slate-200">
          {rows.map((r) => (
            <div key={r.label} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2">
              <dt className="text-sm text-slate-700">{r.label}</dt>
              <dd className="text-right">
                <span className={`tabular-nums ${r.strong ? "text-xl font-semibold text-slate-900" : "text-base text-slate-800"}`}>
                  {formatDecimal(r.value)} {cur}
                </span>
                {r.exact && trimZeros(r.exact) !== trimZeros(r.value) && (
                  <span className="block font-mono text-xs text-slate-500">exact: {formatDecimal(trimZeros(r.exact))}</span>
                )}
              </dd>
            </div>
          ))}
        </dl>
      </div>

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

      <div className="text-xs text-slate-500">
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
