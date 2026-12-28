import { Activity, Clock, Cpu, Target } from "lucide-react";
import StatCard from "@/components/dashboard/StatCard";
import {
  formatDurationDays,
  formatMetric,
  formatNumber,
} from "@/utils/formatters";

export default function StatsGrid({ summary }) {
  if (!summary) return null;

  const cards = [
    {
      label: "Total Predictions",
      value: formatNumber(summary.totalPredictions),
      sublabel: "Cumulative inference count",
      icon: Activity,
    },
    {
      label: "Average Predicted Delivery Time",
      value: formatDurationDays(summary.avgPredictedDays),
      sublabel: "Mean estimated transit",
      icon: Clock,
    },
    {
      label: "Active Model",
      value: summary.activeModel?.name || "—",
      sublabel: summary.activeModel?.version
        ? `Version ${summary.activeModel.version}`
        : undefined,
      icon: Cpu,
    },
    {
      label: "Validation RMSE",
      value: `${formatMetric(summary.validationRmse)} days`,
      sublabel: "Holdout validation error",
      icon: Target,
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((card) => (
        <StatCard
          key={card.label}
          label={card.label}
          value={card.value}
          sublabel={card.sublabel}
          icon={card.icon}
        />
      ))}
    </div>
  );
}

