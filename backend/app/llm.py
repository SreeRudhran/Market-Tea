"""LLM providers behind a common interface (mock, Gemini, OpenAI, Anthropic).

Default: `LLM_PROVIDER=mock` (deterministic templates built only from
retrieved headlines + computed numbers — zero API keys needed).
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from backend.app.config import settings
from backend.app.core import fmt_pct, fmt_pp
from backend.app.guardrail import NO_SOURCE_MESSAGE
from backend.app.news import NewsArticle

logger = logging.getLogger(__name__)


class CitationDraft(BaseModel):
    source: str
    url: str
    quote_or_snippet: str = ""


class ExplanationDraft(BaseModel):
    sector: str
    headline: str
    explanation: str
    citations: list[CitationDraft] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "low"


@dataclass
class LLMCallMeta:
    provider: str
    model: str
    tokens: int = 0
    estimated_cost_usd: float = 0.0


class LLMProvider(ABC):
    name: str = "base"
    model: str = "unknown"

    @abstractmethod
    def explain_sector(
        self,
        sector_row: dict[str, Any],
        benchmark_row: dict[str, Any] | None,
        articles: list[NewsArticle],
    ) -> tuple[ExplanationDraft, LLMCallMeta]:
        """Produce a structured explanation using ONLY the given data and articles."""


class MockLLMProvider(LLMProvider):
    """Deterministic offline provider using retrieved headlines + computed numbers."""

    name = "mock"
    model = "deterministic-template-v1"

    def explain_sector(
        self,
        sector_row: dict[str, Any],
        benchmark_row: dict[str, Any] | None,
        articles: list[NewsArticle],
    ) -> tuple[ExplanationDraft, LLMCallMeta]:
        name = sector_row["name"]
        pct = fmt_pct(sector_row.get("pct_change"))
        rs = fmt_pp(sector_row.get("relative_strength_pp"))
        meta = LLMCallMeta(provider=self.name, model=self.model, tokens=0, estimated_cost_usd=0.0)

        if not articles:
            return (
                ExplanationDraft(
                    sector=name,
                    headline=f"{name} moved {pct} ({rs} vs Nifty 50)",
                    explanation=NO_SOURCE_MESSAGE,
                    citations=[],
                    confidence="low",
                ),
                meta,
            )

        lead = articles[0]
        direction = "rose" if (sector_row.get("pct_change") or 0) >= 0 else "fell"
        text = (
            f"{name} {direction} {pct} ({rs} vs Nifty 50). "
            f"Same-day coverage from {lead.source} reported: \"{lead.title}\"."
        )
        citations = [
            CitationDraft(
                source=a.source,
                url=a.url,
                quote_or_snippet=a.snippet or a.title,
            )
            for a in articles[:3]
        ]
        confidence: Literal["high", "medium", "low"] = "medium" if len(articles) >= 2 else "low"
        return (
            ExplanationDraft(
                sector=name,
                headline=lead.title,
                explanation=text,
                citations=citations,
                confidence=confidence,
            ),
            meta,
        )


def _build_prompt(
    sector_row: dict[str, Any],
    benchmark_row: dict[str, Any] | None,
    articles: list[NewsArticle],
) -> str:
    art_lines = [
        f"- [{a.source}] {a.title} | URL: {a.url} | Snippet: {a.snippet}"
        for a in articles
    ]
    nifty_pct = fmt_pct(benchmark_row.get("pct_change") if benchmark_row else None)
    return (
        "You are Market Tea, a factual Indian market summary assistant.\n"
        "Explain the sector move using ONLY the numbers and articles below.\n"
        "Every factual claim MUST cite one of the provided URLs verbatim.\n"
        "Do NOT give buy/sell advice or predictions. If articles do not explain the move, "
        f"set explanation to '{NO_SOURCE_MESSAGE}' and citations to [].\n\n"
        f"Sector: {sector_row['name']}\n"
        f"Daily change: {fmt_pct(sector_row.get('pct_change'))}\n"
        f"Relative strength vs Nifty 50: {fmt_pp(sector_row.get('relative_strength_pp'))}\n"
        f"Nifty 50 daily change: {nifty_pct}\n\n"
        "Articles:\n"
        + ("\n".join(art_lines) if art_lines else "(none)")
        + "\n\nRespond ONLY with valid JSON matching keys: "
        '{"sector": str, "headline": str, "explanation": str, '
        '"citations": [{"source": str, "url": str, "quote_or_snippet": str}], '
        '"confidence": "high"|"medium"|"low"}'
    )


def _parse_draft(raw_text: str) -> ExplanationDraft:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    data = json.loads(cleaned)
    return ExplanationDraft.model_validate(data)


class OpenAILLMProvider(LLMProvider):
    """OpenAI Chat Completions provider with JSON retry + mock fallback."""

    name = "openai"

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.model = model or settings.openai_model
        self._fallback = MockLLMProvider()

    def explain_sector(
        self,
        sector_row: dict[str, Any],
        benchmark_row: dict[str, Any] | None,
        articles: list[NewsArticle],
    ) -> tuple[ExplanationDraft, LLMCallMeta]:
        if not self.api_key or not articles:
            return self._fallback.explain_sector(sector_row, benchmark_row, articles)

        prompt = _build_prompt(sector_row, benchmark_row, articles)
        for attempt in range(2):
            try:
                with httpx.Client(timeout=20.0) as client:
                    resp = client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json={
                            "model": self.model,
                            "messages": [{"role": "user", "content": prompt}],
                            "temperature": 0.1,
                            "response_format": {"type": "json_object"},
                        },
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                content = payload["choices"][0]["message"]["content"]
                tokens = int(payload.get("usage", {}).get("total_tokens", 0))
                # Rough estimate for gpt-4o-mini-class models
                cost = round(tokens * 0.0000004, 6)
                draft = _parse_draft(content)
                return draft, LLMCallMeta(self.name, self.model, tokens, cost)
            except Exception as exc:
                logger.warning("OpenAI attempt %d failed: %s", attempt + 1, exc)

        return self._fallback.explain_sector(sector_row, benchmark_row, articles)


class AnthropicLLMProvider(LLMProvider):
    """Anthropic Messages API provider with JSON retry + mock fallback."""

    name = "anthropic"

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.anthropic_api_key
        self.model = model or settings.anthropic_model
        self._fallback = MockLLMProvider()

    def explain_sector(
        self,
        sector_row: dict[str, Any],
        benchmark_row: dict[str, Any] | None,
        articles: list[NewsArticle],
    ) -> tuple[ExplanationDraft, LLMCallMeta]:
        if not self.api_key or not articles:
            return self._fallback.explain_sector(sector_row, benchmark_row, articles)

        prompt = _build_prompt(sector_row, benchmark_row, articles)
        for attempt in range(2):
            try:
                with httpx.Client(timeout=20.0) as client:
                    resp = client.post(
                        "https://api.anthropic.com/v1/messages",
                        headers={
                            "x-api-key": self.api_key,
                            "anthropic-version": "2023-06-01",
                        },
                        json={
                            "model": self.model,
                            "max_tokens": 500,
                            "temperature": 0.1,
                            "messages": [{"role": "user", "content": prompt}],
                        },
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                content = payload["content"][0]["text"]
                usage = payload.get("usage", {})
                tokens = int(usage.get("input_tokens", 0)) + int(usage.get("output_tokens", 0))
                cost = round(tokens * 0.000001, 6)
                draft = _parse_draft(content)
                return draft, LLMCallMeta(self.name, self.model, tokens, cost)
            except Exception as exc:
                logger.warning("Anthropic attempt %d failed: %s", attempt + 1, exc)

        return self._fallback.explain_sector(sector_row, benchmark_row, articles)


class GeminiLLMProvider(LLMProvider):
    """Google Gemini REST provider with JSON validation, retry, and mock fallback.

    Uses `gemini-3.5-flash-lite` by default (recommended for structured JSON
    parsing). Avoids deprecated sampling params (`temperature`, `top_p`, `top_k`).
    """

    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.model = model or settings.gemini_model
        self._http_client = http_client
        self._fallback = MockLLMProvider()

    def explain_sector(
        self,
        sector_row: dict[str, Any],
        benchmark_row: dict[str, Any] | None,
        articles: list[NewsArticle],
    ) -> tuple[ExplanationDraft, LLMCallMeta]:
        if not self.api_key or not articles:
            return self._fallback.explain_sector(sector_row, benchmark_row, articles)

        prompt = _build_prompt(sector_row, benchmark_row, articles)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}

        for attempt in range(2):
            try:
                if self._http_client is not None:
                    resp = self._http_client.post(url, headers=headers, json=body)
                else:
                    with httpx.Client(timeout=20.0) as client:
                        resp = client.post(url, headers=headers, json=body)
                resp.raise_for_status()
                payload = resp.json()
                content = payload["candidates"][0]["content"]["parts"][0]["text"]
                usage = payload.get("usageMetadata", {})
                tokens = int(usage.get("totalTokenCount", 0))
                # Conservative estimate for Flash-Lite class models
                cost = round(tokens * 0.00000015, 6)
                draft = _parse_draft(content)
                return draft, LLMCallMeta(self.name, self.model, tokens, cost)
            except Exception as exc:
                logger.warning("Gemini attempt %d failed: %s", attempt + 1, exc)

        return self._fallback.explain_sector(sector_row, benchmark_row, articles)


def get_llm_provider(name: str | None = None) -> LLMProvider:
    chosen = (name or settings.llm_provider or "mock").strip().lower()
    if chosen == "gemini":
        return GeminiLLMProvider()
    if chosen == "openai":
        return OpenAILLMProvider()
    if chosen == "anthropic":
        return AnthropicLLMProvider()
    return MockLLMProvider()
