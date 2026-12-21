"use client";

import { useState } from "react";
import Link from "next/link";
import { Check, Copy, AlertTriangle, ExternalLink, ShieldCheck, ShieldAlert } from "lucide-react";
import type { DailyReport, PeriodPerformance } from "@/lib/types";
import { fetchPeriodPerformance, fmtPct, fmtPp } from "@/lib/api";
import { SectorChart } from "./SectorChart";

const HOME_RANGES: { key: "1d" | "1w" | "1m" | "3m" | "6m" | "1y"; label: string }[] = [
  { key: "1d", label: "Today" },
  { key: "1w", label: "1W" },
  { key: "1m", label: "1M" },
  { key: "3m", label: "3M" },
  { key: "6m", label: "6M" },
  { key: "1y", label: "1Y" },
];

function moveColor(val: number | null | undefined): string {
  if (val === null || val === undefined) return "text-ink-soft";
  if (val > 0) return "text-market-up";
  if (val < 0) return "text-market-down";
  return "text-ink-body";
}

export function ReportView({ report }: { report: DailyReport }) {
  const [copied, setCopied] = useState(false);
  const [range, setRange] = useState<"1d" | "1w" | "1m" | "3m" | "6m" | "1y">("1d");
  const [periodData, setPeriodData] = useState<PeriodPerformance | null>(null);
  const [rangeLoading, setRangeLoading] = useState(false);

  const handleRangeChange = async (next: "1d" | "1w" | "1m" | "3m" | "6m" | "1y") => {
    setRange(next);
    if (next === "1d") return;
    setRangeLoading(true);
    try {
      const data = await fetchPeriodPerformance(next);
      setPeriodData(data);
    } finally {
      setRangeLoading(false);
    }
  };

  const handleCopy = async () => {
    await navigator.clipboard.writeText(report.digest_text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const available = report.rankings.filter((r) => r.pct_change !== null);
  const top5 = available.slice(0, 5);
  const bottom5 = [...available].reverse().slice(0, 5);
  const advancing = available.filter((r) => (r.pct_change ?? 0) > 0).length;
  const declining = available.filter((r) => (r.pct_change ?? 0) < 0).length;

  const chartRows =
    range === "1d"
      ? available.length > 10
        ? [...top5, ...[...bottom5].reverse()]
        : available
      : (() => {
          const periodAvail = (periodData?.sectors || [])
            .filter((s) => s.return_pct !== null)
            .map((s) => ({
              rank: s.rank,
              symbol: s.symbol,
              name: s.name,
              category: "sector" as const,
              mf_category: "",
              close: s.end_close,
              prev_close: s.start_close,
              pct_change: s.return_pct,
              relative_strength_pp: s.relative_strength_pp,
              status: "ok" as const,
              outlier_flags: [],
              source: "nse_archive",
              is_sample: false,
              is_synthetic: Boolean(periodData?.is_synthetic),
            }));
          const pTop5 = periodAvail.slice(0, 5);
          const pBot5 = [...periodAvail].reverse().slice(0, 5);
          return periodAvail.length > 10 ? [...pTop5, ...[...pBot5].reverse()] : periodAvail;
        })();

  const activeRangeLabel =
    HOME_RANGES.find((o) => o.key === range)?.label || "Today";

  return (
    <div className="space-y-8">
      {/* Editorial Masthead */}
      <div className="flex flex-col gap-5 border-b border-line pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-accent">
              Daily Briefing
            </span>
            {report.is_sample || report.is_synthetic ? (
              <span className="inline-flex items-center gap-1 rounded-full border border-accent-amber/50 bg-accent-amber/10 px-2.5 py-0.5 text-[11px] font-medium text-[#8a5b14] dark:text-accent-amber">
                <AlertTriangle className="h-3 w-3" />
                {report.is_synthetic ? "Synthetic demo data" : "Sample fallback data"}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-market-up/30 bg-market-up/10 px-2.5 py-0.5 text-[11px] font-medium text-market-up">
                <span className="h-1.5 w-1.5 rounded-full bg-market-up" />
                Live NSE close
              </span>
            )}
          </div>

          <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight text-ink sm:text-5xl">
            {report.display_date}
          </h1>

          {/* Structured editorial summary line */}
          <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm text-ink-body">
            {report.benchmark && (
              <span>
                Nifty 50 closed{" "}
                <strong className={`font-mono font-medium tabular-nums ${moveColor(report.benchmark.pct_change)}`}>
                  {fmtPct(report.benchmark.pct_change)}
                </strong>
              </span>
            )}
            {top5[0] && (
              <>
                <span className="text-ink-soft" aria-hidden="true">·</span>
                <span>
                  Led by{" "}
                  <Link href={`/sectors/${top5[0].symbol}`} className="font-medium text-ink underline-offset-4 hover:text-accent hover:underline">
                    {top5[0].name}
                  </Link>{" "}
                  <span className={`font-mono font-medium tabular-nums ${moveColor(top5[0].pct_change)}`}>
                    {fmtPct(top5[0].pct_change)}
                  </span>
                </span>
              </>
            )}
            {bottom5[0] && (
              <>
                <span className="text-ink-soft" aria-hidden="true">·</span>
                <span>
                  Dragged by{" "}
                  <Link href={`/sectors/${bottom5[0].symbol}`} className="font-medium text-ink underline-offset-4 hover:text-accent hover:underline">
                    {bottom5[0].name}
                  </Link>{" "}
                  <span className={`font-mono font-medium tabular-nums ${moveColor(bottom5[0].pct_change)}`}>
                    {fmtPct(bottom5[0].pct_change)}
                  </span>
                </span>
              </>
            )}
          </div>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex shrink-0 items-center gap-2 rounded-full bg-accent px-4 py-2 text-sm font-medium text-white transition hover:bg-accent-active"
        >
          {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
          {copied ? "Digest copied" : "Copy digest"}
        </button>
      </div>

      {/* Benchmark + Coverage + Market Breadth */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-line bg-surface p-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.12em] text-ink-muted">
            Nifty 50 Benchmark
          </div>
          <div className="mt-2 flex items-baseline gap-2.5">
            <span className="font-mono text-2xl font-medium tabular-nums text-ink">
              {report.benchmark?.close !== null && report.benchmark?.close !== undefined
                ? report.benchmark.close.toLocaleString("en-IN", { minimumFractionDigits: 2 })
                : "—"}
            </span>
            <span className={`font-mono text-sm font-medium tabular-nums ${moveColor(report.benchmark?.pct_change)}`}>
              {fmtPct(report.benchmark?.pct_change)}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-line bg-surface p-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.12em] text-ink-muted">
            Sector Coverage
          </div>
          <div className="mt-2 font-mono text-2xl font-medium tabular-nums text-ink">
            {report.available_count} / {report.available_count + report.unavailable_count}
          </div>
          <div className="mt-1 text-xs text-ink-muted">
            {report.unavailable_count > 0
              ? `${report.unavailable_count} unavailable (never fabricated)`
              : "All 20 NSE sector indices loaded"}
          </div>
        </div>

        <div className="rounded-xl border border-line bg-surface p-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.12em] text-ink-muted">
            Market Breadth
          </div>
          <div className="mt-2 flex items-baseline gap-3 font-mono text-lg font-medium tabular-nums">
            <span className="text-market-up">{advancing} up</span>
            <span className="text-ink-soft">/</span>
            <span className="text-market-down">{declining} down</span>
          </div>
          <div className="mt-1 text-xs text-ink-muted">
            {report.source === "nse_live" ? "Source: NSE India" : `Source: ${report.source}`}
          </div>
        </div>
      </div>

      {/* Top 5 / Bottom 5 Leaders */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-line bg-surface p-5">
          <h2 className="font-serif text-xl font-normal text-ink">Top 5 leading sectors</h2>
          <div className="mt-4 divide-y divide-line-soft">
            {top5.length === 0 && (
              <p className="py-2 text-sm text-ink-muted">No sector data available.</p>
            )}
            {top5.map((r, i) => (
              <div key={r.symbol} className="flex items-center justify-between py-2.5">
                <Link
                  href={`/sectors/${r.symbol}`}
                  className="text-sm font-medium text-ink transition hover:text-accent"
                >
                  <span className="mr-2 font-mono text-xs text-ink-soft">0{i + 1}</span>
                  {r.name}
                </Link>
                <div className="text-right font-mono text-sm tabular-nums">
                  <span className={`font-medium ${moveColor(r.pct_change)}`}>{fmtPct(r.pct_change)}</span>
                  <span className="ml-2 text-xs text-ink-muted">({fmtPp(r.relative_strength_pp)})</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-line bg-surface p-5">
          <h2 className="font-serif text-xl font-normal text-ink">Top 5 lagging sectors</h2>
          <div className="mt-4 divide-y divide-line-soft">
            {bottom5.length === 0 && (
              <p className="py-2 text-sm text-ink-muted">No sector data available.</p>
            )}
            {bottom5.map((r, i) => (
              <div key={r.symbol} className="flex items-center justify-between py-2.5">
                <Link
                  href={`/sectors/${r.symbol}`}
                  className="text-sm font-medium text-ink transition hover:text-accent"
                >
                  <span className="mr-2 font-mono text-xs text-ink-soft">0{i + 1}</span>
                  {r.name}
                </Link>
                <div className="text-right font-mono text-sm tabular-nums">
                  <span className={`font-medium ${moveColor(r.pct_change)}`}>{fmtPct(r.pct_change)}</span>
                  <span className="ml-2 text-xs text-ink-muted">({fmtPp(r.relative_strength_pp)})</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bar Chart (Top 5 vs Bottom 5) + Unified Timeframe Filter */}
      <section className="rounded-xl border border-line bg-surface p-5 sm:p-6">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-serif text-xl font-normal text-ink">
              Top 5 vs bottom 5 sector moves
            </h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              {range === "1d"
                ? "Daily % change · Controls chart and ranking table below"
                : periodData
                ? `${periodData.label} return (${periodData.start_date} to ${periodData.end_date}) · Nifty 50: ${fmtPct(periodData.benchmark_return_pct)}`
                : `Loading ${activeRangeLabel} performance...`}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1 rounded-full border border-line bg-surface-soft p-1">
            {HOME_RANGES.map((opt) => (
              <button
                key={opt.key}
                type="button"
                onClick={() => handleRangeChange(opt.key)}
                className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                  range === opt.key
                    ? "bg-accent text-white"
                    : "text-ink-muted hover:text-ink"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <div className={rangeLoading ? "opacity-60 transition" : "transition"}>
          <SectorChart rows={chartRows} />
        </div>
      </section>

      {/* Full Ranked Table (synced with filter above) */}
      <section className="overflow-hidden rounded-xl border border-line bg-surface">
        <div className="flex items-baseline justify-between border-b border-line px-5 py-4">
          <div>
            <h2 className="font-serif text-xl font-normal text-ink">
              Full sector ranking ({activeRangeLabel})
            </h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              {range === "1d"
                ? "Daily move · Click a sector for 60-day history"
                : periodData
                ? `${periodData.label}: ${periodData.start_date} to ${periodData.end_date} (${periodData.trading_days} trading days)`
                : "Click a sector for history"}
            </p>
          </div>
        </div>
        <div className={`max-h-[580px] overflow-x-auto overflow-y-auto ${rangeLoading ? "opacity-60" : ""}`}>
          {range === "1d" ? (
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 z-10 border-b border-line bg-surface-soft text-[11px] font-medium uppercase tracking-[0.1em] text-ink-muted">
                <tr>
                  <th className="px-5 py-3">Rank</th>
                  <th className="px-5 py-3">Sector</th>
                  <th className="px-5 py-3 text-right">Close</th>
                  <th className="px-5 py-3 text-right">% Change</th>
                  <th className="px-5 py-3 text-right">vs Nifty 50</th>
                  <th className="px-5 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line-soft">
                {report.rankings.map((r) => (
                  <tr key={r.symbol} className="transition hover:bg-surface-soft/60">
                    <td className="px-5 py-3 font-mono text-xs tabular-nums text-ink-soft">
                      {r.rank ?? "—"}
                    </td>
                    <td className="px-5 py-3 font-medium text-ink">
                      <Link
                        href={`/sectors/${r.symbol}`}
                        className="underline-offset-4 hover:text-accent hover:underline"
                      >
                        {r.name}
                      </Link>
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs tabular-nums text-ink-body">
                      {r.close !== null ? r.close.toLocaleString("en-IN", { minimumFractionDigits: 2 }) : "—"}
                    </td>
                    <td className={`px-5 py-3 text-right font-mono font-medium tabular-nums ${moveColor(r.pct_change)}`}>
                      {fmtPct(r.pct_change)}
                    </td>
                    <td className={`px-5 py-3 text-right font-mono text-xs tabular-nums ${moveColor(r.relative_strength_pp)}`}>
                      {fmtPp(r.relative_strength_pp)}
                    </td>
                    <td className="px-5 py-3 text-xs">
                      {r.status === "ok" ? (
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            r.outlier_flags.includes("rs_outlier")
                              ? "bg-accent/15 text-accent-active dark:text-accent"
                              : "bg-surface-card text-ink-body"
                          }`}
                        >
                          {r.outlier_flags.includes("rs_outlier") ? "Outlier" : "OK"}
                        </span>
                      ) : (
                        <span className="text-ink-soft">Unavailable</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 z-10 border-b border-line bg-surface-soft text-[11px] font-medium uppercase tracking-[0.1em] text-ink-muted">
                <tr>
                  <th className="px-5 py-3">Rank</th>
                  <th className="px-5 py-3">Sector (High → Low)</th>
                  <th className="px-5 py-3 text-right">Return</th>
                  <th className="px-5 py-3 text-right">vs Nifty 50</th>
                  <th className="px-5 py-3 text-right">Days</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line-soft">
                {(periodData?.sectors || []).map((s) => (
                  <tr key={s.symbol} className="transition hover:bg-surface-soft/60">
                    <td className="px-5 py-3 font-mono text-xs tabular-nums text-ink-soft">
                      {s.rank ?? "—"}
                    </td>
                    <td className="px-5 py-3 font-medium text-ink">
                      <Link
                        href={`/sectors/${s.symbol}`}
                        className="underline-offset-4 hover:text-accent hover:underline"
                      >
                        {s.name}
                      </Link>
                    </td>
                    <td className={`px-5 py-3 text-right font-mono font-medium tabular-nums ${moveColor(s.return_pct)}`}>
                      {fmtPct(s.return_pct)}
                    </td>
                    <td className={`px-5 py-3 text-right font-mono text-xs tabular-nums ${moveColor(s.relative_strength_pp)}`}>
                      {fmtPp(s.relative_strength_pp)}
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs tabular-nums text-ink-muted">
                      {s.trading_days}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {/* Cited Explanations */}
      <section className="rounded-xl border border-line bg-surface p-5 sm:p-6">
        <div className="mb-4 flex items-baseline justify-between">
          <h2 className="font-serif text-xl font-normal text-ink">Why sectors moved</h2>
          <span className="text-xs text-ink-muted">Today&apos;s session · Citation guardrail active</span>
        </div>

        {report.explanations.length === 0 ? (
          <div className="rounded-lg border border-dashed border-line bg-surface-soft/60 p-4 text-sm text-ink-muted">
            No outlier explanations generated for this snapshot yet. Run{" "}
            <span className="font-mono text-xs text-ink">POST /api/reports/run</span> with{" "}
            <span className="font-mono text-xs text-ink">RSS_FEEDS</span> configured to attach
            cited same-day sources.
          </div>
        ) : (() => {
          const cited = report.explanations.filter((e) => e.citations.length > 0);
          const uncited = report.explanations.filter((e) => e.citations.length === 0);
          const cleanText = (txt: string) =>
            txt.replace(/\s*\(https?:\/\/[^\s)]+\)/g, "").replace(/\s+https?:\/\/\S+/g, "").trim();

          return (
            <div className="space-y-4">
              {cited.length > 0 && (
                <div className={`grid grid-cols-1 gap-4 ${cited.length > 1 ? "md:grid-cols-2" : ""}`}>
                  {cited.map((exp) => (
                    <article
                      key={exp.symbol}
                      className="flex flex-col justify-between rounded-xl border border-line bg-canvas p-5"
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <span className="text-[11px] font-medium uppercase tracking-[0.1em] text-ink-muted">
                            {exp.sector}
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
                              exp.citation_check_passed
                                ? "bg-market-up/10 text-market-up"
                                : "bg-accent-amber/15 text-[#8a5b14] dark:text-accent-amber"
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
                        <p className="mt-2.5 text-sm leading-relaxed text-ink-body">
                          {cleanText(exp.explanation)}
                        </p>
                        {exp.guardrail_note && (
                          <p className="mt-2 text-xs text-[#8a5b14] dark:text-accent-amber">
                            {exp.guardrail_note}
                          </p>
                        )}
                      </div>

                      <div className="mt-4 flex flex-wrap gap-2 border-t border-line-soft pt-3">
                        {exp.citations.map((c, idx) => (
                          <a
                            key={`${c.url}-${idx}`}
                            href={c.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-full border border-line bg-surface px-2.5 py-0.5 text-xs text-ink-body transition hover:border-accent hover:text-accent"
                          >
                            <span>{c.source}</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        ))}
                      </div>
                    </article>
                  ))}
                </div>
              )}

              {uncited.length > 0 && (
                <p className="rounded-lg border border-line-soft bg-surface-soft/60 px-4 py-2.5 text-xs text-ink-muted">
                  No reliable same-day news source found for:{" "}
                  <span className="font-medium text-ink-body">
                    {uncited.map((e) => e.sector).join(", ")}
                  </span>
                  . (Market Tea omits uncited explanations instead of guessing.)
                </p>
              )}
            </div>
          );
        })()}
      </section>

      {/* Mutual-fund lens */}
      <section className="rounded-xl border border-line bg-surface-soft p-5 sm:p-6">
        <div className="flex items-baseline justify-between">
          <h2 className="font-serif text-xl font-normal text-ink">Mutual-fund category lens</h2>
          <span className="text-xs text-ink-muted">Today&apos;s session</span>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-5 text-sm sm:grid-cols-2">
          <div>
            <div className="text-[11px] font-medium uppercase tracking-[0.1em] text-market-up">
              Generally helped by today&apos;s index moves
            </div>
            <p className="mt-1.5 leading-relaxed text-ink-body">
              {report.mutual_fund_lens.helped.length > 0
                ? report.mutual_fund_lens.helped.join(", ")
                : "None in available data."}
            </p>
          </div>
          <div>
            <div className="text-[11px] font-medium uppercase tracking-[0.1em] text-market-down">
              Generally hurt by today&apos;s index moves
            </div>
            <p className="mt-1.5 leading-relaxed text-ink-body">
              {report.mutual_fund_lens.hurt.length > 0
                ? report.mutual_fund_lens.hurt.join(", ")
                : "None in available data."}
            </p>
          </div>
        </div>
        <p className="mt-4 border-t border-line pt-3 text-xs text-ink-muted">
          {report.mutual_fund_lens.disclaimer}
        </p>
      </section>
    </div>
  );
}
