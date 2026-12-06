import { Download } from "lucide-react";
import { useState } from "react";

import type { HistoricalRatesResponse } from "../../lib/api";
import { formatCalendarDate, formatDecimal, trimZeros } from "../../lib/format";
import { signed } from "./RateChart";

const INITIAL_ROWS = 15;

/** The table view of the chart: every point, newest first, with exact values. Also exports CSV. */
export function HistoryTable({ data }: { data: HistoricalRatesResponse }) {
  const [showAll, setShowAll] = useState(false);
  const codes = data.stats.map((s) => s.currency);
  const rows = [...data.points].reverse();
  const visible = showAll ? rows : rows.slice(0, INITIAL_ROWS);

  const downloadCsv = () => {
    const header = ["date", ...codes.flatMap((c) => [`${c}_per_${data.base}`, `${c}_change_pct`])];
    const lines = data.points.map((p) => [p.date, ...codes.flatMap((c) => [p.rates[c] ?? "", p.change_pct[c] ?? ""])]);
    const csv = [header, ...lines].map((l) => l.join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `globetax-${data.base}-${codes.join("-")}-${data.interval}-${data.first_date}_${data.last_date}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section aria-labelledby="history-table-heading" className="card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="history-table-heading" className="font-semibold text-slate-900">
          Historical data <span className="font-normal text-slate-500">({data.points.length} {data.interval === "monthly" ? "month-end" : "daily"} points)</span>
        </h2>
        <button type="button" onClick={downloadCsv} className="btn-secondary">
          <Download className="size-4" aria-hidden /> Download CSV
        </button>
      </div>

      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="sr-only">
            {codes.join(", ")} per 1 {data.base}, and % change since {formatCalendarDate(data.first_date)}
          </caption>
          <thead>
            <tr className="border-b border-slate-200 text-left text-xs text-slate-500">
              <th scope="col" className="py-2 pr-4 font-medium">Date</th>
              {codes.map((c) => (
                <th key={c} scope="col" className="py-2 pr-4 text-right font-medium" colSpan={2}>
                  {c} <span className="font-normal">(rate · % since start)</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {visible.map((p) => (
              <tr key={p.date}>
                <th scope="row" className="py-1.5 pr-4 text-left font-normal whitespace-nowrap text-slate-700">
                  {formatCalendarDate(p.date)}
                </th>
                {codes.map((c) => (
                  <Cells key={c} rate={p.rates[c]} pct={p.change_pct[c]} />
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {rows.length > INITIAL_ROWS && (
        <button type="button" onClick={() => setShowAll((v) => !v)} className="mt-3 text-sm font-medium text-blue-700 hover:underline">
          {showAll ? "Show fewer rows" : `Show all ${rows.length} rows`}
        </button>
      )}
    </section>
  );
}

function Cells({ rate, pct }: { rate?: string; pct?: string }) {
  if (rate === undefined) {
    return (
      <td colSpan={2} className="py-1.5 pr-4 text-right text-slate-400">
        no data
      </td>
    );
  }
  return (
    <>
      <td className="py-1.5 pl-4 text-right font-mono tabular-nums text-slate-900">{formatDecimal(trimZeros(rate))}</td>
      <td className="py-1.5 pr-4 pl-2 text-right font-mono text-xs tabular-nums text-slate-500">
        {pct !== undefined ? `${signed(pct)}%` : ""}
      </td>
    </>
  );
}
