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
