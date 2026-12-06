import type { HistoricalRatesResponse } from "../../lib/api";
import { formatCalendarDate, formatDecimal, trimZeros } from "../../lib/format";
import { signed } from "./RateChart";

interface Props {
  data: HistoricalRatesResponse;
  colors: Record<string, string>;
}

const num = (v: string) => formatDecimal(trimZeros(v));

/**
 * One tile per currency: latest rate, change over the range, high / low / average.
 * Exchange-rate moves are neither good nor bad, so changes use an arrow + sign in
 * text ink, never green/red status colors.
 */
export function StatsTiles({ data, colors }: Props) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {data.stats.map((s) => {
        const down = s.change_pct.startsWith("-");
        const flat = /^-?0(\.0+)?$/.test(s.change_pct);
        return (
          <li key={s.currency} className="card relative overflow-hidden p-4">
            <span className="absolute inset-y-0 left-0 w-1" style={{ background: colors[s.currency] }} aria-hidden />
            <p className="flex items-baseline justify-between gap-2">
              <span>
                <span className="font-mono text-sm font-semibold text-navy-800">{s.currency}</span>{" "}
                <span className="text-xs text-slate-500">{s.name}</span>
              </span>
              <span className="text-xs text-slate-500">per 1 {data.base}</span>
            </p>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">{num(s.end_rate)}</p>
            <p className="mt-0.5 text-sm text-slate-700">
              <span aria-hidden>{flat ? "■" : down ? "▼" : "▲"}</span>{" "}
              <span className="font-medium">{signed(s.change_pct)}%</span>{" "}
              <span className="text-slate-500">
                ({signed(s.change)}) since {formatCalendarDate(s.start_date)}
              </span>
            </p>
            <dl className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-100 pt-3 text-xs">
              <Stat label="High" value={num(s.high)} sub={formatCalendarDate(s.high_date)} />
              <Stat label="Low" value={num(s.low)} sub={formatCalendarDate(s.low_date)} />
              <Stat label="Average" value={num(s.average)} sub={`${s.observations} points`} />
            </dl>
          </li>
        );
      })}
    </ul>
  );
}

function Stat({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div>
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-mono font-medium text-slate-900 tabular-nums">{value}</dd>
      <dd className="text-[11px] text-slate-400">{sub}</dd>
    </div>
  );
}
