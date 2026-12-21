export default function AboutPage() {
  return (
    <div className="space-y-8">
      <div className="border-b border-line pb-6">
        <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-accent">
          Colophon
        </span>
        <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight text-ink">
          About Market Tea
        </h1>
        <p className="mt-2 text-base text-ink-body">Daily market gossip, but with sources.</p>
      </div>

      <section className="rounded-xl border border-line bg-surface p-6 text-sm leading-relaxed">
        <h2 className="font-serif text-xl font-normal text-ink">The problem</h2>
        <p className="mt-2.5 text-ink-body">
          Every trading day, Indian sectors like PSU Banks, Defence, IT, and Pharma move in very
          different directions. Beginners and mutual-fund SIP investors usually bounce between
          multiple sites to rank sectors and read headlines separately. Generic chatbots often
          hallucinate reasons with no verifiable links.
        </p>
      </section>

      <section className="rounded-xl border border-line bg-surface p-6">
        <h2 className="font-serif text-xl font-normal text-ink">Architecture</h2>
        <div className="mt-5 overflow-x-auto">
          <svg
            viewBox="0 0 840 120"
            className="w-full min-w-[640px]"
            role="img"
            aria-label="Market Tea pipeline architecture"
          >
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
                  rx={10}
                  fill="none"
                  stroke="#8e8b82"
                  strokeWidth={1.1}
                />
                <text
                  x={node.x + 60}
                  y={53}
                  textAnchor="middle"
                  fill="currentColor"
                  fontSize="12"
                  fontWeight="500"
                >
                  {node.label}
                </text>
                <text x={node.x + 60} y={73} textAnchor="middle" fill="#8e8b82" fontSize="10">
                  {node.sub}
                </text>
                {i < 5 && (
                  <line
                    x1={node.x + 120}
                    y1={58}
                    x2={node.x + 140}
                    y2={58}
                    stroke="#cc785c"
                    strokeWidth={1.6}
                  />
                )}
              </g>
            ))}
          </svg>
        </div>
      </section>

      <section className="rounded-xl border border-line bg-surface p-6 text-sm leading-relaxed">
        <h2 className="font-serif text-xl font-normal text-ink">Limitations & honesty</h2>
        <ul className="mt-3 list-disc space-y-1.5 pl-5 text-ink-body">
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

      <section className="rounded-xl border border-accent-amber/40 bg-surface-soft p-6 text-sm">
        <h2 className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#8a5b14] dark:text-accent-amber">
          Disclaimer
        </h2>
        <p className="mt-2 text-ink-body">
          Market Tea is an educational portfolio project for informational summaries only. It does
          not provide financial, investment, tax, or buy/sell advice.
        </p>
      </section>
    </div>
  );
}
