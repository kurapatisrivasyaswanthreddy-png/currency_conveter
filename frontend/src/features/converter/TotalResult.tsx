import { AlertTriangle, BadgeCheck, BookOpen, CalendarDays, Clock, Database, Info, PencilLine } from "lucide-react";
import type { ReactNode } from "react";

import { Flag } from "../../components/Flag";
import type { TaxBlock, TotalCostResponse } from "../../lib/api";
import { formatCalendarDate, formatDateTime, formatDecimal, trimZeros } from "../../lib/format";

interface Props {
  data: TotalCostResponse;
  stale: boolean;
}

const pct = (v: string) => `${trimZeros(v)}%`;

/** Converted amount + tax = total, followed by a step-by-step explanation of each part. */
export function TotalResult({ data, stale }: Props) {
  const { conversion: c, tax, total } = data;
  const cur = total.currency;

  return (
    <div className={`space-y-4 transition-opacity ${stale ? "opacity-50" : ""}`} aria-busy={stale}>
      {/* ---------------- Summary: C + T = Total ---------------- */}
      <div aria-live="polite" className="rounded-xl bg-navy-900 p-5 text-white">
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-slate-300">
          <Flag code={data.from_country.code} />
          {data.from_country.name}
          <span aria-hidden>→</span>
          <Flag code={data.to_country.code} />
          {data.to_country.name}
        </p>

        <dl className="mt-4 space-y-2 text-sm tabular-nums">
          <SummaryRow
            label={
              <>
                {data.converted ? "Converted amount" : "Amount (not converted)"}{" "}
                <span className="text-slate-400">
                  ({formatDecimal(c.amount)} {c.from_currency})
                </span>
              </>
            }
            value={`${formatDecimal(c.converted_amount)} ${cur}`}
          />
          <SummaryRow
            label={<TaxLabel tax={tax} />}
            value={tax.tax_amount !== null ? `+ ${formatDecimal(tax.tax_amount)} ${cur}` : "not available"}
            muted={tax.tax_amount === null}
          />
        </dl>
        <div className="mt-3 flex items-end justify-between gap-3 border-t border-white/15 pt-3">
          <span className="text-sm text-slate-300">
            Total in {data.to_country.name}
            {total.includes_tax ? " (incl. tax)" : " (tax not included)"}
          </span>
          <span className="text-3xl font-semibold tracking-tight tabular-nums sm:text-4xl">
            {formatDecimal(total.amount)} <span className="text-teal-300">{cur}</span>
          </span>
        </div>
      </div>

      <StatusBanner tax={tax} />

      {/* ---------------- Step 1: conversion ---------------- */}
      <Explainer title="Step 1 · Currency conversion">
        <Row k="Formula" v={<code>{c.formula}</code>} />
        <Row k="A: amount" v={`${formatDecimal(c.amount)} ${c.from_currency}`} mono />
        <Row k="R: exchange rate" v={`${c.rate} ${c.to_currency} per ${c.from_currency}`} mono />
        <Row
          k="Rate type"
          v={
            c.rate_kind === "market" ? (
              <span className="text-amber-800">Market rate (fallback: the ECB does not publish this currency)</span>
            ) : c.rate_kind === "same_currency" ? (
              data.converted ? "Same currency" : "Not converted (no exchange rate for the destination currency)"
            ) : (
              "European Central Bank reference rate"
            )
          }
        />
        <Row k="C: exact" v={c.calculation} mono />
        <Row
          k="C: rounded"
          v={`${formatDecimal(c.converted_amount)} ${cur} (${c.rounding.decimals} decimals, half up)`}
          mono
        />
        <Row
          k="Rate date"
          v={
            <span className="inline-flex items-center gap-1.5">
              <CalendarDays className="size-3.5 text-blue-700" aria-hidden />
              {c.rate_date ? formatCalendarDate(c.rate_date) : "n/a (same currency)"}
              {c.requested_date && c.requested_date !== c.rate_date && (
                <span className="text-slate-500">(requested {formatCalendarDate(c.requested_date)})</span>
              )}
            </span>
          }
        />
        <Row
          k="Source"
          v={
            <a href={c.source.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
              {c.source.name}
            </a>
          }
        />
      </Explainer>

      {/* ---------------- Step 2: tax ---------------- */}
      <Explainer title={`Step 2 · ${tax.tax_name} in ${tax.country.name}`}>
        {tax.status === "unavailable" ? (
          <>
            <Row k="Result" v={<span className="text-amber-800">{tax.reason}</span>} />
            {tax.source && (
              <Row
                k="Source"
                v={
                  <a href={tax.source.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                    {tax.source.name}
                  </a>
                }
              />
            )}
          </>
        ) : (
          <>
            <Row k="Formula" v={<code>{tax.formula}</code>} />
            <Row k="B: taxable amount" v={`${formatDecimal(tax.taxable_amount!)} ${cur}`} mono />
            <Row k="v: rate" v={`${pct(tax.rate!)} (${tax.rate_type})`} mono />
            <Row k="T: exact" v={tax.calculation} mono />
            <Row k="T: rounded" v={`${formatDecimal(tax.tax_amount!)} ${cur}`} mono />
            {tax.rate_situation_date && <Row k="Rate valid on" v={formatCalendarDate(tax.rate_situation_date)} />}
            {tax.rate_record_date && <Row k="Source record date" v={formatCalendarDate(tax.rate_record_date)} />}
            {tax.effective_from && <Row k="Rate in force since" v={formatCalendarDate(tax.effective_from)} />}
            {tax.valid_until && <Row k="Temporary rate until" v={formatCalendarDate(tax.valid_until)} />}
            {tax.verified_on && (
              <Row
                k={tax.source_type === "reference" ? "Retrieved from PwC" : "Checked by GlobeTax"}
                v={formatCalendarDate(tax.verified_on)}
              />
            )}
            {tax.retrieved_at && (
              <Row
                k="Retrieved"
                v={
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="size-3.5 text-blue-700" aria-hidden />
                    {formatDateTime(tax.retrieved_at)}
                  </span>
                }
              />
            )}
            <Row
              k="Source"
              v={
                tax.source ? (
                  <a href={tax.source.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                    {tax.source.name}
                  </a>
                ) : (
                  <span className="text-amber-800">Entered by you (not verified)</span>
                )
              }
            />
            {tax.reduced_rates.length > 0 && (
              <Row
                k="Other rates"
                v={`Reduced rates of ${tax.reduced_rates.map(pct).join(", ")} apply to some products.`}
              />
            )}
            {tax.special_regimes.length > 0 && <Row k="Special regimes" v={tax.special_regimes.join("; ")} />}
            {tax.source_comment && <Row k="Source note" v={tax.source_comment} />}
          </>
        )}
      </Explainer>

      {/* ---------------- Step 3: total ---------------- */}
      <Explainer title="Step 3 · Total">
        <Row k="Formula" v={<code>{total.formula}</code>} />
        <Row k="Calculation" v={total.calculation} mono />
        <Row k="Total" v={<strong>{`${formatDecimal(total.amount)} ${cur}`}</strong>} mono />
      </Explainer>

      {[...c.notes].length > 0 && (
        <ul className="space-y-2">
          {c.notes.map((note) => (
            <li key={note} className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
              {note}
            </li>
          ))}
        </ul>
      )}

      <section className="rounded-xl border border-slate-200 p-4 text-xs text-slate-600">
        <p className="flex items-center gap-1.5 font-semibold text-slate-800">
          <Database className="size-3.5" aria-hidden /> Assumptions
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {data.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
        <p className="mt-3 text-slate-500">{data.disclaimer}</p>
      </section>
    </div>
  );
}

function TaxLabel({ tax }: { tax: TaxBlock }) {
  if (tax.status === "unavailable") return <>{tax.country.name} tax</>;
  return (
    <>
      {tax.country.name} {tax.tax_name} {tax.rate && pct(tax.rate)}{" "}
      <span className="text-slate-400">
        ({tax.status === "verified" ? "verified" : tax.status === "reference" ? "reference rate" : "your rate"})
      </span>
    </>
  );
}

function StatusBanner({ tax }: { tax: TaxBlock }) {
  if (tax.status === "verified") {
    return (
      <div className="space-y-2">
        <p className="flex gap-2 rounded-xl border border-teal-200 bg-teal-50 p-3 text-sm text-teal-900">
          <BadgeCheck className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            {tax.source_type === "live_api"
              ? `Verified: ${tax.country.name}'s standard VAT rate comes live from the European Commission's official database.`
              : `Verified: ${tax.country.name}'s standard ${tax.tax_name} rate comes from an official government publication` +
                (tax.verified_on ? `, checked by GlobeTax on ${formatCalendarDate(tax.verified_on)}.` : ".")}
          </span>
        </p>
        {tax.coverage === "partial" && tax.coverage_note && (
          <p className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
            <span>
              <strong className="font-semibold">Partial coverage:</strong> {tax.coverage_note}
            </span>
          </p>
        )}
        {tax.stale && (
          <p className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
            <span>
              This stored rate has not been re-checked recently. Confirm it with the official source before relying
              on it.
            </span>
          </p>
        )}
      </div>
    );
  }
  if (tax.status === "reference") {
    return (
      <div className="space-y-2">
        <p className="flex gap-2 rounded-xl border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
          <BookOpen className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            Reference rate: {tax.country.name}'s standard {tax.tax_name} rate is taken from PwC Worldwide Tax
            Summaries, a professional reference (not a government source), retrieved on{" "}
            {tax.verified_on ? formatCalendarDate(tax.verified_on) : "an unknown date"}. Check it with{" "}
            {tax.country.name}'s tax authority before relying on it.
          </span>
        </p>
        {tax.coverage === "partial" && tax.coverage_note && (
          <p className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
            <span>
              <strong className="font-semibold">Partial coverage:</strong> {tax.coverage_note}
            </span>
          </p>
        )}
      </div>
    );
  }
  if (tax.status === "user_entered") {
    return (
      <p className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
        <PencilLine className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>{tax.reason}</span>
      </p>
    );
  }
  return (
    <p className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>{tax.reason}</span>
    </p>
  );
}

function SummaryRow({ label, value, muted }: { label: ReactNode; value: string; muted?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="text-slate-300">{label}</dt>
      <dd className={`text-right font-medium ${muted ? "text-amber-300" : "text-white"}`}>{value}</dd>
    </div>
  );
}

function Explainer({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-slate-200">
      <h3 className="border-b border-slate-100 px-4 py-2.5 text-sm font-semibold text-slate-800">{title}</h3>
      <table className="w-full text-sm">
        <tbody className="divide-y divide-slate-100">{children}</tbody>
      </table>
    </section>
  );
}

function Row({ k, v, mono }: { k: string; v: ReactNode; mono?: boolean }) {
  return (
    <tr>
      <th scope="row" className="w-40 px-4 py-2 text-left align-top font-normal text-slate-500">
        {k}
      </th>
      <td className={`px-4 py-2 break-words text-slate-900 ${mono ? "font-mono tabular-nums" : ""}`}>{v}</td>
    </tr>
  );
}
