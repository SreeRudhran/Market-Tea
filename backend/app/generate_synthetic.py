"""Generate a clearly labelled SYNTHETIC 60-trading-day CSV dataset.

Used purely so charts, history views, and the sector-rotation backtest have a
continuous time series to render in offline demo mode.
NOT real NSE market data. Seeded for reproducibility (seed=42).
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from backend.app.config import DATA_DIR
from backend.app.registry import INDICES

OUTPUT_PATH = DATA_DIR / "synthetic_history.csv"
TRADING_DAYS = 60
END_DATE = date(2026, 12, 18)  # Friday before the verified 2026-12-21 sample
SEED = 42


def _last_n_weekdays(end: date, count: int) -> list[date]:
    days: list[date] = []
    cur = end
    while len(days) < count:
        if cur.weekday() < 5:
            days.append(cur)
        cur -= timedelta(days=1)
    days.reverse()
    return days


def generate_synthetic_csv(output_path: Path = OUTPUT_PATH, seed: int = SEED) -> Path:
    rng = random.Random(seed)
    dates = _last_n_weekdays(END_DATE, TRADING_DAYS)

    # Arbitrary synthetic starting levels per index (NOT real NSE levels)
    levels: dict[str, float] = {}
    betas: dict[str, float] = {}
    for idx in INDICES:
        if idx.symbol == "NIFTY_50":
            levels[idx.symbol] = 24800.0
            betas[idx.symbol] = 1.0
        elif idx.category == "broad":
            levels[idx.symbol] = rng.uniform(14000.0, 52000.0)
            betas[idx.symbol] = rng.uniform(0.95, 1.15)
        else:
            levels[idx.symbol] = rng.uniform(6000.0, 38000.0)
            betas[idx.symbol] = rng.uniform(0.65, 1.45)

    # Slight sector drift to make rotation backtests interesting (purely synthetic)
    drifts = {idx.symbol: rng.uniform(-0.06, 0.09) for idx in INDICES}

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "date",
                "symbol",
                "close",
                "prev_close",
                "pct_change",
                "status",
                "source",
                "is_sample",
                "is_synthetic",
            ]
        )
        for d in dates:
            market_move = rng.gauss(0.03, 0.75)
            for idx in INDICES:
                prev = levels[idx.symbol]
                if idx.symbol == "NIFTY_50":
                    pct = market_move
                else:
                    idiosyncratic = rng.gauss(drifts[idx.symbol], 0.85)
                    pct = betas[idx.symbol] * market_move + idiosyncratic
                pct = round(max(min(pct, 6.0), -6.0), 2)
                close = round(prev * (1.0 + pct / 100.0), 2)
                levels[idx.symbol] = close
                writer.writerow(
                    [
                        d.isoformat(),
                        idx.symbol,
                        f"{close:.2f}",
                        f"{prev:.2f}",
                        f"{pct:.2f}",
                        "ok",
                        "synthetic_random_walk",
                        "false",
                        "true",
                    ]
                )
    return output_path


if __name__ == "__main__":
    path = generate_synthetic_csv()
    print(f"Wrote synthetic history to {path}")
