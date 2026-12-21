"""Seed SQLite/PostgreSQL with bundled sample + synthetic data and build reports.

Run: python -m backend.app.seed
"""

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import DATA_DIR, settings
from backend.app.core import build_report_dict
from backend.app.db import SessionLocal, init_db
from backend.app.generate_synthetic import OUTPUT_PATH as SYNTHETIC_PATH
from backend.app.generate_synthetic import generate_synthetic_csv
from backend.app.models import DailyReportRow, IndexCloseRow

SAMPLE_CSV = DATA_DIR / "sample_2026-12-21.csv"


def _parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    s = val.strip()
    return float(s) if s != "" else None


def _parse_bool(val: str | None, default: bool = False) -> bool:
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in ("1", "true", "yes")


def _upsert_closes(db: Session, rows: list[dict[str, Any]]) -> None:
    for r in rows:
        existing = db.execute(
            select(IndexCloseRow).where(
                IndexCloseRow.trade_date == r["date"],
                IndexCloseRow.symbol == r["symbol"],
            )
        ).scalar_one_or_none()
        if existing:
            existing.close = r["close"]
            existing.prev_close = r["prev_close"]
            existing.pct_change = r["pct_change"]
            existing.status = r["status"]
            existing.source = r["source"]
            existing.is_sample = r["is_sample"]
            existing.is_synthetic = r["is_synthetic"]
        else:
            db.add(
                IndexCloseRow(
                    trade_date=r["date"],
                    symbol=r["symbol"],
                    close=r["close"],
                    prev_close=r["prev_close"],
                    pct_change=r["pct_change"],
                    status=r["status"],
                    source=r["source"],
                    is_sample=r["is_sample"],
                    is_synthetic=r["is_synthetic"],
                )
            )
    db.commit()


def _upsert_report(db: Session, report: dict[str, Any]) -> None:
    existing = db.execute(
        select(DailyReportRow).where(DailyReportRow.trade_date == report["date"])
    ).scalar_one_or_none()
    payload = json.dumps(report)
    if existing:
        existing.summary = report["summary"]
        existing.digest_text = report["digest_text"]
        existing.payload_json = payload
        existing.source = report["source"]
        existing.is_sample = report["is_sample"]
        existing.is_synthetic = report["is_synthetic"]
    else:
        db.add(
            DailyReportRow(
                trade_date=report["date"],
                summary=report["summary"],
                digest_text=report["digest_text"],
                payload_json=payload,
                source=report["source"],
                is_sample=report["is_sample"],
                is_synthetic=report["is_synthetic"],
            )
        )
    db.commit()


def load_csv_rows(csv_path: Path, default_sample: bool = False, default_synthetic: bool = False) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            pct = _parse_float(raw.get("pct_change"))
            rows.append(
                {
                    "date": raw["date"].strip(),
                    "symbol": raw["symbol"].strip().upper(),
                    "close": _parse_float(raw.get("close")),
                    "prev_close": _parse_float(raw.get("prev_close")),
                    "pct_change": pct,
                    "status": (raw.get("status") or ("ok" if pct is not None else "unavailable")).strip(),
                    "source": (raw.get("source") or "sample_verified").strip(),
                    "is_sample": _parse_bool(raw.get("is_sample"), default_sample),
                    "is_synthetic": _parse_bool(raw.get("is_synthetic"), default_synthetic),
                }
            )
    return rows


def seed_all() -> dict[str, int]:
    """Load synthetic history + verified sample snapshot and build reports."""
    if not SYNTHETIC_PATH.exists():
        generate_synthetic_csv(SYNTHETIC_PATH)

    init_db()
    db = SessionLocal()
    try:
        synthetic_rows = load_csv_rows(SYNTHETIC_PATH, default_sample=False, default_synthetic=True)
        sample_rows = load_csv_rows(SAMPLE_CSV, default_sample=True, default_synthetic=False)

        _upsert_closes(db, synthetic_rows)
        _upsert_closes(db, sample_rows)

        by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in synthetic_rows:
            by_date[r["date"]].append(r)
        for r in sample_rows:
            by_date[r["date"]].append(r)

        # Build reports for each date present in synthetic + sample datasets
        # (sample rows override synthetic if dates ever overlap)
        sample_date_rows: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        for r in synthetic_rows + sample_rows:
            sample_date_rows[r["date"]][r["symbol"]] = r

        report_count = 0
        for d in sorted(sample_date_rows.keys()):
            report = build_report_dict(
                trade_date=d,
                raw_rows=list(sample_date_rows[d].values()),
                rs_threshold=settings.outlier_rs_threshold,
            )
            _upsert_report(db, report)
            report_count += 1

        return {
            "synthetic_rows": len(synthetic_rows),
            "sample_rows": len(sample_rows),
            "reports_built": report_count,
        }
    finally:
        db.close()


if __name__ == "__main__":
    stats = seed_all()
    print(f"Seed complete: {stats}")
