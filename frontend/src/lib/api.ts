import type { BacktestResult, DailyReport, EvalResults, IndexHistory, PeriodPerformance, ReportListItem } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export async function fetchLatestReport(): Promise<DailyReport> {
  const res = await fetch(`${API_BASE}/api/reports/latest`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API error (${res.status})`);
  }
  return res.json();
}

export async function fetchReports(limit = 65): Promise<ReportListItem[]> {
  const res = await fetch(`${API_BASE}/api/reports?limit=${limit}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`API error (${res.status})`);
  }
  return res.json();
}

export async function fetchReportByDate(date: string): Promise<DailyReport> {
  const res = await fetch(`${API_BASE}/api/reports/${encodeURIComponent(date)}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API error (${res.status})`);
  }
  return res.json();
}

export async function fetchIndexHistory(symbol: string, days = 60): Promise<IndexHistory> {
  const res = await fetch(`${API_BASE}/api/indices/${encodeURIComponent(symbol)}/history?days=${days}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API error (${res.status})`);
  }
  return res.json();
}

export async function fetchBacktest(days = 60, lookback = 20): Promise<BacktestResult> {
  const res = await fetch(`${API_BASE}/api/backtest?strategy=top3_weekly&days=${days}&lookback=${lookback}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API error (${res.status})`);
  }
  return res.json();
}

export async function fetchLatestEvals(): Promise<EvalResults> {
  const res = await fetch(`${API_BASE}/api/evals/latest`, { cache: "no-store" });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API error (${res.status})`);
  }
  return res.json();
}

export async function fetchPeriodPerformance(range: "1w" | "1m" | "3m" | "6m" | "1y" | "all"): Promise<PeriodPerformance> {
  const res = await fetch(`${API_BASE}/api/performance?range=${encodeURIComponent(range)}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API error (${res.status})`);
  }
  return res.json();
}

export function fmtPct(value: number | null | undefined): string {
  if (value === null || value === undefined) return "Unavailable";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

export function fmtPp(value: number | null | undefined): string {
  if (value === null || value === undefined) return "N/A";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)} pp`;
}
