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
      <div className="space-y-8">
        <div className="border-b border-line pb-6">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-accent">
              Simulation
            </span>
            {bt.is_synthetic && (
              <span className="inline-flex items-center gap-1 rounded-full border border-accent-amber/50 bg-accent-amber/10 px-2.5 py-0.5 text-[11px] font-medium text-[#8a5b14] dark:text-accent-amber">
                <AlertTriangle className="h-3 w-3" />
                Synthetic random-walk data
              </span>
            )}
          </div>
          <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight text-ink">
            Sector Rotation Backtest
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-body">
            Every {bt.rebalance_every_days} trading days, hold the top-3 sectors equally weighted by
            trailing {bt.lookback_days}-day relative strength vs Nifty 50 ({bt.days_analyzed} active
            trading days simulated).
          </p>
        </div>

        <section className="rounded-xl border border-line bg-surface p-5 sm:p-6">
          <div className="mb-4 flex items-baseline justify-between">
            <h2 className="font-serif text-xl font-normal text-ink">Equity curve (rebased to 100)</h2>
            <span className="text-xs text-ink-muted">Includes {bt.cost_bps} bps turnover cost</span>
          </div>
          <BacktestChart data={bt.equity_curve} />
        </section>

        <section className="overflow-hidden rounded-xl border border-line bg-surface">
          <div className="border-b border-line px-5 py-4">
            <h2 className="font-serif text-xl font-normal text-ink">Performance comparison</h2>
          </div>
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-surface-soft text-[11px] font-medium uppercase tracking-[0.1em] text-ink-muted">
              <tr>
                <th className="px-5 py-3">Metric</th>
                <th className="px-5 py-3 text-right">Top-3 Weekly</th>
                <th className="px-5 py-3 text-right">Nifty 50</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-soft">
              {stats.map((s) => (
                <tr key={s.label}>
                  <td className="px-5 py-3 font-medium text-ink">{s.label}</td>
                  <td className="px-5 py-3 text-right font-mono text-xs tabular-nums text-ink">{s.strat}</td>
                  <td className="px-5 py-3 text-right font-mono text-xs tabular-nums text-ink-muted">{s.bench}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="rounded-xl border border-accent-amber/40 bg-surface-soft p-5 text-sm">
          <h2 className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#8a5b14] dark:text-accent-amber">
            Caveats & limitations
          </h2>
          <ul className="mt-2.5 list-disc space-y-1.5 pl-5 text-ink-body">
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
      <div className="rounded-xl border border-line bg-surface p-8 text-center">
        <h1 className="font-serif text-2xl font-normal text-ink">Backtest unavailable</h1>
        <p className="mt-2 text-sm text-ink-muted">{message}</p>
      </div>
    );
  }
}
