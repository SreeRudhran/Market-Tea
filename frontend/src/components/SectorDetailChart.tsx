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

export interface NormalizedPoint {
  date: string;
  sector: number;
  nifty: number;
}

export function SectorDetailChart({
  data,
  sectorName,
}: {
  data: NormalizedPoint[];
  sectorName: string;
}) {
  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg border border-zinc-200 text-sm text-zinc-500 dark:border-zinc-800">
        Not enough overlapping history to normalize against Nifty 50.
      </div>
    );
  }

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
            dataKey="sector"
            name={sectorName}
            stroke="#10b981"
            strokeWidth={2}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="nifty"
            name="Nifty 50"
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
