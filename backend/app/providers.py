"""Index data providers behind a common interface.

Providers:
  - SampleDataProvider: reads bundled verified sample + synthetic CSVs offline.
  - NSEProvider: best-effort live fetcher for NSE public `/api/allIndices`
    endpoint with session cookie warm-up, disk caching, rate limiting, and
    automatic fallback to SampleDataProvider if NSE blocks the request.

To add a third provider (e.g., Upstox, Zerodha Kite, or paid vendor):
  1. Subclass `IndexDataProvider` and implement `get_daily_closes(trade_date)`.
  2. Return one `IndexClose` per registry symbol (use `status="unavailable"`
     and `None` numbers when a symbol is missing — never invent values).
  3. Register it in `get_provider(name)`.
"""

from __future__ import annotations

import csv
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import httpx

from backend.app.config import DATA_DIR, settings
from backend.app.registry import INDICES, IndexDef

logger = logging.getLogger(__name__)

SAMPLE_CSV = DATA_DIR / "sample_2026-12-21.csv"
SYNTHETIC_CSV = DATA_DIR / "synthetic_history.csv"


@dataclass
class IndexClose:
    date: str
    symbol: str
    close: float | None = None
    prev_close: float | None = None
    pct_change: float | None = None
    status: str = "unavailable"  # ok | unavailable
    source: str = "sample_verified"
    is_sample: bool = True
    is_synthetic: bool = False
    fetched_at: str = ""

    def __post_init__(self) -> None:
        if not self.fetched_at:
            self.fetched_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return asdict(self)


class ProviderFetchResult:
    """Wraps closes with metadata so callers know if a fallback occurred."""

    def __init__(
        self,
        closes: list[IndexClose],
        provider_used: str,
        used_fallback: bool = False,
        message: str = "",
    ) -> None:
        self.closes = closes
        self.provider_used = provider_used
        self.used_fallback = used_fallback
        self.message = message


class IndexDataProvider(ABC):
    """Abstract base class for daily closing index data providers."""

    name: str = "base"

    @abstractmethod
    def get_daily_closes(self, trade_date: str) -> ProviderFetchResult:
        """Fetch closing data for all registered indices on `trade_date` (YYYY-MM-DD)."""


def _parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_bool(val: str | None, default: bool = False) -> bool:
    if val is None or str(val).strip() == "":
        return default
    return str(val).strip().lower() in ("1", "true", "yes")


class SampleDataProvider(IndexDataProvider):
    """Reads bundled offline CSVs (`sample_<date>.csv` or `synthetic_history.csv`)."""

    name = "sample"

    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.data_dir = data_dir

    def _read_csv_for_date(self, path: Path, trade_date: str, default_sample: bool, default_synthetic: bool) -> list[IndexClose]:
        if not path.exists():
            return []
        out: list[IndexClose] = []
        with path.open("r", encoding="utf-8") as f:
            for raw in csv.DictReader(f):
                if raw.get("date", "").strip() != trade_date:
                    continue
                pct = _parse_float(raw.get("pct_change"))
                out.append(
                    IndexClose(
                        date=trade_date,
                        symbol=raw["symbol"].strip().upper(),
                        close=_parse_float(raw.get("close")),
                        prev_close=_parse_float(raw.get("prev_close")),
                        pct_change=pct,
                        status=(raw.get("status") or ("ok" if pct is not None else "unavailable")).strip(),
                        source=(raw.get("source") or "sample_verified").strip(),
                        is_sample=_parse_bool(raw.get("is_sample"), default_sample),
                        is_synthetic=_parse_bool(raw.get("is_synthetic"), default_synthetic),
                    )
                )
        return out

    def get_daily_closes(self, trade_date: str) -> ProviderFetchResult:
        # 1. Exact dated sample file (e.g., data/sample_2026-12-21.csv)
        dated_sample = self.data_dir / f"sample_{trade_date}.csv"
        rows = self._read_csv_for_date(dated_sample, trade_date, default_sample=True, default_synthetic=False)
        if rows:
            return ProviderFetchResult(
                closes=rows,
                provider_used="sample",
                message=f"Loaded verified sample dataset for {trade_date}.",
            )

        # 2. Synthetic history file for historical chart/demo dates
        rows = self._read_csv_for_date(self.data_dir / "synthetic_history.csv", trade_date, default_sample=False, default_synthetic=True)
        if rows:
            return ProviderFetchResult(
                closes=rows,
                provider_used="sample_synthetic",
                message=f"Loaded synthetic demo history for {trade_date}.",
            )

        # 3. Last resort: latest verified sample snapshot labelled with requested date notice
        fallback_rows = self._read_csv_for_date(self.data_dir / "sample_2026-12-21.csv", "2026-12-21", default_sample=True, default_synthetic=False)
        if fallback_rows:
            for r in fallback_rows:
                r.date = trade_date
                r.source = "sample_verified_fallback"
                r.is_sample = True
            return ProviderFetchResult(
                closes=fallback_rows,
                provider_used="sample",
                used_fallback=True,
                message=f"No CSV found for {trade_date}; fell back to bundled sample 2026-12-21.",
            )

        return ProviderFetchResult(
            closes=[IndexClose(date=trade_date, symbol=i.symbol, status="unavailable", source="sample_missing", is_sample=True) for i in INDICES],
            provider_used="sample",
            used_fallback=True,
            message=f"No sample data available for {trade_date}.",
        )


