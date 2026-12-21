"""Backfill real historical NSE daily index closes from official NSE archives.

Source: https://nsearchives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv
Skips weekends and NSE holidays (404). Caches raw CSVs under `.cache/nse_archives/`.
Never fabricates missing values — stores `status="unavailable"` if an index is absent.

Usage:
  python -m backend.app.backfill_nse --trading-days 65
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.config import REPO_ROOT, settings
from backend.app.core import build_report_dict
from backend.app.db import SessionLocal, init_db
from backend.app.models import DailyReportRow, IndexCloseRow
from backend.app.registry import INDICES

logger = logging.getLogger(__name__)
CACHE_DIR = REPO_ROOT / ".cache" / "nse_archives"
ARCHIVE_URL = "https://nsearchives.nseindia.com/content/indices/ind_close_all_{ddmmyyyy}.csv"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/csv,text/plain,*/*",
}


def _norm(name: str) -> str:
    return (
        name.upper()
        .replace("&", "AND")
        .replace(" INDEX", "")
        .replace("  ", " ")
        .strip()
    )


def _parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    s = val.strip()
    if s in ("", "-", "NA", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_archive_csv(csv_text: str, iso_date: str) -> list[dict[str, Any]]:
    by_name: dict[str, dict[str, str]] = {}
    reader = csv.DictReader(io.StringIO(csv_text))
    for row in reader:
        raw_name = (row.get("Index Name") or "").strip()
        if raw_name:
            by_name[_norm(raw_name)] = row

    results: list[dict[str, Any]] = []
    for idx in INDICES:
        match = (
            by_name.get(_norm(idx.name))
            or by_name.get(_norm(idx.nse_name))
        )
        if not match:
            results.append(
                {
                    "date": iso_date,
                    "symbol": idx.symbol,
                    "close": None,
                    "prev_close": None,
                    "pct_change": None,
                    "status": "unavailable",
                    "source": "nse_archive",
                    "is_sample": False,
                    "is_synthetic": False,
                }
            )
            continue

        close = _parse_float(match.get("Closing Index Value"))
        pts = _parse_float(match.get("Points Change"))
        prev_close = round(close - pts, 2) if (close is not None and pts is not None) else None
        pct = _parse_float(match.get("Change(%)"))
        if pct is None and close is not None and prev_close and prev_close != 0:
            pct = round(((close - prev_close) / prev_close) * 100.0, 2)
        results.append(
            {
                "date": iso_date,
                "symbol": idx.symbol,
                "close": round(close, 2) if close is not None else None,
                "prev_close": prev_close,
                "pct_change": round(pct, 2) if pct is not None else None,
                "status": "ok" if pct is not None else "unavailable",
                "source": "nse_archive",
                "is_sample": False,
                "is_synthetic": False,
            }
        )
    return results


def _fetch_day_csv(client: httpx.Client, d: date, cache_dir: Path = CACHE_DIR) -> str | None:
    cache_file = cache_dir / f"ind_close_all_{d.strftime('%Y-%m-%d')}.csv"
    if cache_file.exists():
        content = cache_file.read_text(encoding="utf-8")
        return content if content.strip() else None

    url = ARCHIVE_URL.format(ddmmyyyy=d.strftime("%d%m%Y"))
    try:
        resp = client.get(url)
        if resp.status_code == 404:
            return None
        if resp.status_code != 200 or "Index Name" not in resp.text[:200]:
            return None
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(resp.text, encoding="utf-8")
        return resp.text
    except Exception as exc:
        logger.warning("Archive fetch failed for %s: %s", d.isoformat(), exc)
        return None


def _upsert_day(db: Session, iso_date: str, rows: list[dict[str, Any]]) -> None:
    for r in rows:
        existing = db.execute(
            select(IndexCloseRow).where(
                IndexCloseRow.trade_date == iso_date,
                IndexCloseRow.symbol == r["symbol"],
            )
        ).scalar_one_or_none()
        if existing:
            existing.close = r["close"]
            existing.prev_close = r["prev_close"]
            existing.pct_change = r["pct_change"]
            existing.status = r["status"]
            existing.source = r["source"]
            existing.is_sample = False
            existing.is_synthetic = False
        else:
            db.add(
                IndexCloseRow(
                    trade_date=iso_date,
                    symbol=r["symbol"],
                    close=r["close"],
                    prev_close=r["prev_close"],
                    pct_change=r["pct_change"],
                    status=r["status"],
                    source=r["source"],
                    is_sample=False,
                    is_synthetic=False,
                )
            )

    report = build_report_dict(
        trade_date=iso_date,
        raw_rows=rows,
        rs_threshold=settings.outlier_rs_threshold,
    )
    existing_report = db.execute(
        select(DailyReportRow).where(DailyReportRow.trade_date == iso_date)
    ).scalar_one_or_none()
    payload = json.dumps(report)
    if existing_report:
        # Preserve existing AI explanations when date already has a live report
        old_payload = json.loads(existing_report.payload_json)
        if old_payload.get("explanations") and not existing_report.is_synthetic:
            return
        existing_report.summary = report["summary"]
        existing_report.digest_text = report["digest_text"]
        existing_report.payload_json = payload
        existing_report.source = report["source"]
        existing_report.is_sample = False
        existing_report.is_synthetic = False
    else:
        db.add(
            DailyReportRow(
                trade_date=iso_date,
                summary=report["summary"],
                digest_text=report["digest_text"],
                payload_json=payload,
                source=report["source"],
                is_sample=False,
                is_synthetic=False,
            )
        )


def backfill_nse_history(
    target_trading_days: int = 65,
    end_date: date | None = None,
    purge_synthetic: bool = True,
    delay_seconds: float = 0.2,
) -> dict[str, Any]:
    init_db()
    end = end_date or date.today()
    cur = end
    fetched_days = 0
    checked_weekdays = 0
    max_weekdays = int(target_trading_days * 1.4) + 10

    with httpx.Client(timeout=12.0, follow_redirects=True, headers=HEADERS) as client:
        with SessionLocal() as db:
            if purge_synthetic:
                db.execute(delete(IndexCloseRow).where(IndexCloseRow.is_synthetic.is_(True)))
                db.execute(delete(DailyReportRow).where(DailyReportRow.is_synthetic.is_(True)))
                db.commit()

            while fetched_days < target_trading_days and checked_weekdays < max_weekdays:
                if cur.weekday() < 5:
                    checked_weekdays += 1
                    iso = cur.isoformat()
                    csv_text = _fetch_day_csv(client, cur)
                    if csv_text:
                        rows = _parse_archive_csv(csv_text, iso)
                        ok_count = sum(1 for r in rows if r["status"] == "ok")
                        if ok_count >= 15:
                            _upsert_day(db, iso, rows)
                            db.commit()
                            fetched_days += 1
                    if delay_seconds > 0:
                        time.sleep(delay_seconds)
                cur -= timedelta(days=1)

    return {"fetched_trading_days": fetched_days, "checked_weekdays": checked_weekdays, "end_date": end.isoformat()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backfill real NSE daily index close archives.")
    parser.add_argument("--trading-days", type=int, default=65, help="Number of trading days to fetch.")
    args = parser.parse_args()
    stats = backfill_nse_history(target_trading_days=args.trading_days)
    print("Backfill complete:", stats)
