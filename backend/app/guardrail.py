"""Citation and numeric verification guardrail for AI-generated explanations.

Headline reliability feature:
  1. Every citation URL must exist verbatim in the retrieved article set.
  2. Every percentage / pp number mentioned in the explanation must match one
     of the computed numbers for that sector (within rounding tolerance).
  3. Unsupported citations are stripped. Unsupported numbers cause the
     offending sentence to be stripped or downgraded to a safe "no reliable
     source found" message.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from backend.app.news import NewsArticle

NO_SOURCE_MESSAGE = "No reliable source found for this move."
_NUM_PATTERN = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*(%|pp\b)", re.IGNORECASE)


@dataclass
class GuardrailResult:
    explanation: dict[str, Any]
    passed: bool
    removed_citations: int = 0
    flagged_numbers: list[str] = field(default_factory=list)
    note: str = ""


def _build_allowed_numbers(
    sector_row: dict[str, Any],
    benchmark_row: dict[str, Any] | None,
) -> list[float]:
    allowed: list[float] = []
    for key in ("pct_change", "relative_strength_pp"):
        val = sector_row.get(key)
        if val is not None:
            allowed.append(abs(float(val)))
            allowed.append(float(val))
    if benchmark_row and benchmark_row.get("pct_change") is not None:
        b = float(benchmark_row["pct_change"])
        allowed.extend([abs(b), b])
    return allowed


def _number_is_supported(val: float, allowed: list[float], tolerance: float = 0.05) -> bool:
    return any(abs(val - a) <= tolerance or abs(abs(val) - abs(a)) <= tolerance for a in allowed)


def _strip_unsupported_number_sentences(
    text: str,
    allowed: list[float],
    tolerance: float = 0.05,
) -> tuple[str, list[str]]:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    kept: list[str] = []
    flagged: list[str] = []
    for sentence in sentences:
        bad_in_sentence = []
        for match in _NUM_PATTERN.finditer(sentence):
            num_str = match.group(1)
            unit = match.group(2)
            num_val = float(num_str)
            if not _number_is_supported(num_val, allowed, tolerance):
                bad_in_sentence.append(f"{num_str}{unit}")
        if bad_in_sentence:
            flagged.extend(bad_in_sentence)
        else:
            kept.append(sentence)
    return " ".join(kept).strip(), flagged


def verify_explanation(
    draft: dict[str, Any],
    retrieved_articles: list[NewsArticle],
    sector_row: dict[str, Any],
    benchmark_row: dict[str, Any] | None = None,
    tolerance: float = 0.05,
) -> GuardrailResult:
    """Verify citations and numbers in an explanation draft.

    Never lets an invented URL or mismatched percentage ship to the UI/digest.
    """
    allowed_urls = {a.url.strip() for a in retrieved_articles if a.url.strip()}
    raw_citations = draft.get("citations") or []

    verified_citations = [
        c for c in raw_citations if str(c.get("url", "")).strip() in allowed_urls
    ]
    removed_citations = len(raw_citations) - len(verified_citations)

    explanation_text = str(draft.get("explanation") or "").strip()
    allowed_numbers = _build_allowed_numbers(sector_row, benchmark_row)
    cleaned_text, flagged_numbers = _strip_unsupported_number_sentences(
        explanation_text, allowed_numbers, tolerance=tolerance
    )

    notes: list[str] = []
    passed = True

    if removed_citations > 0:
        passed = False
        notes.append(f"Removed {removed_citations} unverified citation URL(s).")

    if flagged_numbers:
        passed = False
        notes.append(f"Stripped sentence(s) with unverified number(s): {', '.join(flagged_numbers)}.")

    confidence = str(draft.get("confidence") or "low").lower()
    if confidence not in ("high", "medium", "low"):
        confidence = "low"

    # If no verified citation remains, never ship an unsupported factual claim.
    if not verified_citations:
        if explanation_text and explanation_text != NO_SOURCE_MESSAGE:
            passed = False if (removed_citations > 0 or len(retrieved_articles) > 0) else passed
            notes.append("No verified citations remained; downgraded explanation.")
        cleaned_text = NO_SOURCE_MESSAGE
        confidence = "low"
    elif not cleaned_text:
        cleaned_text = NO_SOURCE_MESSAGE
        confidence = "low"

    result = {
        "sector": draft.get("sector") or sector_row.get("name", ""),
        "symbol": draft.get("symbol") or sector_row.get("symbol", ""),
        "headline": draft.get("headline") or f"{sector_row.get('name', '')} move",
        "explanation": cleaned_text,
        "citations": verified_citations,
        "confidence": confidence,
        "citation_check_passed": passed,
        "guardrail_note": " ".join(notes),
    }
    return GuardrailResult(
        explanation=result,
        passed=passed,
        removed_citations=removed_citations,
        flagged_numbers=flagged_numbers,
        note=" ".join(notes),
    )
