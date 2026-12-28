"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";

const RANGES = [
  { key: "7d", label: "7D" },
  { key: "30d", label: "30D" },
  { key: "90d", label: "90D" },
];

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload || !payload.length) return null;

  return (
    <div className="rounded-md border border-[#E2E8F0] bg-white px-3 py-2 shadow-sm">
      <p className="text-xs font-medium text-[#64748B]">{label}</p>
      <p className="mt-0.5 text-sm font-semibold text-[#0F172A] tabular-nums">
        {payload[0].value} predictions
      </p>
    </div>
  );
}

export default function PredictionActivityChart({
  data,
  range,
  onRangeChange,
  isUpdating = false,
}) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Prediction Activity</CardTitle>
          <p className="mt-0.5 text-xs text-[#64748B]">
            Daily delivery time predictions generated over the selected window
          </p>
        </div>

        <div
          role="group"
          aria-label="Select time range"
          className="inline-flex rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-0.5"
        >
          {RANGES.map((item) => {
            const active = range === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => onRangeChange(item.key)}
                aria-pressed={active}
                className={`rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  active
                    ? "bg-white text-[#0F172A] shadow-xs border border-[#E2E8F0]"
                    : "text-[#64748B] hover:text-[#0F172A] border border-transparent"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>
      </CardHeader>

      <CardContent>
        {!data || data.length === 0 ? (
          <EmptyState
            title="No activity recorded"
            description="No prediction activity was found for the selected time range."
          />
        ) : (
          <div
            className={`h-72 w-full transition-opacity ${
              isUpdating ? "opacity-60" : "opacity-100"
            }`}
          >
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={data}
                margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
              >
                <CartesianGrid
                  stroke="#E2E8F0"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="date"
                  tick={{ fill: "#64748B", fontSize: 12 }}
                  axisLine={{ stroke: "#E2E8F0" }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: "#64748B", fontSize: 12 }}
                  axisLine={false}
                  tickLine={false}
                  allowDecimals={false}
                />
                <Tooltip content={<CustomTooltip />} />
                <Area
                  type="monotone"
                  dataKey="predictions"
                  stroke="#2563EB"
                  strokeWidth={2}
                  fill="#2563EB"
                  fillOpacity={0.08}
                  activeDot={{ r: 4, fill: "#2563EB", stroke: "#FFFFFF", strokeWidth: 2 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

