"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { BacktestPoint } from "@/lib/types";

export function BacktestChart({ data }: { data: BacktestPoint[] }) {
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 10, right: 16, left: -8, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(113,113,122,0.2)" />
          <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#71717a" }} minTickGap={24} />
          <YAxis tick={{ fontSize: 11, fill: "#71717a" }} domain={["auto", "auto"]} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#18181b",
              border: "1px solid #3f3f46",
              borderRadius: 8,
              color: "#f4f4f5",
              fontSize: 12,
            }}
          />
          <Legend />
          <Line
            type="monotone"
            dataKey="strategy"
            name="Top-3 Weekly Rotation"
            stroke="#10b981"
            strokeWidth={2}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="benchmark"
            name="Nifty 50 Buy & Hold"
            stroke="#71717a"
            strokeWidth={1.5}
            strokeDasharray="4 4"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
