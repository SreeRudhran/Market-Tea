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
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(142,139,130,0.22)" />
          <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#8e8b82" }} minTickGap={24} tickLine={false} />
          <YAxis tick={{ fontSize: 11, fill: "#8e8b82" }} domain={["auto", "auto"]} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#181715",
              border: "1px solid #34312c",
              borderRadius: 10,
              color: "#faf9f5",
              fontSize: 12,
            }}
          />
          <Legend />
          <Line
            type="monotone"
            dataKey="strategy"
            name="Top-3 Weekly Rotation"
            stroke="#cc785c"
            strokeWidth={2}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="benchmark"
            name="Nifty 50 Buy & Hold"
            stroke="#8e8b82"
            strokeWidth={1.5}
            strokeDasharray="4 4"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
