"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { RankedIndex } from "@/lib/types";

export function SectorChart({ rows }: { rows: RankedIndex[] }) {
  const data = rows
    .filter((r) => r.pct_change !== null)
    .map((r) => ({
      name: r.name.replace(/^Nifty /, ""),
      pct_change: r.pct_change as number,
      rs: r.relative_strength_pp,
    }));

  if (data.length === 0) {
    return (
      <div className="flex h-56 items-center justify-center rounded-lg border border-zinc-200 text-sm text-zinc-500 dark:border-zinc-800">
        No sector percentage changes available to plot for this date.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: -8, bottom: 24 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(113,113,122,0.2)" vertical={false} />
          <XAxis
            dataKey="name"
            tick={{ fontSize: 11, fill: "#71717a" }}
            interval={0}
            angle={-20}
            textAnchor="end"
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#71717a" }}
            tickFormatter={(v) => `${v > 0 ? "+" : ""}${v}%`}
          />
          <ReferenceLine y={0} stroke="#71717a" strokeWidth={1} />
          <Tooltip
            cursor={{ fill: "rgba(113,113,122,0.08)" }}
            contentStyle={{
              backgroundColor: "#18181b",
              border: "1px solid #3f3f46",
              borderRadius: 8,
              color: "#f4f4f5",
              fontSize: 12,
            }}
            formatter={(val: number) => [`${val >= 0 ? "+" : ""}${val.toFixed(2)}%`, "Daily Move"]}
          />
          <Bar dataKey="pct_change" radius={[4, 4, 0, 0]} maxBarSize={56}>
            {data.map((entry) => (
              <Cell
                key={entry.name}
                fill={entry.pct_change >= 0 ? "#10b981" : "#ef4444"}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
