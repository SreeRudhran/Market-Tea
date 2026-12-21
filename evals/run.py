"""Run Market Tea evaluation suite and write real measured metrics to evals/results.json.

Usage: python -m evals.run
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.core import detect_outliers, rank_sectors
from backend.app.guardrail import NO_SOURCE_MESSAGE, verify_explanation
from backend.app.llm import get_llm_provider
from backend.app.news import NewsArticle, match_articles_for_sector

EVALS_DIR = Path(__file__).resolve().parent
DATASET_PATH = EVALS_DIR / "dataset.json"
RESULTS_PATH = EVALS_DIR / "results.json"


def run_evals(
    dataset_path: Path = DATASET_PATH,
    output_path: Path = RESULTS_PATH,
    llm_provider_name: str | None = None,
) -> dict[str, Any]:
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    llm = get_llm_provider(llm_provider_name)

    ranking_exact_matches = 0
    tp = fp = fn = 0
    total_citations = 0
    valid_citations = 0
    total_explanations = 0
    unsupported_claims = 0
    total_cost_usd = 0.0
    latencies_ms: list[float] = []

    case_details: list[dict[str, Any]] = []

    for case in cases:
        t0 = time.perf_counter()
        nifty_pct = case["nifty50_pct"]
        benchmark = {"symbol": "NIFTY_50", "pct_change": nifty_pct}
        ranked = rank_sectors(case["sectors"], nifty50_pct=nifty_pct)
        actual_ranking = [r["symbol"] for r in ranked]
        rank_ok = actual_ranking == case["expected_ranking"]
        if rank_ok:
            ranking_exact_matches += 1

        _top3, _bottom3, outliers = detect_outliers(ranked, rs_threshold=1.0)
        actual_outliers = {r["symbol"] for r in outliers}
        expected_outliers = set(case["expected_outliers"])
        tp += len(actual_outliers & expected_outliers)
        fp += len(actual_outliers - expected_outliers)
        fn += len(expected_outliers - actual_outliers)

        articles = [NewsArticle(**a) for a in case.get("articles", [])]
        case_passed = True
        for out_row in outliers:
            matched = match_articles_for_sector(articles, out_row["symbol"], max_items=5)
            allowed_urls = {a.url.strip() for a in matched}
            draft, meta = llm.explain_sector(out_row, benchmark, matched)
            total_cost_usd += meta.estimated_cost_usd
            checked = verify_explanation(
                draft={**draft.model_dump(), "symbol": out_row["symbol"]},
                retrieved_articles=matched,
                sector_row=out_row,
                benchmark_row=benchmark,
            )
            total_explanations += 1
            if not checked.passed:
                case_passed = False
            cites = checked.explanation.get("citations", [])
            for c in cites:
                total_citations += 1
                if str(c.get("url", "")).strip() in allowed_urls:
                    valid_citations += 1
            if not cites and checked.explanation.get("explanation") != NO_SOURCE_MESSAGE:
                unsupported_claims += 1

        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        case_details.append(
            {
                "id": case["id"],
                "ranking_exact_match": rank_ok,
                "outlier_tp": len(actual_outliers & expected_outliers),
                "outlier_fp": len(actual_outliers - expected_outliers),
                "outlier_fn": len(expected_outliers - actual_outliers),
                "guardrail_passed": case_passed,
            }
        )

    n = len(cases)
    precision = (tp / (tp + fp)) * 100.0 if (tp + fp) else 100.0
    recall = (tp / (tp + fn)) * 100.0 if (tp + fn) else 100.0
    citation_validity = (valid_citations / total_citations) * 100.0 if total_citations else 100.0
    unsupported_rate = (unsupported_claims / total_explanations) * 100.0 if total_explanations else 0.0
    avg_latency = sum(latencies_ms) / n if n else 0.0

    results = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "provider": llm.name,
        "model": llm.model,
        "cases_count": n,
        "ranking_exact_match_pct": round((ranking_exact_matches / n) * 100.0, 2) if n else 0.0,
        "outlier_precision_pct": round(precision, 2),
        "outlier_recall_pct": round(recall, 2),
        "citation_validity_pct": round(citation_validity, 2),
        "unsupported_claim_rate_pct": round(unsupported_rate, 2),
        "avg_latency_ms": round(avg_latency, 3),
        "estimated_cost_usd_per_report": round(total_cost_usd / n, 6) if n else 0.0,
        "totals": {
            "explanations_checked": total_explanations,
            "citations_checked": total_citations,
            "valid_citations": valid_citations,
            "unsupported_claims": unsupported_claims,
        },
        "note": "Measured on synthetic labelled fixture evals/dataset.json. Re-run `python -m evals.run` after changing prompts, guardrails, or LLM provider.",
        "cases": case_details,
    }
    output_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    summary = run_evals()
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))
