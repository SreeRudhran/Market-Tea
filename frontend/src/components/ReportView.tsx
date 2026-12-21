"use client";

import { useState } from "react";
import Link from "next/link";
import { Check, Copy, AlertTriangle, ExternalLink, ShieldCheck, ShieldAlert } from "lucide-react";
import type { DailyReport } from "@/lib/types";
import { fmtPct, fmtPp } from "@/lib/api";
import { SectorChart } from "./SectorChart";

function moveColor(val: number | null | undefined): string {
  if (val === null || val === undefined) return "text-zinc-400 dark:text-zinc-500";
  if (val > 0) return "text-emerald-600 dark:text-emerald-400";
  if (val < 0) return "text-red-600 dark:text-red-400";
  return "text-zinc-600 dark:text-zinc-300";
}

export function ReportView({ report }: { report: DailyReport }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(report.digest_text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{report.display_date}</h1>
            {(report.is_sample || report.is_synthetic) && (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 text-xs font-medium text-amber-700 dark:text-amber-300">
                <AlertTriangle className="h-3 w-3" />
                {report.is_synthetic ? "Synthetic demo data" : "Sample verified data"}
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">{report.summary}</p>
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex shrink-0 items-center gap-2 rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-sm font-medium text-zinc-800 transition hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
        >
          {copied ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
          {copied ? "Digest copied" : "Copy digest"}
        </button>
      </div>

      {/* Benchmark + Coverage */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
          <div className="text-xs uppercase tracking-wider text-zinc-500">Nifty 50 Benchmark</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-mono text-xl font-semibold">
              {report.benchmark?.close !== null && report.benchmark?.close !== undefined
                ? report.benchmark.close.toLocaleString("en-IN", { minimumFractionDigits: 2 })
                : "Unavailable"}
            </span>
            <span className={`font-mono text-sm font-medium ${moveColor(report.benchmark?.pct_change)}`}>
              {fmtPct(report.benchmark?.pct_change)}
            </span>
          </div>
        </div>
        <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
          <div className="text-xs uppercase tracking-wider text-zinc-500">Sectors Reported</div>
          <div className="mt-1 font-mono text-xl font-semibold">
            {report.available_count} / {report.available_count + report.unavailable_count}
          </div>
          <div className="text-xs text-zinc-500">
            {report.unavailable_count > 0
              ? `${report.unavailable_count} marked unavailable (never fabricated)`
              : "All 20 sectors populated"}
          </div>
        </div>
        <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
          <div className="text-xs uppercase tracking-wider text-zinc-500">Source</div>
          <div className="mt-1 font-mono text-sm font-medium">{report.source}</div>
          <div className="text-xs text-zinc-500">Outlier rule: |RS| &gt;= 1.00 pp</div>
        </div>
      </div>

      {/* Top 3 / Bottom 3 */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Top sectors</h2>
          <div className="mt-3 space-y-2">
            {report.top3.length === 0 && (
              <p className="text-sm text-zinc-500">No sector data available.</p>
            )}
            {report.top3.map((r, i) => (
              <div
                key={r.symbol}
                className="flex items-center justify-between rounded-md border border-zinc-100 px-3 py-2 dark:border-zinc-800"
              >
                <span className="text-sm font-medium">
                  {i + 1}. {r.name}
                </span>
                <div className="text-right font-mono text-sm">
                  <span className={moveColor(r.pct_change)}>{fmtPct(r.pct_change)}</span>
                  <span className="ml-2 text-xs text-zinc-500">
                    ({fmtPp(r.relative_strength_pp)})
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Bottom sectors</h2>
          <div className="mt-3 space-y-2">
            {report.bottom3.length === 0 && (
              <p className="text-sm text-zinc-500">No sector data available.</p>
            )}
            {report.bottom3.map((r, i) => (
              <div
                key={r.symbol}
                className="flex items-center justify-between rounded-md border border-zinc-100 px-3 py-2 dark:border-zinc-800"
              >
                <span className="text-sm font-medium">
                  {i + 1}. {r.name}
                </span>
                <div className="text-right font-mono text-sm">
                  <span className={moveColor(r.pct_change)}>{fmtPct(r.pct_change)}</span>
                  <span className="ml-2 text-xs text-zinc-500">
                    ({fmtPp(r.relative_strength_pp)})
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bar Chart */}
      <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Daily % change by sector</h2>
          <span className="text-xs text-zinc-500">Available sectors only</span>
        </div>
        <SectorChart rows={report.rankings} />
      </section>

      {/* Ranked Table */}
      <section className="overflow-hidden rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900/60">
        <div className="border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
          <h2 className="text-sm font-semibold">Full sector ranking (best to worst)</h2>
        </div>
        <div className="max-h-[520px] overflow-x-auto overflow-y-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 z-10 border-b border-zinc-200 bg-zinc-100 text-xs uppercase tracking-wider text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400">
              <tr>
                <th className="px-4 py-2.5">Rank</th>
                <th className="px-4 py-2.5">Sector</th>
                <th className="px-4 py-2.5 text-right">Close</th>
                <th className="px-4 py-2.5 text-right">% Change</th>
                <th className="px-4 py-2.5 text-right">vs Nifty 50</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/70">
              {report.rankings.map((r) => (
                <tr key={r.symbol} className="hover:bg-zinc-50 dark:hover:bg-zinc-800/40">
                  <td className="px-4 py-2.5 font-mono text-xs text-zinc-500">
                    {r.rank ?? "-"}
                  </td>
                  <td className="px-4 py-2.5 font-medium">
                    <Link
                      href={`/sectors/${r.symbol}`}
                      className="hover:underline underline-offset-2"
                    >
                      {r.name}
                    </Link>
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs text-zinc-600 dark:text-zinc-300">
                    {r.close !== null ? r.close.toLocaleString("en-IN", { minimumFractionDigits: 2 }) : "—"}
                  </td>
                  <td className={`px-4 py-2.5 text-right font-mono font-medium ${moveColor(r.pct_change)}`}>
                    {fmtPct(r.pct_change)}
                  </td>
                  <td className={`px-4 py-2.5 text-right font-mono text-xs ${moveColor(r.relative_strength_pp)}`}>
                    {fmtPp(r.relative_strength_pp)}
                  </td>
                  <td className="px-4 py-2.5 text-xs">
                    {r.status === "ok" ? (
                      <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                        {r.outlier_flags.includes("rs_outlier") ? "Outlier" : "OK"}
                      </span>
                    ) : (
                      <span className="text-zinc-400">Unavailable</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Cited Explanations */}
      <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Why sectors moved (cited sources)</h2>
          <span className="text-xs text-zinc-500">Guardrail verified</span>
        </div>

        {report.explanations.length === 0 ? (
          <p className="text-sm text-zinc-500">
            No outlier explanations generated yet. Run the pipeline via POST /api/reports/run
            with RSS feeds configured to fetch cited same-day coverage.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {report.explanations.map((exp) => (
              <article
                key={exp.symbol}
                className="flex flex-col justify-between rounded-md border border-zinc-200 p-3.5 dark:border-zinc-800"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                      {exp.sector}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        exp.citation_check_passed
                          ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                          : "bg-amber-500/10 text-amber-700 dark:text-amber-300"
                      }`}
                    >
                      {exp.citation_check_passed ? (
                        <ShieldCheck className="h-3 w-3" />
                      ) : (
                        <ShieldAlert className="h-3 w-3" />
                      )}
                      {exp.confidence}
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm leading-relaxed text-zinc-800 dark:text-zinc-200">
                    {exp.explanation}
                  </p>
                  {exp.guardrail_note && (
                    <p className="mt-1.5 text-[11px] text-amber-600 dark:text-amber-400">
                      {exp.guardrail_note}
                    </p>
                  )}
                </div>

                {exp.citations.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2 border-t border-zinc-100 pt-2.5 dark:border-zinc-800">
                    {exp.citations.map((c, idx) => (
                      <a
                        key={`${c.url}-${idx}`}
                        href={c.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded border border-zinc-200 px-2 py-0.5 text-xs text-zinc-700 transition hover:bg-zinc-100 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
                      >
                        <span>{c.source}</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    ))}
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Mutual-fund lens */}
      <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
        <h2 className="text-sm font-semibold">Mutual-fund category lens</h2>
        <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2 text-sm">
          <div>
            <div className="text-xs uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
              Generally helped by today&apos;s index moves
            </div>
            <p className="mt-1 text-zinc-700 dark:text-zinc-300">
              {report.mutual_fund_lens.helped.length > 0
                ? report.mutual_fund_lens.helped.join(", ")
                : "None in available data."}
            </p>
          </div>
          <div>
            <div className="text-xs uppercase tracking-wider text-red-600 dark:text-red-400">
              Generally hurt by today&apos;s index moves
            </div>
            <p className="mt-1 text-zinc-700 dark:text-zinc-300">
              {report.mutual_fund_lens.hurt.length > 0
                ? report.mutual_fund_lens.hurt.join(", ")
                : "None in available data."}
            </p>
          </div>
        </div>
        <p className="mt-3 border-t border-zinc-100 pt-2.5 text-xs text-zinc-500 dark:border-zinc-800">
          {report.mutual_fund_lens.disclaimer}
        </p>
      </section>
    </div>
  );
}
