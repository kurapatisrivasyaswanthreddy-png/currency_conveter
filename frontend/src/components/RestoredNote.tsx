import { History } from "lucide-react";

/** Shown when a page was opened from History: the inputs are back, the result must be recalculated. */
export function RestoredNote({ at, action }: { at: string; action: string }) {
  return (
    <p className="flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50 px-3 py-2.5 text-sm text-blue-900">
      <History className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>
        Inputs loaded from your history ({new Date(at).toLocaleString()}). Press <strong>{action}</strong> to calculate
        again with today's official data; rates may have changed since then.
      </span>
    </p>
  );
}
