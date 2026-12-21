"""API integration tests using sample data and an in-memory/temp SQLite DB."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core import build_report_dict
from backend.app.db import Base, get_db
from backend.app.main import app
from backend.app.models import DailyReportRow, IndexCloseRow


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_sectorpulse.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    # Seed verified sample day
    raw_rows = [
        {"symbol": "NIFTY_50", "close": 25562.55, "pct_change": -0.65, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_INDIA_DEFENCE", "pct_change": 1.40, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_IT", "pct_change": 0.15, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_PHARMA", "pct_change": -1.47, "source": "sample_verified", "is_sample": True},
        {"symbol": "NIFTY_PSU_BANK", "pct_change": -4.30, "source": "sample_verified", "is_sample": True},
    ]
    report = build_report_dict("2026-12-21", raw_rows, rs_threshold=1.0)
    db = TestingSession()
    db.add(
        DailyReportRow(
            trade_date="2026-12-21",
            summary=report["summary"],
            digest_text=report["digest_text"],
            payload_json=json.dumps(report),
            source="sample_verified",
            is_sample=True,
            is_synthetic=False,
        )
    )
    for r in raw_rows:
        db.add(
            IndexCloseRow(
                trade_date="2026-12-21",
                symbol=r["symbol"],
                close=r.get("close"),
                prev_close=r.get("prev_close"),
                pct_change=r.get("pct_change"),
                status="ok",
                source="sample_verified",
                is_sample=True,
                is_synthetic=False,
            )
        )
    db.commit()
    db.close()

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


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_indices_registry(client):
    r = client.get("/api/indices")
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 25
    assert sum(1 for i in data if i["category"] == "broad") == 5
    assert sum(1 for i in data if i["category"] == "sector") == 20


def test_latest_report(client):
    r = client.get("/api/reports/latest")
    assert r.status_code == 200
    body = r.json()
    assert body["date"] == "2026-12-21"
    assert body["is_sample"] is True
    assert body["benchmark"]["close"] == 25562.55
    assert body["benchmark"]["pct_change"] == -0.65
    assert body["top3"][0]["symbol"] == "NIFTY_INDIA_DEFENCE"
    assert body["bottom3"][0]["symbol"] == "NIFTY_PSU_BANK"
    assert body["available_count"] == 4
    assert body["unavailable_count"] == 16


def test_report_by_date_not_found(client):
    r = client.get("/api/reports/2020-01-01")
    assert r.status_code == 404


def test_list_reports(client):
    r = client.get("/api/reports")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["date"] == "2026-12-21"


def test_index_history(client):
    r = client.get("/api/indices/NIFTY_50/history?days=10")
    assert r.status_code == 200
    body = r.json()
    assert body["symbol"] == "NIFTY_50"
    assert len(body["points"]) == 1
    assert body["points"][0]["close"] == 25562.55


def test_index_history_unknown_symbol(client):
    r = client.get("/api/indices/NOT_REAL/history")
    assert r.status_code == 404
