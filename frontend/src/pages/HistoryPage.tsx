import { ArrowRight, History, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  clearHistory,
  HISTORY_LIMIT,
  KIND_LABEL,
  KIND_PATH,
  removeHistory,
  useHistory,
  type HistoryEntry,
  type HistoryKind,
} from "../lib/history";

const FILTERS: (HistoryKind | "all")[] = ["all", "convert", "tax", "duty", "compare"];

function dayLabel(iso: string): string {
  const d = new Date(iso);
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  if (d.toDateString() === today.toDateString()) return "Today";
  if (d.toDateString() === yesterday.toDateString()) return "Yesterday";
  return d.toLocaleDateString(undefined, { weekday: "long", year: "numeric", month: "long", day: "numeric" });
}

export function HistoryPage() {
  const entries = useHistory();
  const navigate = useNavigate();
  const [filter, setFilter] = useState<HistoryKind | "all">("all");

  const shown = filter === "all" ? entries : entries.filter((e) => e.kind === filter);
  const groups: { day: string; items: HistoryEntry[] }[] = [];
  for (const e of shown) {
    const day = dayLabel(e.at);
    const last = groups[groups.length - 1];
    if (last && last.day === day) last.items.push(e);
    else groups.push({ day, items: [e] });
  }

  const open = (e: HistoryEntry) => navigate(KIND_PATH[e.kind], { state: { restore: e.request, at: e.at } });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">History</h1>
          <p className="mt-1 max-w-2xl text-slate-600">
            Your past calculations, newest first. Each shows the result as it was at that time. Press{" "}
            <strong>Open</strong> to load the same inputs and calculate again with today's data.
          </p>
        </div>
        {entries.length > 0 && (
          <button
            type="button"
            className="btn-secondary flex items-center gap-1.5 text-red-700"
            onClick={() => {
              if (window.confirm(`Delete all ${entries.length} saved calculations from this browser? This cannot be undone.`)) {
                clearHistory();
              }
            }}
          >
            <Trash2 className="size-4" aria-hidden /> Clear all
          </button>
        )}
      </div>

      <p className="text-xs text-slate-500">
        Saved only in this browser (not sent to any server), up to the last {HISTORY_LIMIT} calculations. Clearing your
        browser data removes it.
      </p>

      <div role="tablist" aria-label="Filter by calculator" className="flex flex-wrap gap-2">
        {FILTERS.map((f) => {
          const count = f === "all" ? entries.length : entries.filter((e) => e.kind === f).length;
          return (
            <button
              key={f}
              type="button"
              role="tab"
              aria-selected={filter === f}
              onClick={() => setFilter(f)}
              className={`rounded-full border px-3 py-1 text-sm ${
                filter === f ? "border-blue-600 bg-blue-50 text-blue-800" : "border-slate-300 text-slate-700 hover:border-slate-400"
              }`}
            >
              {f === "all" ? "All" : KIND_LABEL[f]} <span className="text-slate-500 tabular-nums">({count})</span>
            </button>
          );
        })}
      </div>

      {shown.length === 0 ? (
        <div className="card flex flex-col items-center gap-2 p-10 text-center text-sm text-slate-500">
          <History className="size-6" aria-hidden />
          {entries.length === 0 ? (
            <>
              No calculations yet. Use the{" "}
              <span>
                <Link to="/" className="text-blue-700 hover:underline">Converter</Link>,{" "}
                <Link to="/tax" className="text-blue-700 hover:underline">Tax</Link>,{" "}
                <Link to="/import-duty" className="text-blue-700 hover:underline">Import duty</Link> or{" "}
                <Link to="/compare" className="text-blue-700 hover:underline">Compare</Link> page and your results will appear here.
              </span>
            </>
          ) : (
            "No calculations of this kind yet."
          )}
        </div>
      ) : (
        groups.map((g) => (
          <section key={g.day} aria-label={g.day}>
            <h2 className="mb-2 text-sm font-semibold text-slate-700">{g.day}</h2>
            <ul className="card divide-y divide-slate-100">
              {g.items.map((e) => (
                <li key={e.id} className="flex flex-wrap items-start gap-3 p-4">
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs font-medium text-slate-700">
                        {KIND_LABEL[e.kind]}
                      </span>
                      <span className="font-medium text-slate-900">{e.title}</span>
                      <span className="text-xs text-slate-500">
                        {new Date(e.at).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}
                      </span>
                    </p>
                    <p className="mt-1 text-sm text-slate-800 tabular-nums">{e.summary}</p>
                    {e.details.map((d) => (
                      <p key={d} className="text-xs text-slate-500">
                        {d}
                      </p>
                    ))}
                  </div>
                  <div className="flex items-center gap-1">
                    <button type="button" className="btn-secondary flex items-center gap-1 py-1.5 text-sm" onClick={() => open(e)}>
                      Open <ArrowRight className="size-3.5" aria-hidden />
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete ${e.title} from history`}
                      title="Delete"
                      className="grid size-9 place-items-center rounded-lg text-slate-500 hover:bg-red-50 hover:text-red-700"
                      onClick={() => removeHistory(e.id)}
                    >
                      <Trash2 className="size-4" aria-hidden />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}
