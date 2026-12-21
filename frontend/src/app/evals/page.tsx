import { fetchLatestEvals } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function EvalsPage() {
  try {
    const ev = await fetchLatestEvals();
    const cards = [
      {
        label: "Ranking exact match",
        value: `${ev.ranking_exact_match_pct.toFixed(1)}%`,
        desc: "Cases where every sector (including missing values placed last) matched the hand-labelled order exactly.",
      },
      {
        label: "Outlier precision",
        value: `${ev.outlier_precision_pct.toFixed(1)}%`,
        desc: "Share of flagged outlier sectors that were genuinely expected outliers.",
      },
      {
        label: "Outlier recall",
        value: `${ev.outlier_recall_pct.toFixed(1)}%`,
        desc: "Share of expected outlier sectors that the detector successfully caught.",
      },
      {
        label: "Citation validity",
        value: `${ev.citation_validity_pct.toFixed(1)}%`,
        desc: "Citations whose URL matched verbatim against the retrieved source set after the guardrail ran.",
      },
      {
        label: "Unsupported claim rate",
        value: `${ev.unsupported_claim_rate_pct.toFixed(1)}%`,
        desc: "Explanations that shipped a factual claim without any verified citation (target: 0%).",
      },
      {
        label: "Avg latency / report",
        value: `${ev.avg_latency_ms.toFixed(2)} ms`,
        desc: "Mean end-to-end runtime per evaluation case across ranking, outlier detection, and guardrail checks.",
      },
      {
        label: "Est. LLM cost / report",
        value: `$${ev.estimated_cost_usd_per_report.toFixed(6)}`,
        desc: "Estimated API spend per report ($0.00 in offline mock mode).",
      },
    ];

    return (
      <div className="space-y-8">
        <div className="border-b border-line pb-6">
          <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-accent">
            Reliability
          </span>
          <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight text-ink">
            Evaluation Metrics
          </h1>
          <p className="mt-2 text-sm text-ink-body">
            Measured on {ev.cases_count} labelled cases using provider{" "}
            <span className="font-mono text-xs text-ink">{ev.provider}</span> ({ev.model}).
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {cards.map((c) => (
            <div key={c.label} className="rounded-xl border border-line bg-surface p-5">
              <div className="text-[11px] font-medium uppercase tracking-[0.1em] text-ink-muted">
                {c.label}
              </div>
              <div className="mt-2 font-mono text-3xl font-medium tabular-nums text-ink">
                {c.value}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-ink-muted">{c.desc}</p>
            </div>
          ))}
        </div>

        <section className="rounded-xl border border-line bg-surface-soft p-5 text-sm">
          <h2 className="text-[11px] font-medium uppercase tracking-[0.12em] text-ink-muted">
            Fixture details & honesty note
          </h2>
          <p className="mt-2 text-ink-body">{ev.note}</p>
          <p className="mt-2 font-mono text-xs text-ink-muted">
            Explanations checked: {ev.totals.explanations_checked} | Citations checked:{" "}
            {ev.totals.citations_checked} | Valid: {ev.totals.valid_citations} | Unsupported:{" "}
            {ev.totals.unsupported_claims}
          </p>
        </section>
      </div>
    );
  } catch (err) {
    const message = err instanceof Error ? err.message : "Evaluation results not found.";
    return (
      <div className="rounded-xl border border-line bg-surface p-8 text-center">
        <h1 className="font-serif text-2xl font-normal text-ink">Evals unavailable</h1>
        <p className="mt-2 text-sm text-ink-muted">{message}</p>
        <p className="mt-3 font-mono text-xs text-ink-muted">Run: python -m evals.run</p>
      </div>
    );
  }
}
