"""Pydantic v2 API response schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class IndexOut(BaseModel):
    symbol: str
    name: str
    nse_name: str
    category: Literal["broad", "sector"]
    description: str
    mf_category: str
    keywords: list[str]


class RankedIndexOut(BaseModel):
    rank: int | None = None
    symbol: str
    name: str
    category: Literal["broad", "sector"]
    mf_category: str
    close: float | None = None
    prev_close: float | None = None
    pct_change: float | None = None
    relative_strength_pp: float | None = None
    status: Literal["ok", "unavailable"] = "ok"
    outlier_flags: list[str] = Field(default_factory=list)
    source: str = "sample_verified"
    is_sample: bool = True
    is_synthetic: bool = False


class CitationOut(BaseModel):
    source: str
    url: str
    quote_or_snippet: str = ""
    published_at: str | None = None


class ExplanationOut(BaseModel):
    sector: str
    symbol: str
    headline: str
    explanation: str
    citations: list[CitationOut] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "low"
    citation_check_passed: bool = True
    guardrail_note: str = ""


class MutualFundLensOut(BaseModel):
    helped: list[str] = Field(default_factory=list)
    hurt: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Index-based summary only, not same-day mutual fund NAVs. "
        "Not a buy, sell, or hold recommendation."
    )


class DailyReportOut(BaseModel):
    date: str
    display_date: str
    summary: str
    benchmark: RankedIndexOut | None = None
    broad_market: list[RankedIndexOut] = Field(default_factory=list)
    rankings: list[RankedIndexOut] = Field(default_factory=list)
    top3: list[RankedIndexOut] = Field(default_factory=list)
    bottom3: list[RankedIndexOut] = Field(default_factory=list)
    outliers: list[RankedIndexOut] = Field(default_factory=list)
    explanations: list[ExplanationOut] = Field(default_factory=list)
    mutual_fund_lens: MutualFundLensOut
    digest_text: str
    source: str
    is_sample: bool
    is_synthetic: bool
    unavailable_count: int = 0
    available_count: int = 0


class ReportListItemOut(BaseModel):
    date: str
    summary: str
    source: str
    is_sample: bool
    is_synthetic: bool


class HistoryPointOut(BaseModel):
    date: str
    close: float | None = None
    pct_change: float | None = None
    is_sample: bool = False
    is_synthetic: bool = False


class IndexHistoryOut(BaseModel):
    symbol: str
    name: str
    category: Literal["broad", "sector"]
    is_synthetic: bool
    points: list[HistoryPointOut]


class SendResultOut(BaseModel):
    channel: str
    sent: bool
    detail: str


class RunPipelineOut(BaseModel):
    date: str
    provider_used: str
    used_fallback: bool
    message: str
    telegram: SendResultOut | None = None
    report: DailyReportOut


class AgentRunOut(BaseModel):
    trade_date: str
    provider: str
    model: str
    engine: str
    duration_ms: float
    tokens: int
    estimated_cost_usd: float
    citation_check_passed: bool
    outliers_explained: int
    articles_retrieved: int


class BacktestPointOut(BaseModel):
    date: str
    strategy: float
    benchmark: float


class BacktestOut(BaseModel):
    strategy: str
    days_analyzed: int
    lookback_days: int
    rebalance_every_days: int
    cost_bps: float
    total_return_pct: float
    benchmark_return_pct: float
    cagr_pct: float
    benchmark_cagr_pct: float
    max_drawdown_pct: float
    benchmark_max_drawdown_pct: float
    weekly_win_rate_pct: float
    rebalances: int
    is_synthetic: bool
    equity_curve: list[BacktestPointOut]
    caveats: list[str]


class PeriodSectorOut(BaseModel):
    rank: int | None = None
    symbol: str
    name: str
    return_pct: float | None = None
    relative_strength_pp: float | None = None
    start_close: float | None = None
    end_close: float | None = None
    trading_days: int = 0


class PeriodPerformanceOut(BaseModel):
    range_key: str
    label: str
    start_date: str
    end_date: str
    trading_days: int
    benchmark_return_pct: float | None = None
    is_synthetic: bool = False
    sectors: list[PeriodSectorOut]


class HealthOut(BaseModel):
    status: str = "ok"
    app: str = "Market Tea"
    data_provider: str
    llm_provider: str
