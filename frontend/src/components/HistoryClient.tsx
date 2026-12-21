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
      <div className="rounded-xl border border-line bg-surface p-8 text-center">
        <h1 className="font-serif text-2xl font-normal text-ink">No historical reports yet</h1>
        <p className="mt-2 text-sm text-ink-muted">
          Run the seed script or trigger POST /api/reports/run to build reports.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2.5">
          <Calendar className="h-4 w-4 text-accent" />
          <h1 className="font-serif text-lg font-normal text-ink">Archive</h1>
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

      <section className="overflow-hidden rounded-xl border border-line bg-surface">
        <div className="border-b border-line px-5 py-4">
          <h2 className="font-serif text-xl font-normal text-ink">All stored briefings</h2>
        </div>
        <div className="max-h-72 overflow-y-auto divide-y divide-line-soft">
          {items.map((item) => (
            <button
              key={item.date}
              type="button"
              onClick={() => loadDate(item.date)}
              className={`flex w-full items-center justify-between gap-4 px-5 py-3 text-left text-sm transition hover:bg-surface-soft ${
                selectedDate === item.date ? "bg-surface-card" : ""
              }`}
            >
              <div className="min-w-0">
                <span className="font-mono text-xs font-medium text-ink">{item.date}</span>
                <p className="truncate text-xs text-ink-muted">{item.summary}</p>
              </div>
              <span className="shrink-0 rounded-full border border-line bg-canvas px-2.5 py-0.5 text-[11px] text-ink-muted">
                {item.is_synthetic ? "Synthetic" : item.is_sample ? "Sample" : "Live"}
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
