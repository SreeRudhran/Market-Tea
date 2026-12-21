export default function AboutPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">About Market Tea</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Daily market gossip, but with sources.
        </p>
      </div>

      <section className="rounded-lg border border-zinc-200 bg-white p-5 text-sm leading-relaxed dark:border-zinc-800 dark:bg-zinc-900/60">
        <h2 className="text-base font-semibold">The problem</h2>
        <p className="mt-2 text-zinc-700 dark:text-zinc-300">
          Every trading day, Indian sectors like PSU Banks, Defence, IT, and Pharma move in very
          different directions. Beginners and mutual-fund SIP investors usually bounce between
          multiple sites to rank sectors and read headlines separately. Generic chatbots often
          hallucinate reasons with no verifiable links.
        </p>
      </section>

      <section className="rounded-lg border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900/60">
        <h2 className="text-base font-semibold">Architecture</h2>
        <div className="mt-4 overflow-x-auto">
          <svg viewBox="0 0 840 120" className="w-full min-w-[640px]" role="img" aria-label="Market Tea pipeline architecture">
            {[
              { x: 10, label: "Providers", sub: "NSE / Sample" },
              { x: 150, label: "Core Engine", sub: "Rank & RS" },
              { x: 290, label: "Outliers", sub: "Top/Bot/RS" },
              { x: 430, label: "News RSS", sub: "Dedup & Match" },
              { x: 570, label: "LLM + Guard", sub: "URL & Num Check" },
              { x: 710, label: "Outputs", sub: "UI / Digest / TG" },
            ].map((node, i) => (
              <g key={node.label}>
                <rect
                  x={node.x}
                  y={25}
                  width={120}
                  height={66}
                  rx={8}
                  fill="none"
                  stroke="#71717a"
                  strokeWidth={1.2}
                />
                <text x={node.x + 60} y={53} textAnchor="middle" fill="currentColor" fontSize="12" fontWeight="600">
                  {node.label}
                </text>
                <text x={node.x + 60} y={73} textAnchor="middle" fill="#71717a" fontSize="10">
                  {node.sub}
                </text>
                {i < 5 && (
                  <line
                    x1={node.x + 120}
                    y1={58}
                    x2={node.x + 140}
                    y2={58}
                    stroke="#10b981"
                    strokeWidth={1.5}
                  />
                )}
              </g>
            ))}
          </svg>
        </div>
      </section>

      <section className="rounded-lg border border-zinc-200 bg-white p-5 text-sm leading-relaxed dark:border-zinc-800 dark:bg-zinc-900/60">
        <h2 className="text-base font-semibold">Limitations & honesty</h2>
        <ul className="mt-2 list-disc space-y-1.5 pl-5 text-zinc-700 dark:text-zinc-300">
          <li>
            NSE public endpoints may block automated or cloud requests. When that happens, Market
            Tea falls back to clearly labelled sample data rather than inventing numbers.
          </li>
          <li>
            The 60-day history dataset is a seeded synthetic random walk used solely for demo
            charts, history views, and backtest rendering.
          </li>
          <li>
            The citation guardrail strips any URL not present in retrieved articles and any sentence
            containing unverified percentages. If no reliable source exists, it says so.
          </li>
          <li>
            Mutual-fund category mappings are index-based approximations, not same-day fund NAVs.
          </li>
        </ul>
      </section>

      <section className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-5 text-sm">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-amber-700 dark:text-amber-300">
          Disclaimer
        </h2>
        <p className="mt-1.5 text-zinc-700 dark:text-zinc-300">
          Market Tea is an educational portfolio project for informational summaries only. It does
          not provide financial, investment, tax, or buy/sell advice.
        </p>
      </section>
    </div>
  );
}
