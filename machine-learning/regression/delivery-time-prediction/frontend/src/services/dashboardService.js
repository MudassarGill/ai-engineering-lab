import {
  MOCK_ACTIVITY_SERIES,
  MOCK_DASHBOARD_SUMMARY,
  MOCK_RECENT_PREDICTIONS,
} from "@/data/mockDashboard";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

const USE_MOCK_DATA = process.env.NEXT_PUBLIC_USE_MOCK_DATA !== "false";

function simulateLatency(ms = 220) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Fetches dashboard summary KPIs, activity series, and recent predictions.
 *
 * Future FastAPI integration endpoints:
 * - GET ${API_BASE_URL}/dashboard/summary
 * - GET ${API_BASE_URL}/predictions?limit=5
 * - GET ${API_BASE_URL}/models
 */
export async function getDashboardData({ range = "30d" } = {}) {
  if (USE_MOCK_DATA) {
    await simulateLatency();
    return {
      summary: MOCK_DASHBOARD_SUMMARY,
      activity: MOCK_ACTIVITY_SERIES[range] || MOCK_ACTIVITY_SERIES["30d"],
      recentPredictions: MOCK_RECENT_PREDICTIONS.slice(0, 5),
      isMock: true,
    };
  }

  const [summaryRes, predictionsRes] = await Promise.all([
    fetch(`${API_BASE_URL}/dashboard/summary?range=${encodeURIComponent(range)}`),
    fetch(`${API_BASE_URL}/predictions?limit=5`),
  ]);

  if (!summaryRes.ok || !predictionsRes.ok) {
    throw new Error("Failed to load dashboard data from backend service.");
  }

  const summary = await summaryRes.json();
  const predictions = await predictionsRes.json();

  return {
    summary,
    activity: summary.activity || [],
    recentPredictions: predictions.items || [],
    isMock: false,
  };
}

/**
 * Fetches only the prediction activity time series for a selected range.
 */
export async function getPredictionActivity(range = "30d") {
  if (USE_MOCK_DATA) {
    await simulateLatency(120);
    return MOCK_ACTIVITY_SERIES[range] || MOCK_ACTIVITY_SERIES["30d"];
  }

  const res = await fetch(
    `${API_BASE_URL}/dashboard/summary?range=${encodeURIComponent(range)}`
  );
  if (!res.ok) {
    throw new Error("Failed to load prediction activity.");
  }
  const data = await res.json();
  return data.activity || [];
}

