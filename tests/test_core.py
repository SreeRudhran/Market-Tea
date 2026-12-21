"""Unit tests for pure core calculation functions."""

from backend.app.core import (
    build_report_dict,
    compose_digest,
    detect_outliers,
    fmt_pct,
    fmt_pp,
    mutual_fund_lens,
    pct_change,
    rank_sectors,
    relative_strength,
)
from backend.app.registry import BROAD_INDICES, INDICES, SECTOR_INDICES


def test_registry_counts():
    assert len(INDICES) == 25
    assert len(BROAD_INDICES) == 5
    assert len(SECTOR_INDICES) == 20


def test_pct_change():
    assert pct_change(105.0, 100.0) == 5.0
    assert pct_change(99.35, 100.0) == -0.65
    assert pct_change(None, 100.0) is None
    assert pct_change(100.0, 0.0) is None
    assert pct_change(100.0, None) is None


def test_relative_strength():
    assert relative_strength(1.40, -0.65) == 2.05
    assert relative_strength(-4.30, -0.65) == -3.65
    assert relative_strength(None, -0.65) is None
    assert relative_strength(1.0, None) is None


def test_formatting():
    assert fmt_pct(1.4) == "+1.40%"
    assert fmt_pct(-4.3) == "-4.30%"
    assert fmt_pct(None) == "N/A"
    assert fmt_pp(2.05) == "+2.05 pp"
    assert fmt_pp(-3.65) == "-3.65 pp"


def test_rank_sectors_handles_missing_last():
    rows = [
        {"symbol": "NIFTY_PHARMA", "pct_change": -1.47},
        {"symbol": "NIFTY_BANK", "pct_change": None},
        {"symbol": "NIFTY_INDIA_DEFENCE", "pct_change": 1.40},
        {"symbol": "NIFTY_IT", "pct_change": 0.15},
        {"symbol": "NIFTY_PSU_BANK", "pct_change": -4.30},
    ]
    ranked = rank_sectors(rows, nifty50_pct=-0.65)
    assert [r["symbol"] for r in ranked[:4]] == [
        "NIFTY_INDIA_DEFENCE",
        "NIFTY_IT",
        "NIFTY_PHARMA",
        "NIFTY_PSU_BANK",
    ]
    assert ranked[0]["rank"] == 1
    assert ranked[0]["relative_strength_pp"] == 2.05
    assert ranked[3]["rank"] == 4
    assert ranked[3]["relative_strength_pp"] == -3.65
    assert ranked[4]["symbol"] == "NIFTY_BANK"
    assert ranked[4]["rank"] is None
    assert ranked[4]["status"] == "unavailable"


def test_detect_outliers():
    rows = [
        {"symbol": "NIFTY_INDIA_DEFENCE", "pct_change": 1.40},
        {"symbol": "NIFTY_IT", "pct_change": 0.15},
        {"symbol": "NIFTY_AUTO", "pct_change": 0.05},
        {"symbol": "NIFTY_FMCG", "pct_change": -0.60},
        {"symbol": "NIFTY_PHARMA", "pct_change": -1.47},
        {"symbol": "NIFTY_METAL", "pct_change": -2.10},
        {"symbol": "NIFTY_PSU_BANK", "pct_change": -4.30},
        {"symbol": "NIFTY_MEDIA", "pct_change": None},
    ]
    ranked = rank_sectors(rows, nifty50_pct=-0.65)
    top3, bottom3, outliers = detect_outliers(ranked, rs_threshold=1.0)
    assert [r["symbol"] for r in top3] == ["NIFTY_INDIA_DEFENCE", "NIFTY_IT", "NIFTY_AUTO"]
    assert [r["symbol"] for r in bottom3] == ["NIFTY_PSU_BANK", "NIFTY_METAL", "NIFTY_PHARMA"]
    outlier_syms = {r["symbol"] for r in outliers}
    assert "NIFTY_INDIA_DEFENCE" in outlier_syms
    assert "NIFTY_PSU_BANK" in outlier_syms
    assert "NIFTY_MEDIA" not in outlier_syms


def test_mutual_fund_lens_has_disclaimer():
    rows = rank_sectors(
        [
            {"symbol": "NIFTY_INDIA_DEFENCE", "pct_change": 1.40},
            {"symbol": "NIFTY_PSU_BANK", "pct_change": -4.30},
        ],
        nifty50_pct=-0.65,
    )
    lens = mutual_fund_lens(rows)
    assert "Defence Thematic" in lens["helped"]
    assert "PSU / Banking & Financial Services" in lens["hurt"]
    assert "not same-day mutual fund NAVs" in lens["disclaimer"]
    assert "Not a buy, sell, or hold recommendation" in lens["disclaimer"]


def test_digest_format_snapshot():
    raw_rows = [
        {"symbol": "NIFTY_50", "close": 25562.55, "pct_change": -0.65, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_INDIA_DEFENCE", "pct_change": 1.40, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_IT", "pct_change": 0.15, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_PHARMA", "pct_change": -1.47, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_PSU_BANK", "pct_change": -4.30, "source": "sample_verified", "is_sample": True},
    ]
    report = build_report_dict("2026-12-21", raw_rows, rs_threshold=1.0)
    digest = compose_digest(report)

    assert "Indian market sector report — Mon, 21 Dec 2026" in digest
    assert "Top 3 sectors" in digest
    assert "1. Nifty India Defence: +1.40% (+2.05 pp vs Nifty)" in digest
    assert "Bottom 3 sectors" in digest
    assert "1. Nifty PSU Bank: -4.30% (-3.65 pp vs Nifty)" in digest
    assert "Broad market: Nifty 50 25562.55 (-0.65%)" in digest
    assert "Mutual-fund lens:" in digest
    assert "Not financial advice." in digest
