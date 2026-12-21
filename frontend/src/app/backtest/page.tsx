import { AlertTriangle } from "lucide-react";
import { fetchBacktest, fmtPct } from "@/lib/api";
import { BacktestChart } from "@/components/BacktestChart";

export const dynamic = "force-dynamic";

export default async function BacktestPage() {
  try {
    const bt = await fetchBacktest(60, 20);
    const stats = [
      { label: "Total Return", strat: fmtPct(bt.total_return_pct), bench: fmtPct(bt.benchmark_return_pct) },
      { label: "Annualized CAGR (extrapolated)", strat: fmtPct(bt.cagr_pct), bench: fmtPct(bt.benchmark_cagr_pct) },
      { label: "Max Drawdown", strat: fmtPct(bt.max_drawdown_pct), bench: fmtPct(bt.benchmark_max_drawdown_pct) },
      { label: "Weekly Win Rate vs Nifty", strat: `${bt.weekly_win_rate_pct.toFixed(1)}%`, bench: "—" },
      { label: "Rebalances / Cost", strat: `${bt.rebalances} (${bt.cost_bps} bps)`, bench: "Buy & hold" },
    ];

    return (
      <div className="space-y-6">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">Sector Rotation Backtest</h1>
            {bt.is_synthetic && (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 text-xs font-medium text-amber-700 dark:text-amber-300">
                <AlertTriangle className="h-3 w-3" />
                Synthetic random-walk data
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
            Rule: every {bt.rebalance_every_days} trading days, hold the top-3 sectors equally weighted by trailing{" "}
            {bt.lookback_days}-day relative strength vs Nifty 50 ({bt.days_analyzed} active trading days simulated).
          </p>
        </div>

        <section className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900/60">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold">Equity curve (rebased to 100)</h2>
            <span className="text-xs text-zinc-500">Includes {bt.cost_bps} bps turnover cost</span>
          </div>
          <BacktestChart data={bt.equity_curve} />
        </section>

        <section className="overflow-hidden rounded-lg border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900/60">
          <div className="border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
            <h2 className="text-sm font-semibold">Performance comparison</h2>
          </div>
          <table className="w-full text-left text-sm">
            <thead className="border-b border-zinc-200 bg-zinc-100 text-xs uppercase tracking-wider text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400">
              <tr>
                <th className="px-4 py-2.5">Metric</th>
                <th className="px-4 py-2.5 text-right">Top-3 Weekly</th>
                <th className="px-4 py-2.5 text-right">Nifty 50</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/70">
              {stats.map((s) => (
                <tr key={s.label}>
                  <td className="px-4 py-2.5 font-medium">{s.label}</td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">{s.strat}</td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs text-zinc-500">{s.bench}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4 text-sm">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-amber-700 dark:text-amber-300">
            Caveats & limitations
          </h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-zinc-700 dark:text-zinc-300">
            {bt.caveats.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </section>
      </div>
    );
  } catch (err) {
    const message = err instanceof Error ? err.message : "Could not compute backtest.";
    return (
      <div className="rounded-lg border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900/60">
        <h1 className="text-lg font-semibold">Backtest unavailable</h1>
        <p className="mt-2 text-sm text-zinc-500">{message}</p>
      </div>
    );
  }
}
