"use client";

import { useState } from "react";
import Link from "next/link";
import { Calendar, AlertTriangle } from "lucide-react";
import type { DailyReport, PeriodPerformance, ReportListItem } from "@/lib/types";
import { fetchPeriodPerformance, fetchReportByDate, fmtPct, fmtPp } from "@/lib/api";
import { ReportView } from "./ReportView";

const RANGES: { key: "1w" | "1m" | "3m" | "6m" | "1y"; label: string }[] = [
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

export function HistoryClient({
  items,
  initialReport,
  initialPerf,
}: {
  items: ReportListItem[];
  initialReport: DailyReport | null;
  initialPerf: PeriodPerformance | null;
}) {
  const [activeRange, setActiveRange] = useState<"1w" | "1m" | "3m" | "6m" | "1y">("1m");
  const [perf, setPerf] = useState<PeriodPerformance | null>(initialPerf);
  const [perfLoading, setPerfLoading] = useState(false);

  const [selectedDate, setSelectedDate] = useState(initialReport?.date || items[0]?.date || "");
  const [report, setReport] = useState<DailyReport | null>(initialReport);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadRange = async (key: "1w" | "1m" | "3m" | "6m" | "1y") => {
    setActiveRange(key);
    setPerfLoading(true);
    try {
      const data = await fetchPeriodPerformance(key);
      setPerf(data);
    } finally {
      setPerfLoading(false);
    }
  };

  const loadDate = async (date: string) => {
    setSelectedDate(date);
    setLoading(true);
    setError(null);
    try {
      const data = await fetchReportByDate(date);
      setReport(data);
    } catch (err) {
      setReport(null);
      setError(err instanceof Error ? err.message : "Failed to load report.");
    } finally {
      setLoading(false);
    }
  };

  if (items.length === 0) {
    return (
      <div className="rounded-xl border border-line bg-surface p-8 text-center">
        <h1 className="font-serif text-2xl font-normal text-ink">No historical reports yet</h1>
        <p className="mt-2 text-sm text-ink-muted">
          Run the backfill or trigger POST /api/reports/run to load real NSE trading days.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Period Leaderboard (Top 20 High -> Low) */}
      <section className="overflow-hidden rounded-xl border border-line bg-surface">
        <div className="flex flex-col gap-3 border-b border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="font-serif text-2xl font-normal text-ink">
                Sector performance ranking
              </h1>
              {perf && !perf.is_synthetic && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-market-up/30 bg-market-up/10 px-2.5 py-0.5 text-[11px] font-medium text-market-up">
                  <span className="h-1.5 w-1.5 rounded-full bg-market-up" />
                  Original NSE data
                </span>
              )}
              {perf?.is_synthetic && (
                <span className="inline-flex items-center gap-1 rounded-full border border-accent-amber/50 bg-accent-amber/10 px-2.5 py-0.5 text-[11px] font-medium text-[#8a5b14] dark:text-accent-amber">
                  <AlertTriangle className="h-3 w-3" />
                  Synthetic
                </span>
              )}
            </div>
            {perf && (
              <p className="mt-1 text-xs text-ink-muted">
                {perf.label}: <span className="font-mono">{perf.start_date}</span> to{" "}
                <span className="font-mono">{perf.end_date}</span> ({perf.trading_days} trading days)
                {" · "}Nifty 50:{" "}
                <span className={`font-mono font-medium ${moveColor(perf.benchmark_return_pct)}`}>
                  {fmtPct(perf.benchmark_return_pct)}
                </span>
              </p>
            )}
          </div>

          <div className="flex items-center gap-1 rounded-full border border-line bg-surface-soft p-1">
            {RANGES.map((r) => (
              <button
                key={r.key}
                type="button"
                onClick={() => loadRange(r.key)}
                className={`rounded-full px-3.5 py-1 text-xs font-medium transition ${
                  activeRange === r.key
                    ? "bg-accent text-white"
                    : "text-ink-muted hover:text-ink"
                }`}
              >
                {r.label}
              </button>
            ))}
          </div>
        </div>

        <div className={`max-h-[480px] overflow-x-auto overflow-y-auto ${perfLoading ? "opacity-60" : ""}`}>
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
              {(perf?.sectors || []).map((s) => (
                <tr key={s.symbol} className="transition hover:bg-surface-soft/60">
                  <td className="px-5 py-2.5 font-mono text-xs tabular-nums text-ink-soft">
                    {s.rank ?? "—"}
                  </td>
                  <td className="px-5 py-2.5 font-medium text-ink">
                    <Link
                      href={`/sectors/${s.symbol}`}
                      className="underline-offset-4 hover:text-accent hover:underline"
                    >
                      {s.name}
                    </Link>
                  </td>
                  <td className={`px-5 py-2.5 text-right font-mono font-medium tabular-nums ${moveColor(s.return_pct)}`}>
                    {fmtPct(s.return_pct)}
                  </td>
                  <td className={`px-5 py-2.5 text-right font-mono text-xs tabular-nums ${moveColor(s.relative_strength_pp)}`}>
                    {fmtPp(s.relative_strength_pp)}
                  </td>
                  <td className="px-5 py-2.5 text-right font-mono text-xs tabular-nums text-ink-muted">
                    {s.trading_days}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Single-day Archive Picker */}
      <div className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2.5">
          <Calendar className="h-4 w-4 text-accent" />
          <h2 className="font-serif text-lg font-normal text-ink">Daily Briefing Archive</h2>
          <span className="text-xs text-ink-muted">({items.length} trading days)</span>
        </div>

        <select
          aria-label="Select report date"
          value={selectedDate}
          onChange={(e) => loadDate(e.target.value)}
          className="rounded-lg border border-line bg-canvas px-3 py-1.5 font-mono text-sm text-ink focus:border-accent focus:outline-none"
        >
          {items.map((item) => (
            <option key={item.date} value={item.date}>
              {item.date}
              {item.is_synthetic ? " (synthetic)" : item.is_sample ? " (sample)" : ""}
            </option>
          ))}
        </select>
      </div>

      {loading && (
        <div className="rounded-xl border border-line bg-surface p-8 text-center text-sm text-ink-muted">
          Loading report for {selectedDate}...
        </div>
      )}

      {error && !loading && (
        <div className="rounded-xl border border-market-down/30 bg-market-down/10 p-4 text-sm text-market-down">
          {error}
        </div>
      )}

      {report && !loading && <ReportView report={report} />}
    </div>
  );
}
