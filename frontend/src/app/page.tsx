import { fetchLatestReport } from "@/lib/api";
import { ReportView } from "@/components/ReportView";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  try {
    const report = await fetchLatestReport();
    return <ReportView report={report} />;
  } catch (err) {
    const message = err instanceof Error ? err.message : "Could not reach backend API.";
    return (
      <div className="rounded-lg border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900/60">
        <h1 className="text-lg font-semibold">No report loaded yet</h1>
        <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">{message}</p>
        <p className="mt-4 font-mono text-xs text-zinc-500">
          Seed sample data: python -m backend.app.seed
        </p>
      </div>
    );
  }
}
