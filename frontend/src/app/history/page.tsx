import { fetchReportByDate, fetchReports } from "@/lib/api";
import { HistoryClient } from "@/components/HistoryClient";

export const dynamic = "force-dynamic";

export default async function HistoryPage() {
  try {
    const items = await fetchReports(65);
    const initialReport = items.length > 0 ? await fetchReportByDate(items[0].date) : null;
    return <HistoryClient items={items} initialReport={initialReport} />;
  } catch (err) {
    const message = err instanceof Error ? err.message : "Could not reach backend API.";
    return (
      <div className="rounded-lg border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900/60">
        <h1 className="text-lg font-semibold">History unavailable</h1>
        <p className="mt-2 text-sm text-zinc-500">{message}</p>
      </div>
    );
  }
}
