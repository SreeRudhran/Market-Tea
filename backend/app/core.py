"""Pure, deterministic core calculation functions for SectorPulse India.

No database or network I/O here so every formula is easy to read and unit-test.
"""

from datetime import date as Date
from typing import Any

from backend.app.registry import BENCHMARK_SYMBOL, INDEX_BY_SYMBOL


def pct_change(close: float | None, prev_close: float | None) -> float | None:
    """Compute daily percentage change rounded to 2 decimals.

    Returns None when either value is missing or prev_close is zero.
    """
    if close is None or prev_close is None or prev_close == 0:
        return None
    return round(((close - prev_close) / prev_close) * 100.0, 2)


def relative_strength(index_pct: float | None, nifty50_pct: float | None) -> float | None:
    """Relative strength in percentage points (pp) versus Nifty 50."""
    if index_pct is None or nifty50_pct is None:
        return None
    return round(index_pct - nifty50_pct, 2)


def fmt_pct(value: float | None) -> str:
    """Format a percentage with explicit +/- sign and 2 decimals."""
    if value is None:
        return "N/A"
    return f"{value:+.2f}%"


def fmt_pp(value: float | None) -> str:
    """Format percentage points with explicit +/- sign and 2 decimals."""
    if value is None:
        return "N/A"
    return f"{value:+.2f} pp"


def rank_sectors(
    rows: list[dict[str, Any]],
    nifty50_pct: float | None = None,
) -> list[dict[str, Any]]:
    """Rank sector rows best to worst by pct_change (missing values go last).

    Each input row should contain at least: symbol, pct_change (may be None).
    Returns new dicts enriched with registry metadata, relative_strength_pp,
    and 1-based rank (None for unavailable rows).
    """
    if nifty50_pct is None:
        for row in rows:
            if row.get("symbol") == BENCHMARK_SYMBOL:
                nifty50_pct = row.get("pct_change")
                break

    enriched: list[dict[str, Any]] = []
    for row in rows:
        sym = str(row["symbol"]).upper()
        meta = INDEX_BY_SYMBOL.get(sym)
        pct = row.get("pct_change")
        if pct is None and row.get("close") is not None and row.get("prev_close") is not None:
            pct = pct_change(row.get("close"), row.get("prev_close"))
        pct_rounded = round(float(pct), 2) if pct is not None else None
        status = "ok" if pct_rounded is not None else "unavailable"
        enriched.append(
            {
                "symbol": sym,
                "name": meta.name if meta else row.get("name", sym),
                "category": meta.category if meta else row.get("category", "sector"),
                "mf_category": meta.mf_category if meta else "",
                "close": round(float(row["close"]), 2) if row.get("close") is not None else None,
                "prev_close": (
                    round(float(row["prev_close"]), 2)
                    if row.get("prev_close") is not None
                    else None
                ),
                "pct_change": pct_rounded,
                "relative_strength_pp": relative_strength(pct_rounded, nifty50_pct),
                "status": status,
                "outlier_flags": [],
                "source": row.get("source", "sample_verified"),
                "is_sample": bool(row.get("is_sample", False)),
                "is_synthetic": bool(row.get("is_synthetic", False)),
            }
        )

    available = [r for r in enriched if r["pct_change"] is not None]
    unavailable = [r for r in enriched if r["pct_change"] is None]

    # Deterministic tie-breaker on symbol name
    available.sort(key=lambda r: (-r["pct_change"], r["name"]))
    unavailable.sort(key=lambda r: r["name"])

    for i, item in enumerate(available, start=1):
        item["rank"] = i
    for item in unavailable:
        item["rank"] = None

    return available + unavailable


