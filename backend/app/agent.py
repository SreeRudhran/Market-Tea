"""Market Tea explanation workflow (LangGraph + sequential fallback).

Nodes executed in exact order:
  fetch_indices -> compute_rankings -> detect_outliers ->
  retrieve_news -> explain_with_citations -> compose_report

Uses real `langgraph.graph.StateGraph` when installed, otherwise executes the
exact same node functions sequentially with zero extra dependencies.
"""

from __future__ import annotations

import time
from typing import Any, TypedDict

from backend.app.config import settings
from backend.app.core import (
    build_report_dict,
    compose_digest,
    compose_summary,
    detect_outliers,
    mutual_fund_lens,
    pct_change,
    rank_sectors,
)
from backend.app.guardrail import verify_explanation
from backend.app.llm import LLMProvider, get_llm_provider
from backend.app.news import NewsArticle, NewsProvider, get_news_provider, match_articles_for_sector
from backend.app.providers import IndexDataProvider, get_provider
from backend.app.registry import BENCHMARK_SYMBOL, INDEX_BY_SYMBOL


class AgentState(TypedDict, total=False):
    trade_date: str
    rs_threshold: float
    raw_rows: list[dict[str, Any]]
    provider_used: str
    used_fallback: bool
    provider_message: str
    benchmark: dict[str, Any] | None
    broad_market: list[dict[str, Any]]
    rankings: list[dict[str, Any]]
    top3: list[dict[str, Any]]
    bottom3: list[dict[str, Any]]
    outliers: list[dict[str, Any]]
    retrieved_news: dict[str, list[NewsArticle]]
    explanations: list[dict[str, Any]]
    report: dict[str, Any]
    telemetry: dict[str, Any]


