/**
 * Display helpers. They work on decimal *strings* so values are shown exactly
 * as the backend calculated them (no floating-point rounding in the browser).
 */

/** "1234567.5" -> "1,234,567.5" (keeps every digit). */
export function formatDecimal(value: string): string {
  const trimmed = value.trim();
  const negative = trimmed.startsWith("-");
  const unsigned = negative ? trimmed.slice(1) : trimmed;
  const [intPart, fracPart] = unsigned.split(".");
  const grouped = (intPart || "0").replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}${grouped}${fracPart !== undefined ? `.${fracPart}` : ""}`;
}

/** Remove trailing zeros after the decimal point: "92.58400" -> "92.584". */
export function trimZeros(value: string): string {
  if (!value.includes(".")) return value;
  return value.replace(/0+$/, "").replace(/\.$/, "");
}

/** Accepts "1,234.50" or " 1234.5 " and returns "1234.50" / "1234.5", or null if invalid. */
export function normalizeAmountInput(raw: string): string | null {
  const cleaned = raw.replace(/[,\s]/g, "");
  if (!/^\d{1,15}(\.\d{1,8})?$/.test(cleaned)) return null;
  if (/^0+(\.0*)?$/.test(cleaned)) return null; // zero is not a valid amount
  return cleaned;
}

/** A calendar date from the API ("2026-12-04") -> "4 Dec 2026", without timezone shifts. */
export function formatCalendarDate(isoDate: string): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Intl.DateTimeFormat(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(y, m - 1, d)));
}

/** An instant ("2026-12-06T10:15:00Z") -> local date and time. */
export function formatDateTime(isoDateTime: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(isoDateTime));
}

/** Today's date as YYYY-MM-DD in the user's local time zone. */
export function todayIso(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}
