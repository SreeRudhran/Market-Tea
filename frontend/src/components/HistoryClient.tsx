"use client";

import { useState } from "react";
import { Calendar } from "lucide-react";
import type { DailyReport, ReportListItem } from "@/lib/types";
import { fetchReportByDate } from "@/lib/api";
import { ReportView } from "./ReportView";

export function HistoryClient({
  items,
  initialReport,
}: {
  items: ReportListItem[];
  initialReport: DailyReport | null;
}) {
  const [selectedDate, setSelectedDate] = useState(initialReport?.date || items[0]?.date || "");
  const [report, setReport] = useState<DailyReport | null>(initialReport);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
      <div className="rounded-lg border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900/60">
        <h1 className="text-lg font-semibold">No historical reports yet</h1>
        <p className="mt-2 text-sm text-zinc-500">
          Run the seed script or trigger POST /api/reports/run to build reports.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 rounded-lg border border-zinc-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between dark:border-zinc-800 dark:bg-zinc-900/60">
        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4 text-zinc-500" />
          <h1 className="text-sm font-semibold">Report History</h1>
          <span className="text-xs text-zinc-500">({items.length} dates stored)</span>
        </div>

        <select
          aria-label="Select report date"
          value={selectedDate}
          onChange={(e) => loadDate(e.target.value)}
          className="rounded-md border border-zinc-300 bg-white px-3 py-1.5 font-mono text-sm text-zinc-900 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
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
        <div className="rounded-lg border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500 dark:border-zinc-800 dark:bg-zinc-900/60">
          Loading report for {selectedDate}...
        </div>
      )}

      {error && !loading && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {report && !loading && <ReportView report={report} />}

      {/* Past reports list */}
      <section className="overflow-hidden rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900/60">
        <div className="border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
          <h2 className="text-sm font-semibold">All available dates</h2>
        </div>
        <div className="max-h-72 overflow-y-auto divide-y divide-zinc-100 dark:divide-zinc-800/70">
          {items.map((item) => (
            <button
              key={item.date}
              type="button"
              onClick={() => loadDate(item.date)}
              className={`flex w-full items-center justify-between gap-4 px-4 py-2.5 text-left text-sm transition hover:bg-zinc-50 dark:hover:bg-zinc-800/40 ${
                selectedDate === item.date ? "bg-zinc-100 dark:bg-zinc-800/60" : ""
              }`}
            >
              <div className="min-w-0">
                <span className="font-mono text-xs font-medium">{item.date}</span>
                <p className="truncate text-xs text-zinc-500">{item.summary}</p>
              </div>
              <span className="shrink-0 rounded border border-zinc-200 px-2 py-0.5 text-[11px] text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
                {item.is_synthetic ? "Synthetic" : item.is_sample ? "Sample" : "Live"}
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
