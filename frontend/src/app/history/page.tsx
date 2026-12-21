import { fetchPeriodPerformance, fetchReportByDate, fetchReports } from "@/lib/api";
import { HistoryClient } from "@/components/HistoryClient";

export const dynamic = "force-dynamic";

export default async function HistoryPage() {
  try {
    const [items, initialPerf] = await Promise.all([
      fetchReports(90),
      fetchPeriodPerformance("1m").catch(() => null),
    ]);
    const initialReport = items.length > 0 ? await fetchReportByDate(items[0].date) : null;
    return <HistoryClient items={items} initialReport={initialReport} initialPerf={initialPerf} />;
  } catch (err) {
    const message = err instanceof Error ? err.message : "Could not reach backend API.";
    return (
      <div className="rounded-xl border border-line bg-surface p-8 text-center">
        <h1 className="font-serif text-2xl font-normal text-ink">History unavailable</h1>
        <p className="mt-2 text-sm text-ink-muted">{message}</p>
      </div>
    );
  }
}
