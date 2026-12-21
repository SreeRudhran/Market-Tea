"""Daily ingestion pipeline orchestrating provider -> DB -> report -> optional Telegram."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.core import build_report_dict
from backend.app.messaging import SendResult, TelegramSender
from backend.app.models import DailyReportRow, IndexCloseRow
from backend.app.providers import IndexDataProvider, get_provider


@dataclass
class PipelineRunResult:
    trade_date: str
    provider_used: str
    used_fallback: bool
    message: str
    report: dict[str, Any]
    telegram: SendResult | None = None


def run_daily_pipeline(
    db: Session,
    trade_date: str,
    provider_name: str | None = None,
    provider: IndexDataProvider | None = None,
    send_telegram: bool = False,
    telegram_sender: TelegramSender | None = None,
) -> PipelineRunResult:
    """Fetch closes, persist to DB, generate ranked report, and optionally notify."""
    active_provider = provider or get_provider(provider_name)
    fetch_res = active_provider.get_daily_closes(trade_date)

    raw_rows: list[dict[str, Any]] = []
    for c in fetch_res.closes:
        existing = db.execute(
            select(IndexCloseRow).where(
                IndexCloseRow.trade_date == c.date,
                IndexCloseRow.symbol == c.symbol,
            )
        ).scalar_one_or_none()
        if existing:
            existing.close = c.close
            existing.prev_close = c.prev_close
            existing.pct_change = c.pct_change
            existing.status = c.status
            existing.source = c.source
            existing.is_sample = c.is_sample
            existing.is_synthetic = c.is_synthetic
        else:
            db.add(
                IndexCloseRow(
                    trade_date=c.date,
                    symbol=c.symbol,
                    close=c.close,
                    prev_close=c.prev_close,
                    pct_change=c.pct_change,
                    status=c.status,
                    source=c.source,
                    is_sample=c.is_sample,
                    is_synthetic=c.is_synthetic,
                )
            )
        raw_rows.append(c.to_dict())

    report = build_report_dict(
        trade_date=trade_date,
        raw_rows=raw_rows,
        rs_threshold=settings.outlier_rs_threshold,
    )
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
    db.commit()

    tg_result: SendResult | None = None
    if send_telegram:
        sender = telegram_sender or TelegramSender()
        tg_result = sender.send(report["digest_text"])

    return PipelineRunResult(
        trade_date=trade_date,
        provider_used=fetch_res.provider_used,
        used_fallback=fetch_res.used_fallback,
        message=fetch_res.message,
        report=report,
        telegram=tg_result,
    )
