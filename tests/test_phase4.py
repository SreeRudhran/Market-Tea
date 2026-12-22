"""Tests for Phase 4: backtest maths, eval runner, and API endpoints."""

from fastapi.testclient import TestClient

from backend.app.backtest import run_top3_weekly_backtest
from backend.app.main import app
from evals.run import run_evals


def test_backtest_hand_computed_tiny_example():
    # 6 trading days: lookback=2, rebalance every 2 days
    # Nifty 50: +1% every day
    # Sectors A, B, C gain +2% every day; Sector D loses -2% every day
    days = {
        "2026-12-01": {"NIFTY_50": 1.0, "NIFTY_IT": 2.0, "NIFTY_AUTO": 2.0, "NIFTY_PHARMA": 2.0, "NIFTY_METAL": -2.0},
        "2026-12-02": {"NIFTY_50": 1.0, "NIFTY_IT": 2.0, "NIFTY_AUTO": 2.0, "NIFTY_PHARMA": 2.0, "NIFTY_METAL": -2.0},
        "2026-12-03": {"NIFTY_50": 1.0, "NIFTY_IT": 2.0, "NIFTY_AUTO": 2.0, "NIFTY_PHARMA": 2.0, "NIFTY_METAL": -2.0},
        "2026-12-04": {"NIFTY_50": 1.0, "NIFTY_IT": 2.0, "NIFTY_AUTO": 2.0, "NIFTY_PHARMA": 2.0, "NIFTY_METAL": -2.0},
        "2026-12-07": {"NIFTY_50": 1.0, "NIFTY_IT": 2.0, "NIFTY_AUTO": 2.0, "NIFTY_PHARMA": 2.0, "NIFTY_METAL": -2.0},
    }
    res = run_top3_weekly_backtest(days, lookback_days=2, rebalance_every=2, cost_bps=0.0, is_synthetic=True)
    # Active days: 2026-12-04 and 2026-12-07 (2 days)
    assert res.days_analyzed == 2
    assert res.benchmark_return_pct == round(((1.01 ** 2) - 1) * 100, 2)
    assert res.total_return_pct == round(((1.02 ** 2) - 1) * 100, 2)
    assert res.max_drawdown_pct == 0.0
    assert res.weekly_win_rate_pct == 100.0
    assert res.rebalances == 1


def test_backtest_applies_transaction_cost():
    days = {
        f"2026-12-{d:02d}": {"NIFTY_50": 0.0, "NIFTY_IT": 0.0, "NIFTY_AUTO": 0.0, "NIFTY_PHARMA": 0.0}
        for d in range(1, 6)
    }
    res = run_top3_weekly_backtest(days, lookback_days=2, rebalance_every=2, cost_bps=100.0, is_synthetic=True)
    # 100 bps = 1% initial entry turnover cost
    assert res.total_return_pct == -1.0
    assert res.benchmark_return_pct == 0.0


def test_evals_runner_measures_real_metrics(tmp_path):
    out_file = tmp_path / "results.json"
    res = run_evals(output_path=out_file, llm_provider_name="mock")
    assert out_file.exists()
    assert res["cases_count"] == 10
    assert 0.0 <= res["ranking_exact_match_pct"] <= 100.0
    assert 0.0 <= res["outlier_precision_pct"] <= 100.0
    assert 0.0 <= res["outlier_recall_pct"] <= 100.0
    assert 0.0 <= res["citation_validity_pct"] <= 100.0
    assert res["estimated_cost_usd_per_report"] == 0.0


def test_backtest_and_evals_endpoints(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from backend.app.db import Base, get_db
    from backend.app.generate_synthetic import OUTPUT_PATH as SYNTHETIC_PATH
    from backend.app.seed import _upsert_closes, load_csv_rows

    db_file = tmp_path / "test_backtest.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        rows = load_csv_rows(SYNTHETIC_PATH, default_sample=False, default_synthetic=True)
        _upsert_closes(db, rows)

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            bt = client.get("/api/backtest?strategy=top3_weekly&days=60&lookback=20")
            assert bt.status_code == 200
            body = bt.json()
            assert body["strategy"] == "top3_weekly"
            assert len(body["equity_curve"]) > 10

            ev = client.get("/api/evals/latest")
            assert ev.status_code == 200
            assert ev.json()["cases_count"] == 10
    finally:
        app.dependency_overrides.clear()