def detect_outliers(
    ranked_rows: list[dict[str, Any]],
    rs_threshold: float = 1.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Identify top 3, bottom 3, and any sector with |RS| >= rs_threshold.

    Modifies copies with `outlier_flags` ("top3", "bottom3", "rs_outlier").
    Only considers rows with available `pct_change`.
    """
    available = [r for r in ranked_rows if r.get("pct_change") is not None]
    top3_syms = {r["symbol"] for r in available[:3]}
    # Avoid overlapping bottom3 with top3 when fewer than 6 sectors are available
    bottom_pool = available[3:] if len(available) < 6 else available
    bottom3 = bottom_pool[-3:] if bottom_pool else []
    bottom3_syms = {r["symbol"] for r in bottom3}

    for r in ranked_rows:
        flags: list[str] = []
        if r["symbol"] in top3_syms:
            flags.append("top3")
        if r["symbol"] in bottom3_syms:
            flags.append("bottom3")
        rs = r.get("relative_strength_pp")
        if rs is not None and abs(rs) >= rs_threshold:
            flags.append("rs_outlier")
        r["outlier_flags"] = flags

    top3_list = [r for r in available if r["symbol"] in top3_syms]
    bottom3_list = list(reversed([r for r in available if r["symbol"] in bottom3_syms]))
    outliers = [r for r in available if r.get("outlier_flags")]
    return top3_list, bottom3_list, outliers


def mutual_fund_lens(ranked_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Map today's leading and lagging sector indices to MF categories.

    Deduplicates labels and preserves best/worst order. Always carries the
    index-based disclaimer.
    """
    available = [r for r in ranked_rows if r.get("pct_change") is not None]
    helped: list[str] = []
    hurt: list[str] = []

    for r in available:
        cat = r.get("mf_category") or ""
        if not cat:
            continue
        if r["pct_change"] > 0 and cat not in helped:
            helped.append(cat)
        elif r["pct_change"] < 0 and cat not in hurt:
            hurt.append(cat)

    return {
        "helped": helped[:5],
        "hurt": hurt[:5],
        "disclaimer": (
            "Index-based summary only, not same-day mutual fund NAVs. "
            "Not a buy, sell, or hold recommendation."
        ),
    }


def format_display_date(iso_date: str) -> str:
    """Format YYYY-MM-DD as 'Mon, 21 Dec 2026'."""
    d = Date.fromisoformat(iso_date)
    return f"{d.strftime('%a')}, {d.day:02d} {d.strftime('%b %Y')}"


def compose_summary(
    benchmark: dict[str, Any] | None,
    top3: list[dict[str, Any]],
    bottom3: list[dict[str, Any]],
) -> str:
    """One-line plain-English summary of the trading day."""
    parts: list[str] = []
    if benchmark and benchmark.get("pct_change") is not None:
        direction = "rose" if benchmark["pct_change"] > 0 else "fell" if benchmark["pct_change"] < 0 else "was flat"
        if direction == "was flat":
            parts.append(f"Nifty 50 {direction} ({fmt_pct(benchmark['pct_change'])})")
        else:
            parts.append(f"Nifty 50 {direction} {fmt_pct(benchmark['pct_change'])}")
    if top3:
        parts.append(f"led by {top3[0]['name']} ({fmt_pct(top3[0]['pct_change'])})")
    if bottom3:
        parts.append(f"lagged by {bottom3[0]['name']} ({fmt_pct(bottom3[0]['pct_change'])})")
    return ("; ".join(parts) + ".") if parts else "Market data unavailable for this date."


def compose_digest(report: dict[str, Any]) -> str:
    """Generate the WhatsApp/Telegram-ready plain-text daily digest."""
    display_date = report.get("display_date") or format_display_date(report["date"])
    summary = report.get("summary", "")
    top3 = report.get("top3", [])
    bottom3 = report.get("bottom3", [])
    broad = report.get("broad_market", [])
    rankings = [r for r in report.get("rankings", []) if r.get("pct_change") is not None]
    explanations = report.get("explanations", [])
    mf = report.get("mutual_fund_lens", {})

    lines = [
        f"Indian market sector report — {display_date}",
        summary,
        "",
        "Top 3 sectors",
    ]
    if top3:
        for i, r in enumerate(top3, start=1):
            lines.append(
                f"{i}. {r['name']}: {fmt_pct(r['pct_change'])} "
                f"({fmt_pp(r['relative_strength_pp'])} vs Nifty)"
            )
    else:
        lines.append("Unavailable")

    lines.append("")
    lines.append("Bottom 3 sectors")
    if bottom3:
        for i, r in enumerate(bottom3, start=1):
            lines.append(
                f"{i}. {r['name']}: {fmt_pct(r['pct_change'])} "
                f"({fmt_pp(r['relative_strength_pp'])} vs Nifty)"
            )
    else:
        lines.append("Unavailable")

    broad_parts = []
    for b in broad:
        if b.get("pct_change") is None:
            continue
        close_str = f" {b['close']:.2f}" if b.get("close") is not None else ""
        broad_parts.append(f"{b['name']}{close_str} ({fmt_pct(b['pct_change'])})")
    lines.append("")
    lines.append("Broad market: " + (", ".join(broad_parts) if broad_parts else "N/A"))

    rank_str = " · ".join(f"{r['name']} {fmt_pct(r['pct_change'])}" for r in rankings)
    lines.append(f"Full ranking: {rank_str}" if rank_str else "Full ranking: N/A")

    if explanations:
        top_exp = explanations[0]
        src = top_exp["citations"][0]["source"] if top_exp.get("citations") else "no source"
        lines.append(f"Why: {top_exp['explanation']} (Source: {src})")
    else:
        lines.append("Why: No cited news explanation generated in this run (MVP offline mode).")

    helped = ", ".join(mf.get("helped", [])) or "none"
    hurt = ", ".join(mf.get("hurt", [])) or "none"
    lines.append(f"Mutual-fund lens: helped {helped}; hurt {hurt}. Index-based, not NAVs.")
    lines.append("Not financial advice.")
    return "\n".join(lines)


def build_report_dict(
    trade_date: str,
    raw_rows: list[dict[str, Any]],
    rs_threshold: float = 1.0,
    explanations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Assemble a complete daily report dict from raw index close rows."""
    by_sym = {str(r["symbol"]).upper(): r for r in raw_rows}
    nifty_row = by_sym.get(BENCHMARK_SYMBOL)
    nifty_pct = nifty_row.get("pct_change") if nifty_row else None
    if nifty_pct is None and nifty_row and nifty_row.get("close") is not None and nifty_row.get("prev_close") is not None:
        nifty_pct = pct_change(nifty_row.get("close"), nifty_row.get("prev_close"))

    broad_input = []
    sector_input = []
    for sym, meta in INDEX_BY_SYMBOL.items():
        row = by_sym.get(sym, {"symbol": sym, "close": None, "prev_close": None, "pct_change": None, "status": "unavailable"})
        if meta.category == "broad":
            broad_input.append(row)
        else:
            sector_input.append(row)

    broad_ranked = rank_sectors(broad_input, nifty50_pct=nifty_pct)
    # Keep broad indices in canonical registry order
    broad_order = [s for s, m in INDEX_BY_SYMBOL.items() if m.category == "broad"]
    broad_by_sym = {r["symbol"]: r for r in broad_ranked}
    broad_ordered = [broad_by_sym[s] for s in broad_order if s in broad_by_sym]
    benchmark = broad_by_sym.get(BENCHMARK_SYMBOL)

    sector_ranked = rank_sectors(sector_input, nifty50_pct=nifty_pct)
    top3, bottom3, outliers = detect_outliers(sector_ranked, rs_threshold=rs_threshold)
    mf = mutual_fund_lens(sector_ranked)
    summary = compose_summary(benchmark, top3, bottom3)

    is_sample = any(r.get("is_sample") for r in raw_rows)
    is_synthetic = any(r.get("is_synthetic") for r in raw_rows)
    sources = sorted({r.get("source", "unknown") for r in raw_rows if r.get("source")})
    source = sources[0] if sources else "unknown"

    available_count = sum(1 for r in sector_ranked if r["pct_change"] is not None)
    unavailable_count = len(sector_ranked) - available_count

    report: dict[str, Any] = {
        "date": trade_date,
        "display_date": format_display_date(trade_date),
        "summary": summary,
        "benchmark": benchmark,
        "broad_market": broad_ordered,
        "rankings": sector_ranked,
        "top3": top3,
        "bottom3": bottom3,
        "outliers": outliers,
        "explanations": explanations or [],
        "mutual_fund_lens": mf,
        "source": source,
        "is_sample": is_sample,
        "is_synthetic": is_synthetic,
        "available_count": available_count,
        "unavailable_count": unavailable_count,
    }
    report["digest_text"] = compose_digest(report)
    return report
