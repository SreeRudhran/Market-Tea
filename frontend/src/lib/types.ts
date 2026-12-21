export interface RankedIndex {
  rank: number | null;
  symbol: string;
  name: string;
  category: "broad" | "sector";
  mf_category: string;
  close: number | null;
  prev_close: number | null;
  pct_change: number | null;
  relative_strength_pp: number | null;
  status: "ok" | "unavailable";
  outlier_flags: string[];
  source: string;
  is_sample: boolean;
  is_synthetic: boolean;
}

export interface Citation {
  source: string;
  url: string;
  quote_or_snippet: string;
  published_at?: string | null;
}

export interface Explanation {
  sector: string;
  symbol: string;
  headline: string;
  explanation: string;
  citations: Citation[];
  confidence: "high" | "medium" | "low";
  citation_check_passed: boolean;
  guardrail_note?: string;
}

export interface MutualFundLens {
  helped: string[];
  hurt: string[];
  disclaimer: string;
}

export interface DailyReport {
  date: string;
  display_date: string;
  summary: string;
  benchmark: RankedIndex | null;
  broad_market: RankedIndex[];
  rankings: RankedIndex[];
  top3: RankedIndex[];
  bottom3: RankedIndex[];
  outliers: RankedIndex[];
  explanations: Explanation[];
  mutual_fund_lens: MutualFundLens;
  digest_text: string;
  source: string;
  is_sample: boolean;
  is_synthetic: boolean;
  unavailable_count: number;
  available_count: number;
}

export interface ReportListItem {
  date: string;
  summary: string;
  source: string;
  is_sample: boolean;
  is_synthetic: boolean;
}

export interface HistoryPoint {
  date: string;
  close: number | null;
  pct_change: number | null;
  is_sample: boolean;
  is_synthetic: boolean;
}

export interface IndexHistory {
  symbol: string;
  name: string;
  category: "broad" | "sector";
  is_synthetic: boolean;
  points: HistoryPoint[];
}

export interface BacktestPoint {
  date: string;
  strategy: number;
  benchmark: number;
}

export interface BacktestResult {
  strategy: string;
  days_analyzed: number;
  lookback_days: number;
  rebalance_every_days: number;
  cost_bps: number;
  total_return_pct: number;
  benchmark_return_pct: number;
  cagr_pct: number;
  benchmark_cagr_pct: number;
  max_drawdown_pct: number;
  benchmark_max_drawdown_pct: number;
  weekly_win_rate_pct: number;
  rebalances: number;
  is_synthetic: boolean;
  equity_curve: BacktestPoint[];
  caveats: string[];
}

export interface EvalResults {
  evaluated_at: string;
  provider: string;
  model: string;
  cases_count: number;
  ranking_exact_match_pct: number;
  outlier_precision_pct: number;
  outlier_recall_pct: number;
  citation_validity_pct: number;
  unsupported_claim_rate_pct: number;
  avg_latency_ms: number;
  estimated_cost_usd_per_report: number;
  totals: {
    explanations_checked: number;
    citations_checked: number;
    valid_citations: number;
    unsupported_claims: number;
  };
  note: string;
}

export interface PeriodSector {
  rank: number | null;
  symbol: string;
  name: string;
  return_pct: number | null;
  relative_strength_pp: number | null;
  start_close: number | null;
  end_close: number | null;
  trading_days: number;
}

export interface PeriodPerformance {
  range_key: string;
  label: string;
  start_date: string;
  end_date: string;
  trading_days: number;
  benchmark_return_pct: number | null;
  is_synthetic: boolean;
  sectors: PeriodSector[];
}
