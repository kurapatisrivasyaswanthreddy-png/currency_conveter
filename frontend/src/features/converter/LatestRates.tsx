import { TrendingUp } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { ErrorAlert } from "../../components/ErrorAlert";
import { api, isCancelled, type Currency, type ExchangeRatesResponse } from "../../lib/api";
import { formatCalendarDate, formatDecimal, trimZeros } from "../../lib/format";

// Widely traded currencies shown in the quick-rates table (only those the provider supports).
const POPULAR = ["USD", "EUR", "GBP", "JPY", "INR", "CNY", "AUD", "CAD", "CHF", "SGD"];

interface Props {
  base: string;
  currencies: Currency[];
  refreshToken: number;
  onPick: (code: string) => void;
}

export function LatestRates({ base, currencies, refreshToken, onPick }: Props) {
  const [data, setData] = useState<ExchangeRatesResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [attempt, setAttempt] = useState(0);

  const symbols = useMemo(() => {
    const supported = new Set(currencies.map((c) => c.code));
    return POPULAR.filter((c) => c !== base && supported.has(c));
  }, [base, currencies]);

  useEffect(() => {
    if (!base || symbols.length === 0) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    api
      .exchangeRates(base, symbols, undefined, controller.signal)
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (isCancelled(err)) return;
        setError((err as Error).message);
        setLoading(false);
      });
    return () => controller.abort();
  }, [base, symbols, refreshToken, attempt]);

  return (
    <section aria-labelledby="latest-heading" className="card p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 id="latest-heading" className="flex items-center gap-2 font-semibold text-slate-900">
            <TrendingUp className="size-4 text-teal-600" aria-hidden />
            Latest rates
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            1 {base} in popular currencies
            {data && data.base === base && <> · reference date {formatCalendarDate(data.rate_date)}</>}
          </p>
        </div>
      </div>

      <div className="mt-4">
        {error ? (
          <ErrorAlert title="Rates unavailable" message={error} onRetry={() => setAttempt((n) => n + 1)} />
        ) : !data || data.base !== base ? (
          <ul className="space-y-2" aria-label="Loading rates">
            {Array.from({ length: 6 }).map((_, i) => (
              <li key={i} className="h-9 animate-pulse rounded-lg bg-slate-100" />
            ))}
          </ul>
        ) : (
          <table className={`w-full text-sm ${loading ? "opacity-60" : ""}`}>
            <caption className="sr-only">Exchange rates for 1 {base}</caption>
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th scope="col" className="pb-2 font-medium">Currency</th>
                <th scope="col" className="pb-2 text-right font-medium">Rate</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.rates.map((item) => (
                <tr key={item.currency}>
                  <td className="py-1">
                    <button
                      type="button"
                      onClick={() => onPick(item.currency)}
                      title={`Convert ${base} to ${item.currency}`}
                      className="flex w-full items-center gap-2 rounded-md py-1 text-left hover:text-blue-700"
                    >
                      <span className="w-10 font-mono text-xs font-semibold text-navy-800">{item.currency}</span>
                      <span className="truncate text-slate-600">{item.name}</span>
                    </button>
                  </td>
                  <td className="py-1 text-right font-mono tabular-nums">{formatDecimal(trimZeros(item.rate))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
