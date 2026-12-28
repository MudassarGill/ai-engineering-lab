"use client";

import { useCallback, useEffect, useState } from "react";
import { Info } from "lucide-react";
import {
  getDashboardData,
  getPredictionActivity,
} from "@/services/dashboardService";
import StatsGrid from "@/components/dashboard/StatsGrid";
import PredictionActivityChart from "@/components/dashboard/PredictionActivityChart";
import RecentPredictions from "@/components/dashboard/RecentPredictions";
import LoadingState from "@/components/ui/LoadingState";
import ErrorState from "@/components/ui/ErrorState";

export default function DashboardOverview() {
  const [range, setRange] = useState("30d");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [chartUpdating, setChartUpdating] = useState(false);
  const [error, setError] = useState(null);

  const loadInitialDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getDashboardData({ range: "30d" });
      setData(result);
    } catch (err) {
      setError(err?.message || "Failed to load dashboard overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadInitialDashboard();
  }, [loadInitialDashboard]);

  async function handleRangeChange(nextRange) {
    if (nextRange === range) return;
    setRange(nextRange);
    setChartUpdating(true);
    try {
      const series = await getPredictionActivity(nextRange);
      setData((prev) => (prev ? { ...prev, activity: series } : prev));
    } catch (err) {
      setError(err?.message || "Failed to update prediction activity.");
    } finally {
      setChartUpdating(false);
    }
  }

  if (loading) {
    return <LoadingState />;
  }

  if (error) {
    return <ErrorState message={error} onRetry={loadInitialDashboard} />;
  }

  return (
    <div className="space-y-6">
      {data?.isMock ? (
        <div
          role="note"
          className="flex items-center gap-2.5 rounded-md border border-[#E2E8F0] bg-white px-4 py-2.5 text-xs text-[#64748B]"
        >
          <Info className="h-4 w-4 shrink-0 text-[#2563EB]" aria-hidden="true" />
          <span>
            Demonstration mode active: displaying mock Olist regression metrics until the FastAPI backend is connected.
          </span>
        </div>
      ) : null}

      <StatsGrid summary={data?.summary} />

      <PredictionActivityChart
        data={data?.activity}
        range={range}
        onRangeChange={handleRangeChange}
        isUpdating={chartUpdating}
      />

      <RecentPredictions predictions={data?.recentPredictions} />
    </div>
  );
}

