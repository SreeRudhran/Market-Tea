import type { DailyReport } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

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

export function fmtPct(value: number | null | undefined): string {
  if (value === null || value === undefined) return "Unavailable";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

export function fmtPp(value: number | null | undefined): string {
  if (value === null || value === undefined) return "N/A";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)} pp`;
}
