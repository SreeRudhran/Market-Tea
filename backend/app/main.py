"""FastAPI application for Market Tea (Phase 1 MVP read endpoints)."""

import json
from contextlib import asynccontextmanager
from datetime import date as Date

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.backtest import run_backtest_from_db
from backend.app.config import REPO_ROOT, settings
from backend.app.db import get_db, init_db
from backend.app.models import AgentRunRow, DailyReportRow, IndexCloseRow
from backend.app.pipeline import run_daily_pipeline
from backend.app.registry import BENCHMARK_SYMBOL, INDICES, SECTOR_INDICES, get_index
from backend.app.scheduler import start_scheduler
from backend.app.schemas import (
    AgentRunOut,
    BacktestOut,
    DailyReportOut,
    HealthOut,
    HistoryPointOut,
    IndexHistoryOut,
    IndexOut,
    PeriodPerformanceOut,
    PeriodSectorOut,
    ReportListItemOut,
    RunPipelineOut,
    SendResultOut,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    scheduler = start_scheduler()
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)


app = FastAPI(
    title="Market Tea API",
    version="0.1.0",
    description="Daily market gossip, but with sources. End-of-day Indian market sector ranking and cited explanations.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthOut, tags=["meta"])
def health() -> HealthOut:
    return HealthOut(
        status="ok",
        app="Market Tea",
        data_provider=settings.data_provider,
        llm_provider=settings.llm_provider,
    )


@app.get("/api/indices", response_model=list[IndexOut], tags=["indices"])
def list_indices() -> list[IndexOut]:
    return [
        IndexOut(
            symbol=i.symbol,
            name=i.name,
            nse_name=i.nse_name,
            category=i.category,
            description=i.description,
            mf_category=i.mf_category,
            keywords=list(i.keywords),
        )
        for i in INDICES
    ]


@app.get("/api/reports", response_model=list[ReportListItemOut], tags=["reports"])
def list_reports(
    limit: int = Query(default=65, ge=1, le=365),
    db: Session = Depends(get_db),
) -> list[ReportListItemOut]:
    rows = db.execute(
        select(DailyReportRow).order_by(desc(DailyReportRow.trade_date)).limit(limit)
    ).scalars().all()
    return [
        ReportListItemOut(
            date=r.trade_date,
            summary=r.summary,
            source=r.source,
            is_sample=r.is_sample,
            is_synthetic=r.is_synthetic,
        )
        for r in rows
    ]


@app.get("/api/reports/latest", response_model=DailyReportOut, tags=["reports"])
def get_latest_report(db: Session = Depends(get_db)) -> DailyReportOut:
    row = db.execute(
        select(DailyReportRow).order_by(desc(DailyReportRow.trade_date)).limit(1)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail="No reports available yet. Run `python -m backend.app.seed` to load sample data.",
        )
    return DailyReportOut.model_validate(json.loads(row.payload_json))


@app.get("/api/reports/{trade_date}", response_model=DailyReportOut, tags=["reports"])
def get_report_by_date(trade_date: str, db: Session = Depends(get_db)) -> DailyReportOut:
    row = db.execute(
        select(DailyReportRow).where(DailyReportRow.trade_date == trade_date)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"No report found for date '{trade_date}'.",
        )
    return DailyReportOut.model_validate(json.loads(row.payload_json))


@app.post("/api/reports/run", response_model=RunPipelineOut, tags=["reports"])
def trigger_report_run(
    date: str | None = Query(default=None, description="Trading date YYYY-MM-DD (defaults to today)."),
    provider: str = Query(default="sample", pattern="^(sample|nse)$"),
    send_telegram: bool = Query(default=False),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    db: Session = Depends(get_db),
) -> RunPipelineOut:
    """Run the ingestion + ranking pipeline on demand.

    Protected by `X-Admin-Token` when `ADMIN_TOKEN` is set in the environment.
    """
    if settings.admin_token and x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Token header.")

    target_date = date or Date.today().isoformat()
    try:
        Date.fromisoformat(target_date)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid date format '{target_date}'. Expected YYYY-MM-DD.",
        ) from exc

    res = run_daily_pipeline(
        db=db,
        trade_date=target_date,
        provider_name=provider,
        send_telegram=send_telegram,
    )
    tg_out = (
        SendResultOut(channel=res.telegram.channel, sent=res.telegram.sent, detail=res.telegram.detail)
        if res.telegram is not None
        else None
    )
    return RunPipelineOut(
        date=res.trade_date,
        provider_used=res.provider_used,
        used_fallback=res.used_fallback,
        message=res.message,
        telegram=tg_out,
        report=DailyReportOut.model_validate(res.report),
    )


@app.get("/api/agent/last-run", response_model=AgentRunOut, tags=["agent"])
def get_last_agent_run(db: Session = Depends(get_db)) -> AgentRunOut:
    row = db.execute(
        select(AgentRunRow).order_by(desc(AgentRunRow.id)).limit(1)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail="No agent runs recorded yet. Trigger POST /api/reports/run first.",
        )
    return AgentRunOut(
        trade_date=row.trade_date,
        provider=row.provider,
        model=row.model,
        engine=row.engine,
        duration_ms=row.duration_ms,
        tokens=row.tokens,
        estimated_cost_usd=row.estimated_cost_usd,
        citation_check_passed=row.citation_check_passed,
        outliers_explained=row.outliers_explained,
        articles_retrieved=row.articles_retrieved,
    )


