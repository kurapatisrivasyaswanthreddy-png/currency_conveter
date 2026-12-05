import { ArrowLeftRight, ArrowUpDown, Loader2, RefreshCw } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { CurrencySelect } from "../components/CurrencySelect";
import { ErrorAlert } from "../components/ErrorAlert";
import { ConversionResult } from "../features/converter/ConversionResult";
import { LatestRates } from "../features/converter/LatestRates";
import { useCurrencies } from "../hooks/useCurrencies";
import { useDebouncedValue } from "../hooks/useDebouncedValue";
import { api, isCancelled, type ConversionResponse } from "../lib/api";
import { normalizeAmountInput, todayIso } from "../lib/format";

const EARLIEST_DATE = "1999-01-04"; // start of the ECB reference-rate series

export function ConverterPage() {
  const amountId = useId();
  const dateId = useId();
  const currencies = useCurrencies();

  const [from, setFrom] = useState("USD");
  const [to, setTo] = useState("EUR");
  const [amountInput, setAmountInput] = useState("100");
  const [date, setDate] = useState(""); // "" means latest
  const [refreshToken, setRefreshToken] = useState(0);

  const [result, setResult] = useState<ConversionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const amount = normalizeAmountInput(amountInput);
  const debouncedAmount = useDebouncedValue(amount, 350);
  const amountInvalid = amountInput.trim() !== "" && amount === null;

  // If the defaults are not supported by the provider, fall back to the first currencies.
  const list = currencies.data?.currencies ?? [];
  useEffect(() => {
    if (list.length < 2) return;
    const codes = list.map((c) => c.code);
    if (!codes.includes(from)) setFrom(codes[0]);
    if (!codes.includes(to)) setTo(codes.find((c) => c !== from) ?? codes[1]);
  }, [currencies.data]); // only re-check when a new currency list arrives

  // Convert whenever an input changes (amount is debounced while typing).
  useEffect(() => {
    if (!currencies.data || !debouncedAmount || !from || !to) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    api
      .convert(from, to, debouncedAmount, date || undefined, controller.signal)
      .then((res) => {
        setResult(res);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (isCancelled(err)) return;
        setError((err as Error).message);
        setLoading(false);
      });
    return () => controller.abort();
  }, [currencies.data, from, to, debouncedAmount, date, refreshToken]);

  const swap = () => {
    setFrom(to);
    setTo(from);
  };

  const ready = !!currencies.data;
  const resultMatchesInputs =
    result && result.from_currency === from && result.to_currency === to && amount !== null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Currency converter</h1>
        <p className="mt-1 max-w-2xl text-slate-600">
          Convert between currencies using published reference rates, with the date, source and full
          calculation shown for every result.
        </p>
      </div>

      {currencies.error && (
        <ErrorAlert title="Could not load currencies" message={currencies.error} onRetry={currencies.retry} />
      )}

      <div className="grid gap-6 lg:grid-cols-5">
        <section aria-labelledby="converter-heading" className="card p-5 sm:p-6 lg:col-span-3">
          <div className="flex items-center justify-between gap-3">
            <h2 id="converter-heading" className="flex items-center gap-2 font-semibold text-slate-900">
              <ArrowLeftRight className="size-4 text-blue-700" aria-hidden />
              Convert
            </h2>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => setRefreshToken((n) => n + 1)}
              disabled={!ready || loading}
              aria-label="Refresh exchange rates"
            >
              <RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} aria-hidden />
              <span className="hidden sm:inline">Refresh</span>
            </button>
          </div>

          <form className="mt-5 space-y-4" onSubmit={(e) => e.preventDefault()} noValidate>
            <div>
              <label htmlFor={amountId} className="field-label">
                Amount
              </label>
              <input
                id={amountId}
                className={`input text-lg tabular-nums ${amountInvalid ? "border-red-400 focus:border-red-500 focus:ring-red-500/20" : ""}`}
                inputMode="decimal"
                autoComplete="off"
                value={amountInput}
                onChange={(e) => setAmountInput(e.target.value)}
                aria-invalid={amountInvalid}
                aria-describedby={`${amountId}-hint`}
                placeholder="e.g. 250.00"
              />
              <p id={`${amountId}-hint`} className={`mt-1 text-xs ${amountInvalid ? "text-red-700" : "text-slate-500"}`}>
                {amountInvalid
                  ? "Enter a positive number with up to 8 decimal places (e.g. 1250.50)."
                  : "Positive number, up to 8 decimal places."}
              </p>
            </div>

            <div className="grid items-end gap-3 sm:grid-cols-[1fr_auto_1fr]">
              <CurrencySelect label="From" value={from} currencies={list} onChange={setFrom} disabled={!ready} />
              <button
                type="button"
                onClick={swap}
                disabled={!ready}
                aria-label={`Swap currencies (${from} and ${to})`}
                title="Swap currencies"
                className="mx-auto grid size-12 place-items-center rounded-full border border-slate-300 bg-white text-blue-700 transition-colors hover:border-blue-600 hover:bg-blue-50 disabled:opacity-50"
              >
                <ArrowUpDown className="size-5 sm:hidden" aria-hidden />
                <ArrowLeftRight className="hidden size-5 sm:block" aria-hidden />
              </button>
              <CurrencySelect label="To" value={to} currencies={list} onChange={setTo} disabled={!ready} />
            </div>

            <div className="flex flex-wrap items-end gap-3">
              <div className="w-full sm:w-56">
                <label htmlFor={dateId} className="field-label">
                  Rate date <span className="font-normal text-slate-500">(optional)</span>
                </label>
                <input
                  id={dateId}
                  type="date"
                  className="input"
                  min={EARLIEST_DATE}
                  max={todayIso()}
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                  aria-describedby={`${dateId}-hint`}
                />
              </div>
              {date && (
                <button type="button" className="btn-secondary h-12" onClick={() => setDate("")}>
                  Use latest rate
                </button>
              )}
              <p id={`${dateId}-hint`} className="w-full text-xs text-slate-500">
                Leave empty for the latest published rate. Historical rates are available from 4 Jan 1999.
              </p>
            </div>
          </form>

          <div className="mt-6">
            {error ? (
              <ErrorAlert title="Conversion failed" message={error} onRetry={() => setRefreshToken((n) => n + 1)} />
            ) : result ? (
              <ConversionResult result={result} stale={loading || !resultMatchesInputs} />
            ) : (
              <div className="flex h-40 items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 text-sm text-slate-500">
                {currencies.loading || loading ? (
                  <>
                    <Loader2 className="size-4 animate-spin" aria-hidden /> Loading live data…
                  </>
                ) : currencies.error ? (
                  "Conversion is unavailable until the currency list loads."
                ) : (
                  "Enter an amount to see the conversion."
                )}
              </div>
            )}
          </div>
        </section>

        <div className="space-y-6 lg:col-span-2">
          {ready && <LatestRates base={from} currencies={list} refreshToken={refreshToken} onPick={setTo} />}

          <section className="card p-5 text-sm text-slate-600">
            <h2 className="font-semibold text-slate-900">About these rates</h2>
            <ul className="mt-2 list-disc space-y-1.5 pl-5">
              <li>Reference rates are published once per working day, around 16:00 CET.</li>
              <li>No rates are published on weekends or holidays; the previous working day applies.</li>
              <li>Banks and card providers usually add a margin and fees. Those are covered in a later phase.</li>
              {currencies.data && <li>{currencies.data.count} currencies are currently supported by the data source.</li>}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
