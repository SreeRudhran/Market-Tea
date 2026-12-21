"""Optional APScheduler integration for local weekday ingestion runs.

Enable by setting `ENABLE_SCHEDULER=true` in `.env` and installing `apscheduler`.
Defaults to weekdays (Mon-Fri) at 16:00 Asia/Kolkata (after NSE close).
"""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.app.config import settings
from backend.app.db import SessionLocal
from backend.app.pipeline import run_daily_pipeline

logger = logging.getLogger(__name__)


def _scheduled_job() -> None:
    tz = ZoneInfo(settings.scheduler_timezone)
    today = datetime.now(tz).date().isoformat()
    db = SessionLocal()
    try:
        res = run_daily_pipeline(
            db=db,
            trade_date=today,
            provider_name=settings.data_provider,
            send_telegram=bool(settings.telegram_bot_token and settings.telegram_chat_id),
        )
        logger.info("Scheduled run completed for %s via %s (%s)", today, res.provider_used, res.message)
    except Exception as exc:
        logger.exception("Scheduled run failed for %s: %s", today, exc)
    finally:
        db.close()


def start_scheduler():
    """Start background scheduler if enabled and APScheduler is installed."""
    if not settings.enable_scheduler:
        return None
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
    except ImportError:
        logger.warning("ENABLE_SCHEDULER=true but APScheduler is not installed.")
        return None

    scheduler = BackgroundScheduler(timezone=settings.scheduler_timezone)
    scheduler.add_job(
        _scheduled_job,
        CronTrigger(day_of_week="mon-fri", hour=16, minute=0, timezone=settings.scheduler_timezone),
        id="market_tea_daily_ingest",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("APScheduler started (mon-fri 16:00 %s)", settings.scheduler_timezone)
    return scheduler
