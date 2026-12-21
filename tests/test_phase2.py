"""Tests for Phase 2: providers, NSE fallback, pipeline run endpoint, and messaging."""

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.config import settings
from backend.app.db import Base, get_db
from backend.app.main import app
from backend.app.messaging import TelegramSender, WhatsAppSenderStub
from backend.app.providers import NSEProvider, SampleDataProvider


def test_sample_provider_verified_date():
    provider = SampleDataProvider()
    res = provider.get_daily_closes("2026-12-21")
    assert res.provider_used == "sample"
    assert res.used_fallback is False
    assert len(res.closes) == 25
    by_sym = {c.symbol: c for c in res.closes}
    assert by_sym["NIFTY_50"].close == 25562.55
    assert by_sym["NIFTY_50"].pct_change == -0.65
    assert by_sym["NIFTY_PSU_BANK"].pct_change == -4.30
    assert by_sym["NIFTY_BANK"].status == "unavailable"


def test_nse_provider_falls_back_when_blocked(tmp_path):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="Forbidden")

    transport = httpx.MockTransport(handler)
    mock_client = httpx.Client(transport=transport)
    provider = NSEProvider(
        cache_dir=tmp_path / "nse_cache",
        min_interval_seconds=0.0,
        http_client=mock_client,
    )
    res = provider.get_daily_closes("2026-12-21")
    assert res.used_fallback is True
    assert res.provider_used == "sample_fallback_from_nse"
    assert all(c.is_sample for c in res.closes)
    assert "NSE unavailable" in res.message


def test_telegram_sender_unconfigured():
    sender = TelegramSender(bot_token="", chat_id="")
    res = sender.send("hello")
    assert res.sent is False
    assert "not configured" in res.detail


def test_telegram_sender_success():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = request.content.decode("utf-8")
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    sender = TelegramSender(bot_token="fake-token", chat_id="12345", http_client=client)
    res = sender.send("Market Tea digest")
    assert res.sent is True
    assert "fake-token/sendMessage" in captured["url"]
    assert "Market Tea digest" in captured["body"]


def test_whatsapp_stub_is_honest():
    stub = WhatsAppSenderStub()
    res = stub.send("Market Tea digest")
    assert res.sent is False
    assert "stub" in res.detail.lower()


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "phase2_test.db"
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


def test_post_run_endpoint_sample(client):
    r = client.post("/api/reports/run?date=2026-12-21&provider=sample")
    assert r.status_code == 200
    body = r.json()
    assert body["date"] == "2026-12-21"
    assert body["provider_used"] == "sample"
    assert body["report"]["benchmark"]["close"] == 25562.55

    # Verify persisted
    get_r = client.get("/api/reports/2026-12-21")
    assert get_r.status_code == 200


def test_post_run_endpoint_admin_token(client, monkeypatch):
    monkeypatch.setattr(settings, "admin_token", "secret123")

    unauth = client.post("/api/reports/run?date=2026-12-21&provider=sample")
    assert unauth.status_code == 401

    auth = client.post(
        "/api/reports/run?date=2026-12-21&provider=sample",
        headers={"X-Admin-Token": "secret123"},
    )
    assert auth.status_code == 200
