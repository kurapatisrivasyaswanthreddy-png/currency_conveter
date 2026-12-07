import { CheckCircle2, CircleDashed, ExternalLink, Loader2, RefreshCw, ShieldCheck, TriangleAlert, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { ErrorAlert } from "../components/ErrorAlert";
import { api, isCancelled, type CheckResponse, type RuleFreshness, type SourcesResponse, type SourceStatus } from "../lib/api";
import { formatCalendarDate } from "../lib/format";

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString() : "never";
}

function StatusBadge({ status }: { status: SourceStatus["status"] }) {
  if (status === "ok")
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-teal-800">
        <CheckCircle2 className="size-3.5" aria-hidden /> Working
      </span>
    );
  if (status === "error")
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-red-700">
        <XCircle className="size-3.5" aria-hidden /> Last request failed
      </span>
    );
  return (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
      <CircleDashed className="size-3.5" aria-hidden /> Not used since start
    </span>
  );
}

export function TransparencyPage() {
  const [data, setData] = useState<SourcesResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [check, setCheck] = useState<CheckResponse | null>(null);
  const [checking, setChecking] = useState(false);
  const [checkError, setCheckError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    api
      .systemSources(controller.signal)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!isCancelled(err)) setError((err as Error).message);
      });
    return () => controller.abort();
  }, [attempt]);

  const runCheck = useCallback(async () => {
    setChecking(true);
    setCheckError(null);
    try {
      setCheck(await api.systemCheck());
      setAttempt((n) => n + 1); // refresh the request counters too
    } catch (err) {
      setCheckError((err as Error).message);
    } finally {
      setChecking(false);
    }
  }, []);

  const probe = (id: string) => check?.results.find((r) => r.id === id);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Transparency</h1>
        <p className="mt-1 max-w-2xl text-slate-600">
          Where every number comes from, whether each source is working, and how recently the stored tax rules were checked.
          Nothing on this page is estimated: it shows real requests and the dates the sources themselves return.
        </p>
      </div>

      {error && <ErrorAlert title="Could not load the source status" message={error} onRetry={() => setAttempt((n) => n + 1)} />}

      <section className="card p-5 sm:p-6" aria-labelledby="sources-heading">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="sources-heading" className="flex items-center gap-2 font-semibold text-slate-900">
            <ShieldCheck className="size-4 text-blue-700" aria-hidden />
            Live data sources
          </h2>
          <button type="button" className="btn-secondary flex items-center gap-1.5" onClick={runCheck} disabled={checking}>
            {checking ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <RefreshCw className="size-4" aria-hidden />}
            Check all sources now
          </button>
        </div>
        {checkError && <p className="mt-2 text-sm text-red-700">{checkError}</p>}
        {check && (
          <p className={`mt-3 text-sm ${check.all_ok ? "text-teal-800" : "text-amber-800"}`}>
            Checked {when(check.checked_at)}: {check.all_ok ? "every source answered." : "some sources did not answer."}
          </p>
        )}

        {!data && !error && (
          <p className="mt-4 flex items-center gap-2 text-sm text-slate-500">
            <Loader2 className="size-4 animate-spin" aria-hidden /> Loading…
          </p>
        )}

        {data && (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="border-b border-slate-200 text-xs text-slate-500">
                <tr>
                  <th className="py-2 pr-3 font-medium">Source</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 pr-3 font-medium">Last success</th>
                  <th className="py-2 pr-3 text-right font-medium">Requests / errors</th>
                  <th className="py-2 font-medium">Live check</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 align-top">
                {data.sources.map((s) => {
                  const p = probe(s.id);
                  return (
                    <tr key={s.id}>
                      <td className="py-3 pr-3">
                        <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-blue-700 hover:underline">
                          {s.name}
                          <ExternalLink className="size-3" aria-hidden />
                        </a>
                        <p className="text-xs text-slate-600">{s.used_for}</p>
                      </td>
                      <td className="py-3 pr-3">
                        <StatusBadge status={s.status} />
                        {s.last_error && s.status === "error" && <p className="text-xs text-red-700">{s.last_error}</p>}
                      </td>
                      <td className="py-3 pr-3 text-xs text-slate-700">
                        {when(s.last_success_at)}
                        {s.last_latency_ms !== null && <span className="block text-slate-500">{Math.round(s.last_latency_ms)} ms</span>}
                      </td>
                      <td className="py-3 pr-3 text-right tabular-nums text-slate-700">
                        {s.requests} / {s.errors}
                      </td>
                      <td className="py-3 text-xs">
                        {!p ? (
                          <span className="text-slate-400">not run</span>
                        ) : p.ok ? (
                          <>
                            <span className="text-slate-700">{p.detail}</span>
                            {p.freshness && (
                              <span
                                className={`mt-0.5 flex items-center gap-1 ${
                                  p.freshness === "current" ? "text-teal-800" : "text-amber-800"
                                }`}
                                title={p.freshness_rule ?? undefined}
                              >
                                {p.freshness === "current" ? (
                                  <CheckCircle2 className="size-3.5" aria-hidden />
                                ) : (
                                  <TriangleAlert className="size-3.5" aria-hidden />
                                )}
                                {p.age_days} day{p.age_days === 1 ? "" : "s"} old
                                {p.freshness === "older_than_expected" ? " (older than expected)" : ""}
                              </span>
                            )}
                            <span className="block text-slate-500">{Math.round(p.latency_ms)} ms</span>
                          </>
                        ) : (
                          <span className="text-red-700">{p.error}</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {data && (
          <ul className="mt-3 list-disc space-y-0.5 pl-5 text-xs text-slate-500">
            <li>Backend running since {when(data.backend_started_at)}.</li>
            {data.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
            {check?.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        )}
      </section>

      {data && (
        <section className="card p-5 sm:p-6" aria-labelledby="rules-heading">
          <h2 id="rules-heading" className="font-semibold text-slate-900">
            Stored tax rules
          </h2>
          <dl className="mt-3 grid gap-3 sm:grid-cols-4">
            <Stat label="Rules" value={String(data.tax_rules.rules)} sub={`${data.tax_rules.countries} countries`} />
            <Stat
              label="Due for re-check"
              value={String(data.tax_rules.stale_count)}
              sub={`older than ${data.tax_rules.review_after_days} days`}
              warn={data.tax_rules.stale_count > 0}
            />
            <Stat label="Oldest check" value={data.tax_rules.oldest_verified_on ? formatCalendarDate(data.tax_rules.oldest_verified_on) : "–"} />
            <Stat label="Newest check" value={data.tax_rules.newest_verified_on ? formatCalendarDate(data.tax_rules.newest_verified_on) : "–"} />
          </dl>
          <p className="mt-3 text-sm text-slate-600">{data.tax_rules.eu_note}</p>
          <p className="mt-1 text-xs text-slate-500">
            Seed data version <span className="font-mono" title={data.seed_version}>{data.seed_version.slice(0, 12)}</span>, loaded {when(data.seeded_at)}.
          </p>

          <RuleTable title="Due for re-check now" rows={data.tax_rules.stale} empty="No stored rule is overdue." />
          <RuleTable title="Due within 30 days" rows={data.tax_rules.due_within_30_days} empty="None." />
        </section>
      )}
    </div>
  );
}

function Stat({ label, value, sub, warn }: { label: string; value: string; sub?: string; warn?: boolean }) {
  return (
    <div className="rounded-xl border border-slate-200 px-3 py-2.5">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className={`text-xl font-semibold tabular-nums ${warn ? "text-amber-800" : "text-slate-900"}`}>{value}</dd>
      {sub && <dd className="text-xs text-slate-500">{sub}</dd>}
    </div>
  );
}

function RuleTable({ title, rows, empty }: { title: string; rows: RuleFreshness[]; empty: string }) {
  return (
    <div className="mt-5">
      <h3 className="text-sm font-semibold text-slate-900">
        {title} ({rows.length})
      </h3>
      {rows.length === 0 ? (
        <p className="mt-1 text-sm text-slate-500">{empty}</p>
      ) : (
        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="border-b border-slate-200 text-xs text-slate-500">
              <tr>
                <th className="py-1.5 pr-3 font-medium">Country</th>
                <th className="py-1.5 pr-3 font-medium">Checked</th>
                <th className="py-1.5 pr-3 font-medium">Re-check due</th>
                <th className="py-1.5 font-medium">Official source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => (
                <tr key={`${r.country}-${r.verified_on}-${r.tax_name}`}>
                  <td className="py-1.5 pr-3">
                    {r.name} <span className="text-xs text-slate-500">({r.tax_name})</span>
                  </td>
                  <td className="py-1.5 pr-3 tabular-nums">{formatCalendarDate(r.verified_on)}</td>
                  <td className="py-1.5 pr-3 tabular-nums">{formatCalendarDate(r.review_due_on)}</td>
                  <td className="py-1.5">
                    <a href={r.source_url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                      {r.source_name}
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
