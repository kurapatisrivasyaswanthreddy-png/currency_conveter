import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";

import type { HistoricalRatesResponse } from "../../lib/api";
import { formatCalendarDate, formatDecimal, trimZeros } from "../../lib/format";

export type ChartView = "pct" | "rate";

interface Props {
  data: HistoricalRatesResponse;
  view: ChartView;
  colors: Record<string, string>;
}

// Chart chrome (dataviz reference palette): recessive hairlines, text in text inks.
const GRID = "#e7e7e7";
const AXIS = "#c2c2c2";
const INK_2 = "#666666";

/**
 * Line chart of historical rates. One y-axis only:
 *  - "pct":  % change since the first date (lets currencies of any size share one axis)
 *  - "rate": the rate itself (offered only when one currency is shown)
 * Numbers are converted to JS numbers ONLY to position the lines; every value the
 * user reads (tooltip, table) is the exact decimal string from the API.
 */
export function RateChart({ data, view, colors }: Props) {
  const codes = data.stats.map((s) => s.currency);
  const rows = data.points.map((p) => {
    const row: Record<string, number | string> = { date: p.date };
    for (const c of codes) {
      const v = view === "pct" ? p.change_pct[c] : p.rates[c];
      if (v !== undefined) row[c] = Number(v);
    }
    return row;
  });
  const lastIndex = rows.length - 1;
  const longRange = rows.length > 0 && dayDiff(data.first_date, data.last_date) > 400;

  // Fixed y-domain on round tick values, so ticks read cleanly (0% is always one of them
  // in the % view) and we know where each end label lands.
  const values = rows.flatMap((r) => codes.map((c) => r[c]).filter((v): v is number => typeof v === "number"));
  const lo = Math.min(...values, view === "pct" ? 0 : Infinity);
  const hi = Math.max(...values, view === "pct" ? 0 : -Infinity);
  const { ticks, step } = niceTicks(lo, hi);
  const domain: [number, number] = [ticks[0], ticks[ticks.length - 1]];
  const labelShift = endLabelShifts(rows[lastIndex], codes, domain);

  const describe =
    view === "pct"
      ? `Percent change since ${formatCalendarDate(data.first_date)} for ${codes.join(", ")} against ${data.base}.`
      : `${codes[0]} per ${data.base} from ${formatCalendarDate(data.first_date)} to ${formatCalendarDate(data.last_date)}.`;

  return (
    <figure className="m-0">
      <div className="h-80 w-full sm:h-96" role="img" aria-label={`${describe} Exact values are in the table below.`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 44, bottom: 4, left: 4 }}>
            <CartesianGrid vertical={false} stroke={GRID} />
            <XAxis
              dataKey="date"
              tickFormatter={(d: string) => shortDate(d, longRange)}
              tick={{ fill: INK_2, fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: AXIS }}
              minTickGap={28}
            />
            <YAxis
              domain={domain}
              ticks={ticks}
              interval={0}
              tickFormatter={(v: number) => (view === "pct" ? `${tick(v, step)}%` : tick(v, step))}
              tick={{ fill: INK_2, fontSize: 12 }}
              tickLine={false}
              axisLine={false}
              width={56}
            />
            {view === "pct" && <ReferenceLine y={0} stroke={AXIS} />}
            <Tooltip
              content={(props) => <ChartTooltip {...props} data={data} view={view} colors={colors} />}
              cursor={{ stroke: AXIS, strokeWidth: 1 }}
              isAnimationActive={false}
            />
            {codes.map((c) => (
              <Line
                key={c}
                type="linear"
                dataKey={c}
                name={c}
                stroke={colors[c]}
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, stroke: "#ffffff", strokeWidth: 2 }}
                isAnimationActive={false}
                connectNulls
                // Direct label at the line end (text ink, not the series color).
                label={(p: { index?: number; x?: number | string; y?: number | string }) =>
                  p.index === lastIndex && codes.length <= 4 ? (
                    <text key={`${c}-end`} x={Number(p.x) + 6} y={Number(p.y) + (labelShift[c] ?? 0)} dy={4} fontSize={12} fill={INK_2}>
                      {c}
                    </text>
                  ) : (
                    <g key={`${c}-${p.index}`} />
                  )
                }
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">{describe}</figcaption>
    </figure>
  );
}

