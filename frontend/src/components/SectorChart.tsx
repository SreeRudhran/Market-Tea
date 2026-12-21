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
    }));

  if (data.length === 0) {
    return (
      <div className="flex h-56 items-center justify-center rounded-lg border border-dashed border-line text-sm text-ink-muted">
        No sector percentage changes available to plot for this date.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: -8, bottom: 24 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(142,139,130,0.22)" vertical={false} />
          <XAxis
            dataKey="name"
            tick={{ fontSize: 11, fill: "#8e8b82" }}
            interval={0}
            angle={-20}
            textAnchor="end"
            axisLine={{ stroke: "#e6dfd8" }}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#8e8b82" }}
            tickFormatter={(v) => `${v > 0 ? "+" : ""}${v}%`}
            axisLine={false}
            tickLine={false}
          />
          <ReferenceLine y={0} stroke="#8e8b82" strokeWidth={1} />
          <Tooltip
            cursor={{ fill: "rgba(204,120,92,0.08)" }}
            contentStyle={{
              backgroundColor: "#181715",
              border: "1px solid #34312c",
              borderRadius: 10,
              color: "#faf9f5",
              fontSize: 12,
            }}
            formatter={(val: number) => [`${val >= 0 ? "+" : ""}${val.toFixed(2)}%`, "Daily Move"]}
          />
          <Bar dataKey="pct_change" radius={[5, 5, 0, 0]} maxBarSize={52}>
            {data.map((entry) => (
              <Cell
                key={entry.name}
                fill={entry.pct_change >= 0 ? "#4f9a65" : "#c64545"}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
