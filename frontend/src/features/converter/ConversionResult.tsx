import { CalendarDays, Clock, Database, Info } from "lucide-react";

import { Flag } from "../../components/Flag";
import { formatCalendarDate, formatDateTime, formatDecimal, trimZeros } from "../../lib/format";
import type { ConversionView } from "../../pages/ConverterPage";

interface Props {
  view: ConversionView;
  stale: boolean;
}

/** The converted amount plus a step-by-step explanation of how it was calculated. */
export function ConversionResult({ view, stale }: Props) {
  const { result: r, fromCountry, toCountry } = view;
  const extraNotes = [fromCountry, toCountry]
    .filter((c, i, arr) => c.note && arr.findIndex((x) => x.code === c.code) === i)
    .map((c) => `${c.name}: ${c.note}`);
  const notes = [...r.notes, ...extraNotes];
  return (
    <div className={`transition-opacity ${stale ? "opacity-50" : ""}`} aria-busy={stale}>
      {/* Headline result */}
      <div aria-live="polite" className="rounded-xl bg-navy-900 px-5 py-5 text-white">
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-slate-300">
          <Flag code={fromCountry.code} />
          {fromCountry.name}
          <span aria-hidden>→</span>
          <Flag code={toCountry.code} />
          {toCountry.name}
        </p>
        <p className="mt-2 text-sm text-slate-300">
          {formatDecimal(r.amount)} {r.from_currency} =
        </p>
        <p className="mt-1 text-3xl font-semibold tracking-tight tabular-nums sm:text-4xl">
          {formatDecimal(r.converted_amount)} <span className="text-teal-300">{r.to_currency}</span>
        </p>
        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-300 tabular-nums">
          <span>
            1 {r.from_currency} = {formatDecimal(trimZeros(r.rate))} {r.to_currency}
          </span>
          <span>
            1 {r.to_currency} = {formatDecimal(trimZeros(r.inverse_rate))} {r.from_currency}
          </span>
        </div>
      </div>

      {/* Data provenance */}
      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div className="flex gap-2.5 rounded-xl border border-slate-200 p-3">
          <CalendarDays className="mt-0.5 size-4 shrink-0 text-blue-700" aria-hidden />
          <div>
            <dt className="text-slate-500">Reference-rate date</dt>
            <dd className="font-medium text-slate-900">
              {r.rate_date ? formatCalendarDate(r.rate_date) : "Not applicable (same currency)"}
            </dd>
            {r.requested_date && r.requested_date !== r.rate_date && (
              <dd className="text-xs text-slate-500">Requested: {formatCalendarDate(r.requested_date)}</dd>
            )}
          </div>
        </div>
        <div className="flex gap-2.5 rounded-xl border border-slate-200 p-3">
          <Clock className="mt-0.5 size-4 shrink-0 text-blue-700" aria-hidden />
          <div>
            <dt className="text-slate-500">Retrieved by GlobeTax</dt>
            <dd className="font-medium text-slate-900">{formatDateTime(r.retrieved_at)}</dd>
          </div>
        </div>
      </dl>

      {/* Explainable calculation */}
      <section aria-labelledby="calc-heading" className="mt-4 rounded-xl border border-slate-200">
        <h3 id="calc-heading" className="border-b border-slate-100 px-4 py-2.5 text-sm font-semibold text-slate-800">
          How this was calculated
        </h3>
        <table className="w-full text-sm">
          <tbody className="divide-y divide-slate-100 [&_td]:px-4 [&_td]:py-2 [&_th]:px-4 [&_th]:py-2 [&_th]:text-left [&_th]:font-normal [&_th]:text-slate-500">
            <tr>
              <th scope="row">Formula</th>
              <td className="font-mono text-slate-900">{r.formula}</td>
            </tr>
            <tr>
              <th scope="row">A: amount</th>
              <td className="font-mono tabular-nums">
                {formatDecimal(r.amount)} {r.from_currency}
              </td>
            </tr>
            <tr>
              <th scope="row">R: exchange rate</th>
              <td className="font-mono tabular-nums">
                {r.rate} {r.to_currency} per {r.from_currency}
              </td>
            </tr>
            <tr>
              <th scope="row">C: exact result</th>
              <td className="font-mono break-all tabular-nums">{r.calculation}</td>
            </tr>
            <tr>
              <th scope="row">Rounding</th>
              <td>
                {r.rounding.decimals} decimal place{r.rounding.decimals === 1 ? "" : "s"} for {r.to_currency} (ISO 4217),{" "}
                {r.rounding.method.replace("ROUND_", "").replace("_", " ").toLowerCase()}
                {!r.rounding.minor_units_verified && <span className="text-amber-700"> (assumed)</span>}
              </td>
            </tr>
            <tr>
              <th scope="row" className="font-medium! text-slate-900!">
                Final amount
              </th>
              <td className="font-mono font-semibold text-slate-900 tabular-nums">
                {formatDecimal(r.converted_amount)} {r.to_currency}
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      {notes.length > 0 && (
        <ul className="mt-4 space-y-2">
          {notes.map((note) => (
            <li key={note} className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
              {note}
            </li>
          ))}
        </ul>
      )}

      <p className="mt-4 flex gap-2 text-xs text-slate-500">
        <Database className="mt-0.5 size-3.5 shrink-0" aria-hidden />
        <span>
          Source:{" "}
          <a href={r.source.url} target="_blank" rel="noreferrer" className="font-medium text-blue-700 hover:underline">
            {r.source.name}
          </a>
          . {r.source.description}
        </span>
      </p>
    </div>
  );
}
