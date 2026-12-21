"""Simple weekly sector-rotation backtest engine.

Rule (`top3_weekly`):
  Every 5 trading days (weekly rebalance), rank sector indices by their
  trailing `lookback`-day cumulative return minus Nifty 50's trailing return
  (relative strength). Hold the top 3 sectors equally weighted for the next
  week, applying simple one-way transaction costs (`cost_bps`) on turnover.
  Compare against buy-and-hold Nifty 50 over the exact same period.

No lookahead: rankings on rebalance day t only use returns up to and including t,
and the resulting portfolio earns returns from t+1 through the next rebalance.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import IndexCloseRow
from backend.app.registry import BENCHMARK_SYMBOL, SECTOR_INDICES

SECTOR_SYMBOLS = {s.symbol for s in SECTOR_INDICES}


@dataclass
class BacktestPoint:
    date: str
    strategy: float
    benchmark: float


@dataclass
class BacktestResult:
    strategy: str
    days_analyzed: int
    lookback_days: int
    rebalance_every_days: int
    cost_bps: float
    total_return_pct: float
    benchmark_return_pct: float
    cagr_pct: float
    benchmark_cagr_pct: float
    max_drawdown_pct: float
    benchmark_max_drawdown_pct: float
    weekly_win_rate_pct: float
    rebalances: int
    is_synthetic: bool
    equity_curve: list[dict[str, Any]]
    caveats: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _max_drawdown_pct(values: list[float]) -> float:
    if not values:
        return 0.0
    peak = values[0]
    worst = 0.0
    for v in values:
        if v > peak:
            peak = v
        if peak > 0:
            dd = ((v - peak) / peak) * 100.0
            if dd < worst:
                worst = dd
    return round(worst, 2)


def _cagr_pct(start_val: float, end_val: float, trading_days: int) -> float:
    if start_val <= 0 or end_val <= 0 or trading_days <= 0:
        return 0.0
    years = trading_days / 252.0
    return round((((end_val / start_val) ** (1.0 / years)) - 1.0) * 100.0, 2)


def run_top3_weekly_backtest(
    daily_pct_by_date: dict[str, dict[str, float]],
    lookback_days: int = 20,
    rebalance_every: int = 5,
    cost_bps: float = 10.0,
    is_synthetic: bool = True,
) -> BacktestResult:
    """Pure backtest computation over a dict of `{date: {symbol: pct_change}}`."""
    dates = sorted(daily_pct_by_date.keys())
    if len(dates) <= lookback_days + 1:
        raise ValueError(
            f"Need more than {lookback_days + 1} trading days for lookback={lookback_days}; got {len(dates)}."
        )

    # Track cumulative index level per symbol for trailing-return lookback
    levels: dict[str, float] = defaultdict(lambda: 1.0)
    level_history: list[dict[str, float]] = []
    for d in dates:
        day_moves = daily_pct_by_date[d]
        for sym, pct in day_moves.items():
            levels[sym] = levels[sym] * (1.0 + pct / 100.0)
        level_history.append(dict(levels))

    strat_eq = 100.0
    bench_eq = 100.0
    curve: list[dict[str, Any]] = [
        {"date": dates[lookback_days], "strategy": round(strat_eq, 2), "benchmark": round(bench_eq, 2)}
    ]

    holdings: list[str] = []
    rebalances = 0
    week_strat_start = strat_eq
    week_bench_start = bench_eq
    weeks_won = 0
    weeks_total = 0

    for idx in range(lookback_days, len(dates) - 1):
        step = idx - lookback_days
        # Rebalance on day `idx` using only data available up to `idx`
        if step % rebalance_every == 0:
            if holdings:
                weeks_total += 1
                if (strat_eq / week_strat_start) > (bench_eq / week_bench_start):
                    weeks_won += 1
                week_strat_start = strat_eq
                week_bench_start = bench_eq

            cur_lvl = level_history[idx]
            prev_lvl = level_history[idx - lookback_days]
            bench_ret = (cur_lvl.get(BENCHMARK_SYMBOL, 1.0) / max(prev_lvl.get(BENCHMARK_SYMBOL, 1.0), 1e-9)) - 1.0

            scores: list[tuple[float, str]] = []
            for sym in sorted(SECTOR_SYMBOLS):
                if sym in cur_lvl and sym in prev_lvl and prev_lvl[sym] > 0:
                    sec_ret = (cur_lvl[sym] / prev_lvl[sym]) - 1.0
                    scores.append((sec_ret - bench_ret, sym))
            scores.sort(key=lambda pair: (-pair[0], pair[1]))
            new_holdings = [sym for _, sym in scores[:3]]

            if new_holdings:
                # Apply simple turnover cost (fraction of portfolio replaced)
                old_set = set(holdings)
                new_set = set(new_holdings)
                turnover = 1.0 if not old_set else len(new_set - old_set) / len(new_set)
                cost_frac = turnover * (cost_bps / 10000.0)
                strat_eq *= 1.0 - cost_frac
                holdings = new_holdings
                rebalances += 1

        next_date = dates[idx + 1]
        next_moves = daily_pct_by_date[next_date]
        bench_move = next_moves.get(BENCHMARK_SYMBOL, 0.0)
        bench_eq *= 1.0 + bench_move / 100.0

        if holdings:
            held_moves = [next_moves.get(s, 0.0) for s in holdings]
            port_move = sum(held_moves) / len(held_moves)
            strat_eq *= 1.0 + port_move / 100.0

        curve.append(
            {
                "date": next_date,
                "strategy": round(strat_eq, 2),
                "benchmark": round(bench_eq, 2),
            }
        )

    # Close out final partial/complete week win check
    if holdings and week_strat_start > 0 and week_bench_start > 0:
        weeks_total += 1
        if (strat_eq / week_strat_start) > (bench_eq / week_bench_start):
            weeks_won += 1

    active_days = len(curve) - 1
    strat_vals = [p["strategy"] for p in curve]
    bench_vals = [p["benchmark"] for p in curve]

    return BacktestResult(
        strategy="top3_weekly",
        days_analyzed=active_days,
        lookback_days=lookback_days,
        rebalance_every_days=rebalance_every,
        cost_bps=cost_bps,
        total_return_pct=round(((strat_eq / 100.0) - 1.0) * 100.0, 2),
        benchmark_return_pct=round(((bench_eq / 100.0) - 1.0) * 100.0, 2),
        cagr_pct=_cagr_pct(100.0, strat_eq, active_days),
        benchmark_cagr_pct=_cagr_pct(100.0, bench_eq, active_days),
        max_drawdown_pct=_max_drawdown_pct(strat_vals),
        benchmark_max_drawdown_pct=_max_drawdown_pct(bench_vals),
        weekly_win_rate_pct=round((weeks_won / weeks_total) * 100.0, 2) if weeks_total else 0.0,
        rebalances=rebalances,
        is_synthetic=is_synthetic,
        equity_curve=curve,
        caveats=[
            "Uses synthetic seeded random-walk data unless real NSE history is loaded." if is_synthetic else "Historical simulation only.",
            f"Models a flat {cost_bps:.0f} bps turnover cost; does not model slippage, taxes (STCG/LTCG), or mutual fund exit loads.",
            "Past performance does not indicate future returns. Indices are not directly investable.",
            "Subject to survivorship bias if evaluated on current index constituents over long horizons.",
            "Informational simulation only — not financial advice.",
        ],
    )


def run_backtest_from_db(
    db: Session,
    days: int = 60,
    lookback_days: int = 20,
    cost_bps: float = 10.0,
) -> BacktestResult:
    rows = db.execute(
        select(IndexCloseRow).where(IndexCloseRow.pct_change.is_not(None)).order_by(IndexCloseRow.trade_date)
    ).scalars().all()

    by_date: dict[str, dict[str, float]] = defaultdict(dict)
    any_synthetic = False
    for r in rows:
        if r.pct_change is not None:
            by_date[r.trade_date][r.symbol] = float(r.pct_change)
            if r.is_synthetic:
                any_synthetic = True

    sorted_dates = sorted(by_date.keys())
    # Keep only dates that contain Nifty 50 + at least 3 sector moves
    valid_dates = [
        d for d in sorted_dates
        if BENCHMARK_SYMBOL in by_date[d] and sum(1 for s in by_date[d] if s in SECTOR_SYMBOLS) >= 3
    ]
    if days > 0 and len(valid_dates) > days:
        valid_dates = valid_dates[-days:]

    sliced = {d: by_date[d] for d in valid_dates}
    effective_lookback = min(lookback_days, max(2, len(valid_dates) // 3))
    return run_top3_weekly_backtest(
        daily_pct_by_date=sliced,
        lookback_days=effective_lookback,
        rebalance_every=5,
        cost_bps=cost_bps,
        is_synthetic=any_synthetic,
    )