function ChartTooltip({
  active,
  label,
  data,
  view,
  colors,
}: TooltipContentProps & { data: HistoricalRatesResponse; view: ChartView; colors: Record<string, string> }) {
  if (!active || typeof label !== "string") return null;
  const point = data.points.find((p) => p.date === label);
  if (!point) return null;
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md">
      <p className="mb-1 font-medium text-slate-900">{formatCalendarDate(point.date)}</p>
      <table>
        <tbody>
          {data.stats.map(({ currency: c }) =>
            point.rates[c] === undefined ? null : (
              <tr key={c}>
                <td className="pr-2">
                  <span className="mr-1.5 inline-block size-2 rounded-full" style={{ background: colors[c] }} />
                  <span className="font-mono font-semibold text-slate-800">{c}</span>
                </td>
                <td className={`pr-2 text-right font-mono tabular-nums ${view === "rate" ? "text-slate-900" : "text-slate-500"}`}>
                  {formatDecimal(trimZeros(point.rates[c]))}
                </td>
                <td className={`text-right font-mono tabular-nums ${view === "pct" ? "text-slate-900" : "text-slate-500"}`}>
                  {signed(point.change_pct[c])}%
                </td>
              </tr>
            ),
          )}
        </tbody>
      </table>
    </div>
  );
}

export function signed(pct: string): string {
  const v = trimZeros(pct);
  return v.startsWith("-") || v === "0" ? v : `+${v}`;
}

/** Round tick values (steps of 1, 2, 2.5 or 5 × 10ⁿ) covering [lo, hi] in about 5 steps. */
function niceTicks(lo: number, hi: number): { ticks: number[]; step: number } {
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return { ticks: [0, 1], step: 1 };
  if (hi === lo) {
    const d = Math.abs(hi) * 0.01 || 1;
    lo -= d;
    hi += d;
  }
  const raw = (hi - lo) / 5;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 2.5, 5, 10].find((m) => m * mag >= raw) ?? 10) * mag;
  const ticks: number[] = [];
  for (let i = Math.floor(lo / step); i <= Math.ceil(hi / step); i++) ticks.push(+(i * step).toPrecision(12));
  return { ticks, step };
}

/** Axis tick label: same number of decimals on every tick, just enough for the step. */
function tick(v: number, step: number): string {
  const digits = Math.max(0, Math.min(6, -Math.floor(Math.log10(step) + 1e-9) + (step / 10 ** Math.floor(Math.log10(step)) === 2.5 ? 1 : 0)));
  return v.toFixed(digits);
}

/**
 * Pixel offsets that keep end-of-line labels at least LABEL_GAP px apart.
 * Positions are estimated against the smallest plot height (~290 px), so on taller
 * screens the labels are still separated, just by a little less than LABEL_GAP.
 */
const PLOT_PX = 290;
const LABEL_GAP = 14;
function endLabelShifts(
  last: Record<string, number | string> | undefined,
  codes: string[],
  [lo, hi]: [number, number],
): Record<string, number> {
  if (!last) return {};
  const pxPerUnit = PLOT_PX / (hi - lo || 1);
  const items = codes
    .filter((c) => typeof last[c] === "number")
    .map((c) => ({ c, y: (hi - (last[c] as number)) * pxPerUnit }))
    .sort((a, b) => a.y - b.y);
  const placed = items.map((i) => ({ ...i, at: i.y }));
  for (let i = 1; i < placed.length; i++) {
    placed[i].at = Math.max(placed[i].at, placed[i - 1].at + LABEL_GAP);
  }
  // Re-centre the stack so labels move both ways, not only downward.
  const drift = placed.reduce((s, p) => s + (p.at - p.y), 0) / (placed.length || 1);
  return Object.fromEntries(placed.map((p) => [p.c, p.at - p.y - drift]));
}

function shortDate(iso: string, long: boolean): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat(undefined, {
    timeZone: "UTC",
    ...(long ? { month: "short", year: "2-digit" } : { day: "numeric", month: "short" }),
  }).format(new Date(Date.UTC(y, m - 1, d)));
}

function dayDiff(a: string, b: string): number {
  return (Date.parse(b) - Date.parse(a)) / 86_400_000;
}