def run_agent_workflow(
    trade_date: str,
    index_provider: IndexDataProvider | None = None,
    news_provider: NewsProvider | None = None,
    llm_provider: LLMProvider | None = None,
    rs_threshold: float | None = None,
) -> AgentState:
    """Execute the 6-node Market Tea workflow and return final state + telemetry."""
    started = time.perf_counter()
    active_index = index_provider or get_provider()
    active_news = news_provider or get_news_provider()
    active_llm = llm_provider or get_llm_provider()
    threshold = settings.outlier_rs_threshold if rs_threshold is None else rs_threshold

    def fetch_indices(state: AgentState) -> AgentState:
        res = active_index.get_daily_closes(state["trade_date"])
        return {
            **state,
            "raw_rows": [c.to_dict() for c in res.closes],
            "provider_used": res.provider_used,
            "used_fallback": res.used_fallback,
            "provider_message": res.message,
        }

    def compute_rankings(state: AgentState) -> AgentState:
        raw_rows = state.get("raw_rows", [])
        by_sym = {str(r["symbol"]).upper(): r for r in raw_rows}
        nifty_row = by_sym.get(BENCHMARK_SYMBOL)
        nifty_pct = nifty_row.get("pct_change") if nifty_row else None
        if nifty_pct is None and nifty_row:
            nifty_pct = pct_change(nifty_row.get("close"), nifty_row.get("prev_close"))

        broad_in, sector_in = [], []
        for sym, meta in INDEX_BY_SYMBOL.items():
            row = by_sym.get(
                sym,
                {"symbol": sym, "close": None, "prev_close": None, "pct_change": None, "status": "unavailable"},
            )
            (broad_in if meta.category == "broad" else sector_in).append(row)

        broad_ranked = rank_sectors(broad_in, nifty50_pct=nifty_pct)
        broad_by_sym = {r["symbol"]: r for r in broad_ranked}
        broad_ordered = [
            broad_by_sym[s] for s, m in INDEX_BY_SYMBOL.items() if m.category == "broad" and s in broad_by_sym
        ]
        sector_ranked = rank_sectors(sector_in, nifty50_pct=nifty_pct)
        return {
            **state,
            "benchmark": broad_by_sym.get(BENCHMARK_SYMBOL),
            "broad_market": broad_ordered,
            "rankings": sector_ranked,
        }

    def detect_outliers_node(state: AgentState) -> AgentState:
        rankings = list(state.get("rankings", []))
        top3, bottom3, outliers = detect_outliers(rankings, rs_threshold=state["rs_threshold"])
        return {
            **state,
            "rankings": rankings,
            "top3": top3,
            "bottom3": bottom3,
            "outliers": outliers,
        }

    def retrieve_news(state: AgentState) -> AgentState:
        all_articles = active_news.fetch_articles(state["trade_date"])
        by_symbol: dict[str, list[NewsArticle]] = {}
        for outlier in state.get("outliers", []):
            by_symbol[outlier["symbol"]] = match_articles_for_sector(
                all_articles, outlier["symbol"], max_items=5
            )
        return {**state, "retrieved_news": by_symbol}

    def explain_with_citations(state: AgentState) -> AgentState:
        benchmark = state.get("benchmark")
        news_map = state.get("retrieved_news", {})
        explanations: list[dict[str, Any]] = []
        total_tokens = 0
        total_cost = 0.0
        all_passed = True
        total_articles = sum(len(v) for v in news_map.values())

        for outlier in state.get("outliers", []):
            articles = news_map.get(outlier["symbol"], [])
            draft, meta = active_llm.explain_sector(outlier, benchmark, articles)
            total_tokens += meta.tokens
            total_cost += meta.estimated_cost_usd
            checked = verify_explanation(
                draft={**draft.model_dump(), "symbol": outlier["symbol"]},
                retrieved_articles=articles,
                sector_row=outlier,
                benchmark_row=benchmark,
            )
            if not checked.passed:
                all_passed = False
            explanations.append(checked.explanation)

        return {
            **state,
            "explanations": explanations,
            "telemetry": {
                "provider": active_llm.name,
                "model": active_llm.model,
                "tokens": total_tokens,
                "estimated_cost_usd": round(total_cost, 6),
                "citation_check_passed": all_passed,
                "outliers_explained": len(explanations),
                "articles_retrieved": total_articles,
            },
        }

    def compose_report(state: AgentState) -> AgentState:
        report = build_report_dict(
            trade_date=state["trade_date"],
            raw_rows=state.get("raw_rows", []),
            rs_threshold=state["rs_threshold"],
            explanations=state.get("explanations", []),
        )
        # Preserve exact computed summary/mf/digest consistency
        report["summary"] = compose_summary(state.get("benchmark"), state.get("top3", []), state.get("bottom3", []))
        report["mutual_fund_lens"] = mutual_fund_lens(report["rankings"])
        report["digest_text"] = compose_digest(report)
        return {**state, "report": report}

    initial: AgentState = {"trade_date": trade_date, "rs_threshold": threshold}

    # Try real LangGraph StateGraph; fall back gracefully to identical sequential execution
    engine = "sequential"
    try:
        from langgraph.graph import END, StateGraph

        graph = StateGraph(AgentState)
        graph.add_node("fetch_indices", fetch_indices)
        graph.add_node("compute_rankings", compute_rankings)
        graph.add_node("detect_outliers", detect_outliers_node)
        graph.add_node("retrieve_news", retrieve_news)
        graph.add_node("explain_with_citations", explain_with_citations)
        graph.add_node("compose_report", compose_report)

        graph.set_entry_point("fetch_indices")
        graph.add_edge("fetch_indices", "compute_rankings")
        graph.add_edge("compute_rankings", "detect_outliers")
        graph.add_edge("detect_outliers", "retrieve_news")
        graph.add_edge("retrieve_news", "explain_with_citations")
        graph.add_edge("explain_with_citations", "compose_report")
        graph.add_edge("compose_report", END)

        compiled = graph.compile()
        final_state = compiled.invoke(initial)
        engine = "langgraph"
    except ImportError:
        state = initial
        for node in (
            fetch_indices,
            compute_rankings,
            detect_outliers_node,
            retrieve_news,
            explain_with_citations,
            compose_report,
        ):
            state = node(state)
        final_state = state

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    telemetry = dict(final_state.get("telemetry", {}))
    telemetry["duration_ms"] = duration_ms
    telemetry["engine"] = engine
    final_state["telemetry"] = telemetry
    return final_state
