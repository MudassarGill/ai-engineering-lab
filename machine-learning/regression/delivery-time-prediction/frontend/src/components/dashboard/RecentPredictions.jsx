import Link from "next/link";
import { ArrowRight, Eye } from "lucide-react";
import Button from "@/components/ui/Button";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import { formatDate, formatDurationDays } from "@/utils/formatters";

export default function RecentPredictions({ predictions }) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Recent Predictions</CardTitle>
          <p className="mt-0.5 text-xs text-[#64748B]">
            Latest five delivery duration estimates
          </p>
        </div>

        <Button href="/history" variant="secondary" size="sm">
          <span>View All</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </CardHeader>

      {!predictions || predictions.length === 0 ? (
        <EmptyState
          title="No predictions yet"
          description="Generate your first delivery time estimate to see records here."
          action={
            <Button href="/predict" variant="primary" size="sm">
              New Prediction
            </Button>
          }
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-xs font-medium text-[#64748B]">
                <th scope="col" className="px-5 py-3">
                  Prediction ID
                </th>
                <th scope="col" className="px-5 py-3">
                  Product Category
                </th>
                <th scope="col" className="px-5 py-3">
                  Seller Location
                </th>
                <th scope="col" className="px-5 py-3">
                  Customer Location
                </th>
                <th scope="col" className="px-5 py-3 text-right">
                  Predicted Delivery Time
                </th>
                <th scope="col" className="px-5 py-3">
                  Created Date
                </th>
                <th scope="col" className="px-5 py-3 text-right">
                  Action
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {predictions.map((row) => (
                <tr
                  key={row.id}
                  className="hover:bg-[#F8FAFC] transition-colors"
                >
                  <td className="px-5 py-3.5 font-mono text-xs font-medium text-[#0F172A] whitespace-nowrap">
                    {row.id}
                  </td>
                  <td className="px-5 py-3.5 text-sm text-[#0F172A] whitespace-nowrap">
                    {row.productCategory}
                  </td>
                  <td className="px-5 py-3.5 text-sm text-[#64748B] whitespace-nowrap">
                    {row.sellerLocation}
                  </td>
                  <td className="px-5 py-3.5 text-sm text-[#64748B] whitespace-nowrap">
                    {row.customerLocation}
                  </td>
                  <td className="px-5 py-3.5 text-right text-sm font-medium text-[#059669] tabular-nums whitespace-nowrap">
                    {formatDurationDays(row.predictedDays)}
                  </td>
                  <td className="px-5 py-3.5 text-sm text-[#64748B] whitespace-nowrap">
                    {formatDate(row.createdAt)}
                  </td>
                  <td className="px-5 py-3.5 text-right whitespace-nowrap">
                    <Link
                      href={`/history?id=${encodeURIComponent(row.id)}`}
                      aria-label={`View prediction ${row.id}`}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#E2E8F0] bg-white px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F8FAFC] transition-colors"
                    >
                      <Eye className="h-3.5 w-3.5 text-[#64748B]" aria-hidden="true" />
                      <span>View</span>
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