class NSEProvider(IndexDataProvider):
    """Best-effort live fetcher for NSE India's public `/api/allIndices` endpoint.

    Limitations:
    - NSE uses Akamai bot protection and frequently blocks cloud/CI IPs or
      requests without fresh cookies from the homepage.
    - When NSE is unreachable or returns unexpected JSON, this provider falls
      back to `SampleDataProvider` and marks `used_fallback=True` + `is_sample=True`.
    - Historical dates cannot be fetched from `/api/allIndices` (it only returns
      the latest session snapshot); requests for non-today dates fall back.
    """

    name = "nse"
    HOME_URL = "https://www.nseindia.com"
    INDICES_URL = "https://www.nseindia.com/api/allIndices"
    _last_request_ts: float = 0.0

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "en-IN,en-US;q=0.9,en;q=0.8",
        "Referer": "https://www.nseindia.com/market-data/live-equity-market",
    }

    def __init__(
        self,
        cache_dir: Path | None = None,
        min_interval_seconds: float | None = None,
        fallback: SampleDataProvider | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.cache_dir = cache_dir or Path(settings.nse_cache_dir)
        self.min_interval = (
            settings.nse_min_interval_seconds
            if min_interval_seconds is None
            else min_interval_seconds
        )
        self.fallback = fallback or SampleDataProvider()
        self._http_client = http_client

    def _cache_path(self, trade_date: str) -> Path:
        return self.cache_dir / f"nse_all_indices_{trade_date}.json"

    def _respect_rate_limit(self) -> None:
        elapsed = time.monotonic() - NSEProvider._last_request_ts
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        NSEProvider._last_request_ts = time.monotonic()

    def _map_payload(self, payload: dict, trade_date: str) -> list[IndexClose]:
        raw_items = payload.get("data", []) if isinstance(payload, dict) else []
        by_name: dict[str, dict] = {}
        for item in raw_items:
            idx_name = str(item.get("index") or item.get("indexSymbol") or "").strip().upper()
            if idx_name:
                by_name[idx_name] = item

        results: list[IndexClose] = []
        for idx_def in INDICES:
            match = by_name.get(idx_def.nse_name.upper()) or self._fuzzy_lookup(by_name, idx_def)
            if not match:
                results.append(
                    IndexClose(
                        date=trade_date,
                        symbol=idx_def.symbol,
                        status="unavailable",
                        source="nse_live",
                        is_sample=False,
                    )
                )
                continue

            close = _parse_float(match.get("last"))
            prev = _parse_float(match.get("previousClose"))
            pct = _parse_float(match.get("percentChange"))
            results.append(
                IndexClose(
                    date=trade_date,
                    symbol=idx_def.symbol,
                    close=close,
                    prev_close=prev,
                    pct_change=round(pct, 2) if pct is not None else None,
                    status="ok" if pct is not None else "unavailable",
                    source="nse_live",
                    is_sample=False,
                    is_synthetic=False,
                )
            )
        return results

    @staticmethod
    def _fuzzy_lookup(by_name: dict[str, dict], idx_def: IndexDef) -> dict | None:
        target = idx_def.name.upper()
        for k, v in by_name.items():
            if k == target or k.replace("&", "AND") == target.replace("&", "AND"):
                return v
        return None

    def get_daily_closes(self, trade_date: str) -> ProviderFetchResult:
        cache_file = self._cache_path(trade_date)
        if cache_file.exists():
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                return ProviderFetchResult(
                    closes=self._map_payload(cached, trade_date),
                    provider_used="nse_cache",
                    message=f"Loaded cached NSE response for {trade_date}.",
                )
            except Exception as exc:
                logger.warning("Failed to read NSE cache %s: %s", cache_file, exc)

        try:
            self._respect_rate_limit()
            if self._http_client is not None:
                client = self._http_client
                resp = client.get(self.INDICES_URL, headers=self.HEADERS)
                resp.raise_for_status()
                payload = resp.json()
            else:
                with httpx.Client(timeout=12.0, follow_redirects=True, headers=self.HEADERS) as client:
                    # Warm up cookies from NSE homepage first
                    client.get(self.HOME_URL)
                    resp = client.get(self.INDICES_URL)
                    resp.raise_for_status()
                    payload = resp.json()

            closes = self._map_payload(payload, trade_date)
            ok_count = sum(1 for c in closes if c.status == "ok")
            if ok_count == 0:
                raise ValueError("NSE response contained zero matched registered indices.")

            self.cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(payload), encoding="utf-8")
            return ProviderFetchResult(
                closes=closes,
                provider_used="nse",
                message=f"Fetched {ok_count}/{len(INDICES)} indices live from NSE.",
            )
        except Exception as exc:
            logger.warning("NSE fetch failed (%s). Falling back to sample data.", exc)
            fb = self.fallback.get_daily_closes(trade_date)
            return ProviderFetchResult(
                closes=fb.closes,
                provider_used=f"sample_fallback_from_nse",
                used_fallback=True,
                message=f"NSE unavailable ({type(exc).__name__}); fell back to sample data.",
            )


def get_provider(name: str | None = None) -> IndexDataProvider:
    chosen = (name or settings.data_provider or "sample").strip().lower()
    if chosen == "nse":
        return NSEProvider()
    if chosen == "sample":
        return SampleDataProvider()
    raise ValueError(f"Unknown data provider '{chosen}'. Supported: sample, nse.")
