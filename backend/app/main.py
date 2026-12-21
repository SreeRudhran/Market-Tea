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
from backend.app.registry import INDICES, get_index
from backend.app.scheduler import start_scheduler
from backend.app.schemas import (
    AgentRunOut,
    BacktestOut,
    DailyReportOut,
    HealthOut,
    HistoryPointOut,
    IndexHistoryOut,
    IndexOut,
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
