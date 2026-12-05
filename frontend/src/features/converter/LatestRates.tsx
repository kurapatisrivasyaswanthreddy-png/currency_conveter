import { TrendingUp } from "lucide-react";
import { useEffect, useState } from "react";

import { ErrorAlert } from "../../components/ErrorAlert";
import { api, isCancelled, type ExchangeRatesResponse } from "../../lib/api";
import { formatCalendarDate, formatDecimal, trimZeros } from "../../lib/format";

// Widely traded currencies shown in the quick-rates table.
const POPULAR = ["USD", "EUR", "GBP", "JPY", "INR", "CNY", "AUD", "CAD", "CHF", "SGD"];

interface Props {
  base: string; // currency code of the "From" country
  baseCountry: string;
}

/** Latest reference rates for 1 unit of the From country's currency. */
export function LatestRates({ base, baseCountry }: Props) {
  const [data, setData] = useState<ExchangeRatesResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    const symbols = POPULAR.filter((c) => c !== base);
    api
      .exchangeRates(base, symbols, undefined, controller.signal)
      .then(setData)
      .catch((err: unknown) => {
        if (!isCancelled(err)) setError((err as Error).message);
      });
    return () => controller.abort();
  }, [base, attempt]);

  return (
    <section aria-labelledby="latest-heading" className="card p-5">
      <h2 id="latest-heading" className="flex items-center gap-2 font-semibold text-slate-900">
        <TrendingUp className="size-4 text-teal-600" aria-hidden />
        Latest rates
      </h2>
      <p className="mt-0.5 text-xs text-slate-500">
        1 {base} ({baseCountry}) in popular currencies
        {data && data.base === base && <> · reference date {formatCalendarDate(data.rate_date)}</>}
      </p>

      <div className="mt-4">
        {error ? (
          <ErrorAlert title="Rates unavailable" message={error} onRetry={() => setAttempt((n) => n + 1)} />
        ) : !data || data.base !== base ? (
          <ul className="space-y-2" aria-label="Loading rates">
            {Array.from({ length: 6 }).map((_, i) => (
              <li key={i} className="h-8 animate-pulse rounded-lg bg-slate-100" />
            ))}
          </ul>
        ) : (
          <table className="w-full text-sm">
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
                  <td className="py-2">
                    <span className="inline-block w-10 font-mono text-xs font-semibold text-navy-800">{item.currency}</span>
                    <span className="text-slate-600">{item.name}</span>
                  </td>
                  <td className="py-2 text-right font-mono tabular-nums">{formatDecimal(trimZeros(item.rate))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