@app.get("/api/backtest", response_model=BacktestOut, tags=["backtest"])
def get_backtest(
    strategy: str = Query(default="top3_weekly", pattern="^top3_weekly$"),
    days: int = Query(default=60, ge=10, le=365),
    lookback: int = Query(default=20, ge=2, le=60),
    cost_bps: float = Query(default=10.0, ge=0.0, le=200.0),
    db: Session = Depends(get_db),
) -> BacktestOut:
    _ = strategy
    try:
        res = run_backtest_from_db(db=db, days=days, lookback_days=lookback, cost_bps=cost_bps)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return BacktestOut.model_validate(res.to_dict())


@app.get("/api/evals/latest", tags=["evals"])
def get_latest_evals() -> dict:
    results_path = REPO_ROOT / "evals" / "results.json"
    if not results_path.exists():
        raise HTTPException(
            status_code=404,
            detail="No evaluation results yet. Run `python -m evals.run` first.",
        )
    return json.loads(results_path.read_text(encoding="utf-8"))


_RANGE_DAYS = {
    "1w": (5, "1 Week"),
    "1m": (21, "1 Month"),
    "3m": (63, "3 Months"),
    "6m": (126, "6 Months"),
    "1y": (252, "1 Year"),
    "all": (9999, "All Loaded"),
}


@app.get("/api/performance", response_model=PeriodPerformanceOut, tags=["indices"])
def get_period_performance(
    range: str = Query(default="1m", pattern="^(1w|1m|3m|6m|1y|all)$"),
    db: Session = Depends(get_db),
) -> PeriodPerformanceOut:
    """Compounded sector return ranking (high -> low) over the selected window."""
    target_days, label = _RANGE_DAYS[range]
    all_dates = (
        db.execute(
            select(IndexCloseRow.trade_date)
            .where(IndexCloseRow.pct_change.is_not(None))
            .distinct()
            .order_by(IndexCloseRow.trade_date)
        )
        .scalars()
        .all()
    )
    if not all_dates:
        raise HTTPException(status_code=404, detail="No historical index data loaded.")

    selected = all_dates[-target_days:] if len(all_dates) > target_days else all_dates
    start_date, end_date = selected[0], selected[-1]

    rows = (
        db.execute(
            select(IndexCloseRow)
            .where(
                IndexCloseRow.trade_date.in_(selected),
                IndexCloseRow.pct_change.is_not(None),
            )
            .order_by(IndexCloseRow.trade_date)
        )
        .scalars()
        .all()
    )

    by_sym: dict[str, list[IndexCloseRow]] = {}
    any_synthetic = False
    for r in rows:
        by_sym.setdefault(r.symbol, []).append(r)
        if r.is_synthetic:
            any_synthetic = True

    def _cum_return(sym_rows: list[IndexCloseRow]) -> tuple[float | None, float | None, float | None]:
        if not sym_rows:
            return None, None, None
        mult = 1.0
        for r in sym_rows:
            mult *= 1.0 + float(r.pct_change or 0.0) / 100.0
        ret = round((mult - 1.0) * 100.0, 2)
        return ret, sym_rows[0].close, sym_rows[-1].close

    bench_ret, _, _ = _cum_return(by_sym.get(BENCHMARK_SYMBOL, []))

    sectors_out: list[dict] = []
    for idx in SECTOR_INDICES:
        sym_rows = by_sym.get(idx.symbol, [])
        ret, s_close, e_close = _cum_return(sym_rows)
        rs = round(ret - bench_ret, 2) if (ret is not None and bench_ret is not None) else None
        sectors_out.append(
            {
                "symbol": idx.symbol,
                "name": idx.name,
                "return_pct": ret,
                "relative_strength_pp": rs,
                "start_close": s_close,
                "end_close": e_close,
                "trading_days": len(sym_rows),
            }
        )

    avail = [s for s in sectors_out if s["return_pct"] is not None]
    unavail = [s for s in sectors_out if s["return_pct"] is None]
    avail.sort(key=lambda s: (-s["return_pct"], s["name"]))
    unavail.sort(key=lambda s: s["name"])
    for i, s in enumerate(avail, start=1):
        s["rank"] = i
    for s in unavail:
        s["rank"] = None

    return PeriodPerformanceOut(
        range_key=range,
        label=label,
        start_date=start_date,
        end_date=end_date,
        trading_days=len(selected),
        benchmark_return_pct=bench_ret,
        is_synthetic=any_synthetic,
        sectors=[PeriodSectorOut.model_validate(s) for s in avail + unavail],
    )


@app.get("/api/indices/{symbol}/history", response_model=IndexHistoryOut, tags=["indices"])
def get_index_history(
    symbol: str,
    days: int = Query(default=60, ge=1, le=365),
    db: Session = Depends(get_db),
) -> IndexHistoryOut:
    meta = get_index(symbol)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Unknown index symbol '{symbol}'.")

    rows = db.execute(
        select(IndexCloseRow)
        .where(IndexCloseRow.symbol == meta.symbol)
        .order_by(desc(IndexCloseRow.trade_date))
        .limit(days)
    ).scalars().all()
    rows = list(reversed(rows))

    points = [
        HistoryPointOut(
            date=r.trade_date,
            close=r.close,
            pct_change=r.pct_change,
            is_sample=r.is_sample,
            is_synthetic=r.is_synthetic,
        )
        for r in rows
    ]
    return IndexHistoryOut(
        symbol=meta.symbol,
        name=meta.name,
        category=meta.category,
        is_synthetic=any(p.is_synthetic for p in points),
        points=points,
    )
