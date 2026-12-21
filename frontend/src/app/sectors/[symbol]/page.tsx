import Link from "next/link";
import { AlertTriangle, ArrowLeft } from "lucide-react";
import { fetchIndexHistory, fmtPct } from "@/lib/api";
import { SectorDetailChart, type NormalizedPoint } from "@/components/SectorDetailChart";

export const dynamic = "force-dynamic";

function buildNormalized(
  sectorPoints: { date: string; close: number | null }[],
  niftyPoints: { date: string; close: number | null }[]
): NormalizedPoint[] {
  const niftyByDate = new Map<string, number>();
  for (const p of niftyPoints) {
    if (p.close !== null) niftyByDate.set(p.date, p.close);
  }
  const pairs = sectorPoints
    .filter((p) => p.close !== null && niftyByDate.has(p.date))
    .map((p) => ({
      date: p.date,
      sectorClose: p.close as number,
      niftyClose: niftyByDate.get(p.date) as number,
    }));
  if (pairs.length === 0) return [];
  const baseSec = pairs[0].sectorClose;
  const baseNifty = pairs[0].niftyClose;
  return pairs.map((p) => ({
    date: p.date,
    sector: Number(((p.sectorClose / baseSec) * 100).toFixed(2)),
    nifty: Number(((p.niftyClose / baseNifty) * 100).toFixed(2)),
  }));
}

export default async function SectorDetailPage({
  params,
}: {
  params: { symbol: string };
}) {
  try {
    const [sector, nifty] = await Promise.all([
      fetchIndexHistory(params.symbol, 60),
      fetchIndexHistory("NIFTY_50", 60),
    ]);
    const normalized = buildNormalized(sector.points, nifty.points);
    const recent = [...sector.points].reverse().slice(0, 20);

    return (
      <div className="space-y-6">
        <div className="flex flex-col gap-2">
          <Link
            href="/"
            className="inline-flex w-fit items-center gap-1.5 text-xs text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Today
          </Link>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{sector.name}</h1>
            <span className="font-mono text-xs text-zinc-500">{sector.symbol}</span>
            {sector.is_synthetic && (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 text-xs font-medium text-amber-700 dark:text-amber-300">
                <AlertTriangle className="h-3 w-3" />
                Includes synthetic history
              </span>
            )}
          </div>
        </div>

        <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold">Normalized performance vs Nifty 50 (base = 100)</h2>
            <span className="text-xs text-zinc-500">Trailing 60 trading days</span>
          </div>
          <SectorDetailChart data={normalized} sectorName={sector.name} />
        </section>

        <section className="overflow-hidden rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900/60">
          <div className="border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
            <h2 className="text-sm font-semibold">Recent daily closes</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 bg-zinc-100 text-xs uppercase tracking-wider text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-2.5">Date</th>
                  <th className="px-4 py-2.5 text-right">Close</th>
                  <th className="px-4 py-2.5 text-right">% Change</th>
                  <th className="px-4 py-2.5">Data flag</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/70">
                {recent.map((p) => (
                  <tr key={p.date}>
                    <td className="px-4 py-2 font-mono text-xs">{p.date}</td>
                    <td className="px-4 py-2 text-right font-mono text-xs">
                      {p.close !== null ? p.close.toLocaleString("en-IN", { minimumFractionDigits: 2 }) : "—"}
                    </td>
                    <td
                      className={`px-4 py-2 text-right font-mono text-xs font-medium ${
                        p.pct_change === null
                          ? "text-zinc-400"
                          : p.pct_change >= 0
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-red-600 dark:text-red-400"
                      }`}
                    >
                      {fmtPct(p.pct_change)}
                    </td>
                    <td className="px-4 py-2 text-xs text-zinc-500">
                      {p.is_synthetic ? "Synthetic" : p.is_sample ? "Sample" : "Live"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    );
  } catch (err) {
    const message = err instanceof Error ? err.message : "Could not load sector history.";
    return (
      <div className="rounded-lg border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900/60">
        <h1 className="text-lg font-semibold">Sector unavailable</h1>
        <p className="mt-2 text-sm text-zinc-500">{message}</p>
        <Link href="/" className="mt-4 inline-block text-sm underline">
          Return to Today
        </Link>
      </div>
    );
  }
}
