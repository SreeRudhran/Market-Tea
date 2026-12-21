"""Daily ingestion pipeline orchestrating provider -> DB -> report -> optional Telegram."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.agent import run_agent_workflow
from backend.app.config import settings
from backend.app.messaging import SendResult, TelegramSender
from backend.app.models import AgentRunRow, DailyReportRow, IndexCloseRow
from backend.app.providers import IndexDataProvider, get_provider


@dataclass
class PipelineRunResult:
    trade_date: str
    provider_used: str
    used_fallback: bool
    message: str
    report: dict[str, Any]
    telegram: SendResult | None = None
    telemetry: dict[str, Any] | None = None


def run_daily_pipeline(
    db: Session,
    trade_date: str,
    provider_name: str | None = None,
    provider: IndexDataProvider | None = None,
    send_telegram: bool = False,
    telegram_sender: TelegramSender | None = None,
) -> PipelineRunResult:
    """Run the 6-node agent workflow, persist closes/report/telemetry, and optionally notify."""
    active_provider = provider or get_provider(provider_name)
    state = run_agent_workflow(
        trade_date=trade_date,
        index_provider=active_provider,
        rs_threshold=settings.outlier_rs_threshold,
    )

    for c in state.get("raw_rows", []):
        existing = db.execute(
            select(IndexCloseRow).where(
                IndexCloseRow.trade_date == c["date"],
                IndexCloseRow.symbol == c["symbol"],
            )
        ).scalar_one_or_none()
        if existing:
            existing.close = c["close"]
            existing.prev_close = c["prev_close"]
            existing.pct_change = c["pct_change"]
            existing.status = c["status"]
            existing.source = c["source"]
            existing.is_sample = c["is_sample"]
            existing.is_synthetic = c["is_synthetic"]
        else:
            db.add(
                IndexCloseRow(
                    trade_date=c["date"],
                    symbol=c["symbol"],
                    close=c["close"],
                    prev_close=c["prev_close"],
                    pct_change=c["pct_change"],
                    status=c["status"],
                    source=c["source"],
                    is_sample=c["is_sample"],
                    is_synthetic=c["is_synthetic"],
                )
            )

    report = state["report"]
    payload_json = json.dumps(report)

    existing_report = db.execute(
        select(DailyReportRow).where(DailyReportRow.trade_date == trade_date)
    ).scalar_one_or_none()
    if existing_report:
        existing_report.summary = report["summary"]
        existing_report.digest_text = report["digest_text"]
        existing_report.payload_json = payload_json
        existing_report.source = report["source"]
        existing_report.is_sample = report["is_sample"]
        existing_report.is_synthetic = report["is_synthetic"]
    else:
        db.add(
            DailyReportRow(
                trade_date=trade_date,
                summary=report["summary"],
                digest_text=report["digest_text"],
                payload_json=payload_json,
                source=report["source"],
                is_sample=report["is_sample"],
                is_synthetic=report["is_synthetic"],
            )
        )

    telemetry = state.get("telemetry", {})
    db.add(
        AgentRunRow(
            trade_date=trade_date,
            provider=telemetry.get("provider", "mock"),
            model=telemetry.get("model", "deterministic-template-v1"),
            engine=telemetry.get("engine", "sequential"),
            duration_ms=telemetry.get("duration_ms", 0.0),
            tokens=telemetry.get("tokens", 0),
            estimated_cost_usd=telemetry.get("estimated_cost_usd", 0.0),
            citation_check_passed=telemetry.get("citation_check_passed", True),
            outliers_explained=telemetry.get("outliers_explained", 0),
            articles_retrieved=telemetry.get("articles_retrieved", 0),
        )
    )
    db.commit()

    tg_result: SendResult | None = None
    if send_telegram:
        sender = telegram_sender or TelegramSender()
        tg_result = sender.send(report["digest_text"])

    return PipelineRunResult(
        trade_date=trade_date,
        provider_used=state.get("provider_used", active_provider.name),
        used_fallback=bool(state.get("used_fallback", False)),
        message=state.get("provider_message", ""),
        report=report,
        telegram=tg_result,
        telemetry=telemetry,
    )
