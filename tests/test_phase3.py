"""Tests for Phase 3: news RSS parser, citation guardrail, agent workflow, and telemetry API."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.agent import run_agent_workflow
from backend.app.db import Base, get_db
from backend.app.guardrail import NO_SOURCE_MESSAGE, verify_explanation
from backend.app.llm import GeminiLLMProvider, MockLLMProvider
from backend.app.main import app
from backend.app.news import (
    NewsArticle,
    StaticNewsProvider,
    deduplicate_articles,
    match_articles_for_sector,
    parse_rss_xml,
)
from backend.app.providers import SampleDataProvider


def test_parse_rss_and_deduplicate():
    xml = """<?xml version="1.0" encoding="UTF-8" ?>
    <rss version="2.0"><channel>
      <item>
        <title>PSU bank stocks tumble on margin concerns</title>
        <link>https://example.com/psu-1</link>
        <pubDate>Mon, 21 Dec 2026 15:40:00 +0530</pubDate>
        <description>&lt;p&gt;SBI and PNB led the decline.&lt;/p&gt;</description>
      </item>
      <item>
        <title>PSU bank stocks tumble on margin concerns</title>
        <link>https://example.com/psu-1/</link>
        <description>Duplicate entry.</description>
      </item>
    </channel></rss>"""
    parsed = parse_rss_xml(xml, "Economic Times")
    deduped = deduplicate_articles(parsed)
    assert len(deduped) == 1
    assert deduped[0].source == "Economic Times"
    assert "SBI and PNB" in deduped[0].snippet

    matched = match_articles_for_sector(deduped, "NIFTY_PSU_BANK")
    assert len(matched) == 1
    assert match_articles_for_sector(deduped, "NIFTY_IT") == []


def test_guardrail_passes_valid_citation_and_matching_number():
    art = NewsArticle(
        source="Mint",
        title="Defence stocks rally on fresh orders",
        url="https://www.livemint.com/markets/defence-orders-123",
        snippet="HAL and BEL gained on order inflow.",
    )
    sector = {"symbol": "NIFTY_INDIA_DEFENCE", "name": "Nifty India Defence", "pct_change": 1.40, "relative_strength_pp": 2.05}
    bench = {"symbol": "NIFTY_50", "pct_change": -0.65}
    draft = {
        "sector": "Nifty India Defence",
        "headline": art.title,
        "explanation": "Nifty India Defence rose +1.40% (+2.05 pp vs Nifty 50) following order inflows.",
        "citations": [{"source": "Mint", "url": art.url, "quote_or_snippet": art.snippet}],
        "confidence": "medium",
    }
    res = verify_explanation(draft, [art], sector, bench)
    assert res.passed is True
    assert res.removed_citations == 0
    assert res.flagged_numbers == []
    assert len(res.explanation["citations"]) == 1


def test_guardrail_rejects_invented_url():
    art = NewsArticle(
        source="Mint",
        title="Real article",
        url="https://www.livemint.com/real",
    )
    sector = {"symbol": "NIFTY_IT", "name": "Nifty IT", "pct_change": 0.15, "relative_strength_pp": 0.80}
    draft = {
        "sector": "Nifty IT",
        "headline": "Fake headline",
        "explanation": "Nifty IT rose +0.15% on fake news.",
        "citations": [{"source": "Mint", "url": "https://www.livemint.com/invented-url", "quote_or_snippet": ""}],
        "confidence": "high",
    }
    res = verify_explanation(draft, [art], sector)
    assert res.passed is False
    assert res.removed_citations == 1
    assert res.explanation["citations"] == []
    assert res.explanation["explanation"] == NO_SOURCE_MESSAGE
    assert res.explanation["confidence"] == "low"


def test_guardrail_strips_wrong_number():
    art = NewsArticle(
        source="Economic Times",
        title="PSU banks fall sharply",
        url="https://economictimes.indiatimes.com/psu-banks",
    )
    sector = {"symbol": "NIFTY_PSU_BANK", "name": "Nifty PSU Bank", "pct_change": -4.30, "relative_strength_pp": -3.65}
    draft = {
        "sector": "Nifty PSU Bank",
        "headline": art.title,
        "explanation": "Nifty PSU Bank fell -9.99% today. Losses trailed the benchmark (-4.30%).",
        "citations": [{"source": "Economic Times", "url": art.url, "quote_or_snippet": ""}],
        "confidence": "medium",
    }
    res = verify_explanation(draft, [art], sector)
    assert res.passed is False
    assert "-9.99%" in res.flagged_numbers
    assert "-9.99%" not in res.explanation["explanation"]
    assert "-4.30%" in res.explanation["explanation"]


def test_agent_workflow_end_to_end_mock_with_articles():
    articles = [
        NewsArticle(
            source="Mint",
            title="PSU bank shares slide after bond yield rise",
            url="https://www.livemint.com/psu-bank-yields",
            snippet="State-owned lenders underperformed.",
        )
    ]
    state = run_agent_workflow(
        trade_date="2026-12-21",
        index_provider=SampleDataProvider(),
        news_provider=StaticNewsProvider(articles),
        llm_provider=MockLLMProvider(),
    )
    assert state["report"]["date"] == "2026-12-21"
    assert state["telemetry"]["provider"] == "mock"
    assert state["telemetry"]["estimated_cost_usd"] == 0.0
    assert state["telemetry"]["citation_check_passed"] is True
    assert state["telemetry"]["articles_retrieved"] == 1

    by_sym = {e["symbol"]: e for e in state["explanations"]}
    assert "PSU bank shares slide" in by_sym["NIFTY_PSU_BANK"]["explanation"]
    assert len(by_sym["NIFTY_PSU_BANK"]["citations"]) == 1
    assert by_sym["NIFTY_INDIA_DEFENCE"]["explanation"] == NO_SOURCE_MESSAGE


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "phase3_test.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def test_agent_last_run_endpoint(client, monkeypatch):
    from backend.app.config import settings

    monkeypatch.setattr(settings, "llm_provider", "mock")
    monkeypatch.setattr(settings, "rss_feeds", "")

    empty = client.get("/api/agent/last-run")
    assert empty.status_code == 404

    run_r = client.post("/api/reports/run?date=2026-12-21&provider=sample")
    assert run_r.status_code == 200

    last_r = client.get("/api/agent/last-run")
    assert last_r.status_code == 200
    body = last_r.json()
    assert body["trade_date"] == "2026-12-21"
    assert body["provider"] == "mock"
    assert body["citation_check_passed"] is True
    assert body["estimated_cost_usd"] == 0.0


def test_gemini_provider_valid_json_and_fallback():
    art = NewsArticle(
        source="Mint",
        title="Defence stocks rise on fresh orders",
        url="https://www.livemint.com/defence-orders",
        snippet="HAL and BEL led gains.",
    )
    sector = {"symbol": "NIFTY_INDIA_DEFENCE", "name": "Nifty India Defence", "pct_change": 1.40, "relative_strength_pp": 2.05}
    bench = {"symbol": "NIFTY_50", "pct_change": -0.65}

    # Missing key falls back cleanly to mock
    fb_provider = GeminiLLMProvider(api_key="")
    fb_draft, fb_meta = fb_provider.explain_sector(sector, bench, [art])
    assert fb_meta.provider == "mock"
    assert fb_draft.citations[0].url == art.url

    # Valid mocked Gemini REST response
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == "test-key"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "sector": "Nifty India Defence",
                                            "headline": art.title,
                                            "explanation": "Nifty India Defence rose +1.40% (+2.05 pp vs Nifty 50) on new order inflows.",
                                            "citations": [{"source": "Mint", "url": art.url, "quote_or_snippet": art.snippet}],
                                            "confidence": "medium",
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {"totalTokenCount": 200},
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = GeminiLLMProvider(api_key="test-key", model="gemini-3.5-flash-lite", http_client=client)
    draft, meta = provider.explain_sector(sector, bench, [art])
    assert meta.provider == "gemini"
    assert meta.model == "gemini-3.5-flash-lite"
    assert meta.tokens == 200
    assert draft.citations[0].url == art.url
