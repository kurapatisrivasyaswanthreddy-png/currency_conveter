/** Builds the history entry (title, summary, details) for each kind of calculation. */
import type {
  CompareRequest,
  CompareResponse,
  ImportDutyRequest,
  ImportDutyResponse,
  TotalCostRequest,
  TotalCostResponse,
  VatCalculateRequest,
  VatCalculateResponse,
} from "./api";
import { formatDecimal, trimZeros } from "./format";
import { addHistory } from "./history";

const money = (v: string, cur: string) => `${formatDecimal(v)} ${cur}`;
const pct = (v: string) => `${trimZeros(v)}%`;

function rateLine(kind: string | undefined, date: string | null | undefined, source: string): string {
  const k = kind === "market" ? "market rate" : kind === "same_currency" ? "no conversion" : "ECB rate";
  return `Exchange: ${k}${date ? ` of ${date}` : ""} (${source})`;
}

export function recordConvert(req: TotalCostRequest, r: TotalCostResponse) {
  const tax =
    r.tax.status === "unavailable"
      ? "tax not included"
      : `${r.tax.tax_name} ${pct(r.tax.rate ?? "")}${r.tax.status === "user_entered" ? " (your own rate)" : ""}`;
  addHistory({
    kind: "convert",
    request: req,
    title: `${r.from_country.name} → ${r.to_country.name}`,
    summary: `${money(req.amount, r.conversion.from_currency)} → total ${money(r.total.amount, r.total.currency)} (${tax})`,
    details: [
      rateLine(r.conversion.rate_kind, r.conversion.rate_date, r.conversion.source.name),
      r.tax.source ? `Tax source: ${r.tax.source.name}` : r.tax.reason ?? "",
    ].filter(Boolean),
  });
}

export function recordTax(req: VatCalculateRequest, r: VatCalculateResponse) {
  addHistory({
    kind: "tax",
    request: req,
    title: `${r.from_country.name} → ${r.to_country.name}`,
    summary:
      `${r.mode === "add" ? "Without tax" : "Including tax"} ${money(r.amount, r.amount_currency)}: ` +
      `${r.tax_name} ${pct(r.rate)} = ${money(r.tax, r.currency)}, with tax ${money(r.gross, r.currency)}` +
      (r.status === "user_entered" ? " (your own rate)" : ""),
    details: [
      r.status === "verified" ? `Rate: ${r.rate_label}${r.rates.source ? ` (${r.rates.source.name})` : ""}` : "Rate entered by you, not verified",
      r.conversion ? rateLine(r.conversion.rate_kind, r.conversion.rate_date, r.conversion.source.name) : "",
    ].filter(Boolean),
  });
}

export function recordDuty(req: ImportDutyRequest, r: ImportDutyResponse) {
  const cur = r.currency;
  const summary =
    r.status === "not_calculated"
      ? `Duty "${r.duty_measure?.expression}" (not a percentage, no amount calculated)`
      : `Value ${money(r.customs_value, cur)}: duty ${money(r.duty_amount ?? "0", cur)} (${pct(r.duty_rate ?? "")})` +
        (r.import_vat ? ` + import VAT ${money(r.import_vat.amount, cur)}` : "") +
        ` = ${money(r.landed_value ?? "", cur)}` +
        (r.status === "user_entered" ? " (your own duty rate)" : "");
  addHistory({
    kind: "duty",
    request: req,
    title: `${r.origin.name} → ${r.destination.name}${r.tariff ? ` · ${r.tariff.code}` : ""}`,
    summary,
    details: [
      r.tariff ? `Tariff: ${r.tariff.source.name}${r.tariff.as_of ? ` on ${r.tariff.as_of}` : ""}` : "",
      r.conversion ? rateLine(r.conversion.rate_kind, r.conversion.rate_date, r.conversion.source.name) : "",
    ].filter(Boolean),
  });
}

export function recordCompare(req: CompareRequest, r: CompareResponse) {
  const ranked = r.rows.filter((x) => x.rank !== null).sort((a, b) => (a.rank ?? 0) - (b.rank ?? 0));
  const best = ranked[0];
  addHistory({
    kind: "compare",
    request: req,
    title: `${r.from_country.name} → ${r.rows.map((x) => x.country.code).join(", ")}`,
    summary:
      `${money(r.amount, r.source_currency)} net: ` +
      (best
        ? `lowest ${best.country.name} ${money(best.total_in_source ?? "", r.source_currency)}, ` +
          `highest ${ranked[ranked.length - 1].country.name} ${money(ranked[ranked.length - 1].total_in_source ?? "", r.source_currency)}`
        : "no destination could be fully calculated"),
    details: [
      ranked.map((x) => `${x.rank}. ${x.country.name} ${money(x.total_in_source ?? "", r.source_currency)}`).join(" · "),
      r.rows.length > ranked.length
        ? `Not ranked: ${r.rows.filter((x) => x.rank === null).map((x) => x.country.name).join(", ")}`
        : "",
    ].filter(Boolean),
  });
}
