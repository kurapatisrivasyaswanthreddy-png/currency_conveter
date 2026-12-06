import { ArrowLeftRight, ArrowUpDown, BadgeCheck, BookOpen, CalendarDays, Info, Loader2 } from "lucide-react";
import { useEffect, useId, useState, type FormEvent } from "react";

import { CountrySelect } from "../components/CountrySelect";
import { ErrorAlert } from "../components/ErrorAlert";
import { LatestRates } from "../features/converter/LatestRates";
import { TotalResult } from "../features/converter/TotalResult";
import { useCountries } from "../hooks/useCountries";
import { api, type TotalCostResponse } from "../lib/api";
import { normalizeAmountInput, todayIso } from "../lib/format";

const EARLIEST_DATE = "1999-01-04"; // start of the ECB reference-rate series
const DEFAULT_FROM = "US";
const DEFAULT_TO = "DE";

/** "18" or "18.5" -> same string; "" -> undefined; anything else -> null (invalid). */
function parseRate(raw: string): string | undefined | null {
  const v = raw.trim().replace("%", "");
  if (v === "") return undefined;
  if (!/^\d{1,3}(\.\d{1,4})?$/.test(v) || Number(v) > 100) return null;
  return v;
}

export function ConverterPage() {
  const amountId = useId();
  const dateId = useId();
  const rateId = useId();
  const countries = useCountries();
  const list = countries.data?.countries ?? [];
  const available = list.filter((c) => c.rate_available);

  const [fromCode, setFromCode] = useState(DEFAULT_FROM);
  const [toCode, setToCode] = useState(DEFAULT_TO);
  const [amountInput, setAmountInput] = useState("");
  const [showDate, setShowDate] = useState(false);
  const [date, setDate] = useState("");
  const [rateInput, setRateInput] = useState("");

  const [view, setView] = useState<TotalCostResponse | null>(null);
  const [lastRequestKey, setLastRequestKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);
  const [loading, setLoading] = useState(false);

  // If a default country is not available, fall back to the first available ones.
  useEffect(() => {
    if (available.length < 2) return;
    const ok = (code: string) => available.some((c) => c.code === code);
    if (!ok(fromCode)) setFromCode(available[0].code);
    if (!ok(toCode)) setToCode(available[1].code);
  }, [countries.data]); // only re-check when a new country list arrives

  const fromCountry = list.find((c) => c.code === fromCode);
  const toCountry = list.find((c) => c.code === toCode);
  const amount = normalizeAmountInput(amountInput);
  const effectiveDate = showDate ? date : "";
  const taxSource = toCountry?.tax_source ?? null;
  const verifiedTax = taxSource === "eu_tedb" || taxSource === "official_rule";
  const manualRate = verifiedTax ? undefined : parseRate(rateInput);
  const rateInvalid = manualRate === null;
  const requestKey = `${fromCode}|${toCode}|${amount}|${effectiveDate}|${manualRate ?? ""}`;

  const amountError =
    amountInput.trim() === ""
      ? "Enter an amount."
      : amount === null
        ? "Enter a positive number with up to 8 decimal places (e.g. 1250.50)."
        : null;

  async function handleConvert(e?: FormEvent) {
    e?.preventDefault();
    setTouched(true);
    // The To country may lack an exchange rate: its tax is then applied without converting.
    if (amountError || rateInvalid || !fromCountry?.rate_currency || !toCountry || !amount) return;

    setLoading(true);
    setError(null);
    try {
      const result = await api.totalCost({
        amount,
        from_country: fromCountry.code,
        to_country: toCountry.code,
        date: effectiveDate || undefined,
        manual_tax_rate: manualRate ?? undefined,
      });
      setView(result);
      setLastRequestKey(requestKey);
    } catch (err) {
      setError((err as Error).message);
      setView(null);
    } finally {
      setLoading(false);
    }
  }

  const swap = () => {
    setFromCode(toCode);
    setToCode(fromCode);
  };

  const ready = !!countries.data;
  const outdated = view !== null && lastRequestKey !== requestKey;
  const showAmountError = touched && amountError;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Currency converter</h1>
        <p className="mt-1 max-w-2xl text-slate-600">
          Enter an amount, choose the two countries and press <strong>Convert</strong>. You get{" "}
          <strong>converted amount + tax = total</strong>, with the source, date and calculation of every number.
        </p>
      </div>

      {countries.error && (
        <ErrorAlert title="Could not load countries" message={countries.error} onRetry={countries.retry} />
      )}

      <div className="grid gap-6 lg:grid-cols-5">
        <section aria-labelledby="converter-heading" className="card p-5 sm:p-6 lg:col-span-3">
          <h2 id="converter-heading" className="flex items-center gap-2 font-semibold text-slate-900">
            <ArrowLeftRight className="size-4 text-blue-700" aria-hidden />
            Convert
          </h2>

          <form className="mt-5 space-y-5" onSubmit={handleConvert} noValidate>
            {/* 1. Amount */}
            <div>
              <label htmlFor={amountId} className="field-label">
                Amount
                {fromCountry?.rate_currency && (
                  <span className="font-normal text-slate-500"> (in {fromCountry.rate_currency})</span>
                )}
              </label>
              <input
                id={amountId}
                className={`input h-14 text-xl tabular-nums ${
                  showAmountError ? "border-red-400 focus:border-red-500 focus:ring-red-500/20" : ""
                }`}
                inputMode="decimal"
                autoComplete="off"
                autoFocus
                value={amountInput}
                onChange={(e) => setAmountInput(e.target.value)}
                aria-invalid={!!showAmountError}
                aria-describedby={`${amountId}-hint`}
                placeholder="e.g. 1000"
              />
              <p id={`${amountId}-hint`} className={`mt-1 text-xs ${showAmountError ? "text-red-700" : "text-slate-500"}`}>
                {showAmountError || "Positive number, up to 8 decimal places. Commas are allowed."}
              </p>
            </div>

            {/* 2. Countries */}
            <div className="grid items-end gap-3 sm:grid-cols-[1fr_auto_1fr]">
              <CountrySelect label="From country" value={fromCode} countries={list} onChange={setFromCode} disabled={!ready} />
              <button
                type="button"
                onClick={swap}
                disabled={!ready}
                aria-label="Swap countries"
                title="Swap countries"
                className="mx-auto mb-1 grid size-12 place-items-center rounded-full border border-slate-300 bg-white text-blue-700 transition-colors hover:border-blue-600 hover:bg-blue-50 disabled:opacity-50"
              >
                <ArrowUpDown className="size-5 sm:hidden" aria-hidden />
                <ArrowLeftRight className="hidden size-5 sm:block" aria-hidden />
              </button>
              <CountrySelect
                label="To country"
                value={toCode}
                countries={list}
                onChange={setToCode}
                disabled={!ready}
                allowWithoutRate
              />
            </div>

            {toCountry && !toCountry.rate_available && (
              <p className="flex items-start gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm text-slate-700">
                <Info className="mt-0.5 size-4 shrink-0 text-blue-700" aria-hidden />
                <span>
                  No exchange-rate source has a rate for {toCountry.currencies.map((c) => c.code).join("/")}. The
                  amount will not be converted; {toCountry.name}'s tax will be applied to the amount in{" "}
                  {fromCountry?.rate_currency ?? "the original currency"}.
                </span>
              </p>
            )}

            {/* Tax: verified source, or an optional user-entered rate */}
            {toCountry &&
              (verifiedTax ? (
                <p className="flex items-start gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2.5 text-sm text-teal-900">
                  <BadgeCheck className="mt-0.5 size-4 shrink-0" aria-hidden />
                  <span>
                    {taxSource === "eu_tedb"
                      ? `${toCountry.name}'s VAT rate will be fetched live from the European Commission (official source).`
                      : `${toCountry.name}'s national tax rate will be applied automatically, from an official government publication.`}
                  </span>
                </p>
              ) : taxSource === "reference" ? (
                <div className="rounded-xl border border-sky-200 bg-sky-50 p-3">
                  <p className="flex items-start gap-2 text-sm text-sky-900">
                    <BookOpen className="mt-0.5 size-4 shrink-0" aria-hidden />
                    <span>
                      {toCountry.name}'s standard tax rate will be applied from <strong>PwC Worldwide Tax Summaries</strong>{" "}
                      (a professional reference, not a government source).
                    </span>
                  </p>
                  <label htmlFor={rateId} className="mt-2 block text-xs font-medium text-sky-900">
                    Use a different rate instead <span className="font-normal">(optional, %)</span>
                  </label>
                  <input
                    id={rateId}
                    className={`input mt-1 h-10 w-36 bg-white tabular-nums ${rateInvalid ? "border-red-400" : ""}`}
                    inputMode="decimal"
                    autoComplete="off"
                    placeholder="leave empty"
                    value={rateInput}
                    onChange={(e) => setRateInput(e.target.value)}
                    aria-invalid={rateInvalid}
                  />
                  {rateInvalid && touched && (
                    <p className="mt-1 text-xs text-red-700">Enter a number between 0 and 100 (up to 4 decimals).</p>
                  )}
                </div>
              ) : (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3">
                  <label htmlFor={rateId} className="block text-sm font-medium text-amber-900">
                    {taxSource === "no_national_tax" ? "Sales-tax rate" : "Tax rate"} for {toCountry.name}{" "}
                    <span className="font-normal">(optional, %)</span>
                  </label>
                  <p className="mt-0.5 text-xs text-amber-800">
                    {taxSource === "no_national_tax"
                      ? toCountry.code === "US"
                        ? "The United States has no national VAT or sales tax; states and cities set their own sales tax. "
                        : `${toCountry.name} has no national VAT or GST. Local or special taxes may still apply. `
                      : `GlobeTax has no tax-rate source for ${toCountry.name} yet. `}
                    If you know the rate, enter it. It will be marked as your own, unverified rate.
                  </p>
                  <input
                    id={rateId}
                    className={`input mt-2 h-11 w-36 bg-white tabular-nums ${rateInvalid ? "border-red-400" : ""}`}
                    inputMode="decimal"
                    autoComplete="off"
                    placeholder="e.g. 18"
                    value={rateInput}
                    onChange={(e) => setRateInput(e.target.value)}
                    aria-invalid={rateInvalid}
                  />
                  {rateInvalid && touched && (
                    <p className="mt-1 text-xs text-red-700">Enter a number between 0 and 100 (up to 4 decimals).</p>
                  )}
                </div>
              ))}

            {/* Optional historical date */}
            <div>
              {!showDate ? (
                <button
                  type="button"
                  onClick={() => setShowDate(true)}
                  className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-700 hover:underline"
                >
                  <CalendarDays className="size-4" aria-hidden />
                  Use a past date instead of the latest rate
                </button>
              ) : (
                <div className="flex flex-wrap items-end gap-3">
                  <div className="w-full sm:w-56">
                    <label htmlFor={dateId} className="field-label">
                      Rate date
                    </label>
                    <input
                      id={dateId}
                      type="date"
                      className="input"
                      min={EARLIEST_DATE}
                      max={todayIso()}
                      value={date}
                      onChange={(e) => setDate(e.target.value)}
                    />
                  </div>
                  <button
                    type="button"
                    className="btn-secondary h-12"
                    onClick={() => {
                      setShowDate(false);
                      setDate("");
                    }}
                  >
                    Use latest rate
                  </button>
                </div>
              )}
            </div>

            {/* 3. Convert */}
            <button
              type="submit"
              disabled={!ready || loading}
              className="flex h-14 w-full items-center justify-center gap-2 rounded-xl bg-blue-700 text-base font-semibold text-white shadow-sm transition-colors hover:bg-blue-800 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:bg-slate-400"
            >
              {loading ? (
                <>
                  <Loader2 className="size-5 animate-spin" aria-hidden /> Converting…
                </>
              ) : (
                <>Convert</>
              )}
            </button>
          </form>

          <div className="mt-6">
            {error ? (
              <ErrorAlert title="Conversion failed" message={error} onRetry={() => handleConvert()} />
            ) : view ? (
              <>
                {outdated && (
                  <p className="mb-3 rounded-lg bg-blue-50 px-3 py-2 text-sm text-blue-900">
                    You changed the inputs. Press <strong>Convert</strong> to update the result.
                  </p>
                )}
                <TotalResult data={view} stale={outdated || loading} />
              </>
            ) : (
              <div className="flex h-32 items-center justify-center rounded-xl border border-dashed border-slate-300 px-4 text-center text-sm text-slate-500">
                {countries.loading ? (
                  <span className="flex items-center gap-2">
                    <Loader2 className="size-4 animate-spin" aria-hidden /> Loading countries…
                  </span>
                ) : countries.error ? (
                  "Conversion is unavailable until the country list loads."
                ) : (
                  "Your result will appear here after you press Convert."
                )}
              </div>
            )}
          </div>
        </section>

        <div className="space-y-6 lg:col-span-2">
          {ready && fromCountry?.rate_currency && (
            <LatestRates base={fromCountry.rate_currency} baseCountry={fromCountry.name} />
          )}

          <section className="card p-5 text-sm text-slate-600">
            <h2 className="font-semibold text-slate-900">About this data</h2>
            <ul className="mt-2 list-disc space-y-1.5 pl-5">
              <li>Exchange rates are reference rates, published once per working day at about 16:00 CET.</li>
              <li>On weekends and holidays, the previous working day's rate applies.</li>
              <li>Banks and card providers usually add a margin and fees. Those will be covered in a later phase.</li>
              {countries.data && (
                <li>
                  {countries.data.available_count} of {countries.data.count} countries can be converted today:
                  European Central Bank reference rates first; for {countries.data.market_rate_count} countries whose
                  currency the ECB does not publish, daily market rates (currency-api), labelled in the result. For
                  countries marked “no rate”, the tax is applied without converting.
                </li>
              )}
              <li>Country currencies follow ISO 4217 (SIX Group).</li>
              {countries.data && (
                <li>
                  Destination tax is verified for {countries.data.tax_verified_count} countries: the 27 EU countries
                  live from the European Commission's TEDB, and the others from official government publications
                  (each result shows its source link and check date). Another {countries.data.tax_reference_count}{" "}
                  countries use standard rates from PwC Worldwide Tax Summaries, shown as “reference” (not
                  government-verified). Other countries: no tax unless you enter a rate yourself.
                </li>
              )}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
