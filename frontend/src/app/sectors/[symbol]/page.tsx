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
      <div className="space-y-8">
        <div className="border-b border-line pb-5">
          <Link
            href="/"
            className="inline-flex w-fit items-center gap-1.5 text-xs text-ink-muted transition hover:text-accent"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Today
          </Link>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <h1 className="font-serif text-4xl font-normal tracking-tight text-ink">
              {sector.name}
            </h1>
            <span className="font-mono text-xs text-ink-soft">{sector.symbol}</span>
            {sector.is_synthetic && (
              <span className="inline-flex items-center gap-1 rounded-full border border-accent-amber/50 bg-accent-amber/10 px-2.5 py-0.5 text-[11px] font-medium text-[#8a5b14] dark:text-accent-amber">
                <AlertTriangle className="h-3 w-3" />
                Includes synthetic history
              </span>
            )}
          </div>
        </div>

        <section className="rounded-xl border border-line bg-surface p-5 sm:p-6">
          <div className="mb-4 flex items-baseline justify-between">
            <h2 className="font-serif text-xl font-normal text-ink">
              Normalized vs Nifty 50 (base = 100)
            </h2>
            <span className="text-xs text-ink-muted">Trailing 60 trading days</span>
          </div>
          <SectorDetailChart data={normalized} sectorName={sector.name} />
        </section>

        <section className="overflow-hidden rounded-xl border border-line bg-surface">
          <div className="border-b border-line px-5 py-4">
            <h2 className="font-serif text-xl font-normal text-ink">Recent daily closes</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-surface-soft text-[11px] font-medium uppercase tracking-[0.1em] text-ink-muted">
                <tr>
                  <th className="px-5 py-3">Date</th>
                  <th className="px-5 py-3 text-right">Close</th>
                  <th className="px-5 py-3 text-right">% Change</th>
                  <th className="px-5 py-3">Source flag</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line-soft">
                {recent.map((p) => (
                  <tr key={p.date} className="hover:bg-surface-soft/60">
                    <td className="px-5 py-2.5 font-mono text-xs tabular-nums text-ink">{p.date}</td>
                    <td className="px-5 py-2.5 text-right font-mono text-xs tabular-nums text-ink-body">
                      {p.close !== null ? p.close.toLocaleString("en-IN", { minimumFractionDigits: 2 }) : "—"}
                    </td>
                    <td
                      className={`px-5 py-2.5 text-right font-mono text-xs font-medium tabular-nums ${
                        p.pct_change === null
                          ? "text-ink-soft"
                          : p.pct_change >= 0
                          ? "text-market-up"
                          : "text-market-down"
                      }`}
                    >
                      {fmtPct(p.pct_change)}
                    </td>
                    <td className="px-5 py-2.5 text-xs text-ink-muted">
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
      <div className="rounded-xl border border-line bg-surface p-8 text-center">
        <h1 className="font-serif text-2xl font-normal text-ink">Sector unavailable</h1>
        <p className="mt-2 text-sm text-ink-muted">{message}</p>
        <Link href="/" className="mt-4 inline-block text-sm text-accent hover:underline">
          Return to Today
        </Link>
      </div>
    );
  }
}
