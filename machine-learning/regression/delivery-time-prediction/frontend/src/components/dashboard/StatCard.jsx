import { Card } from "@/components/ui/Card";

export default function StatCard({ label, value, icon: Icon, sublabel }) {
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium text-[#64748B] truncate">{label}</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-[#0F172A] tabular-nums">
            {value}
          </p>
          {sublabel ? (
            <p className="mt-1 text-xs text-[#64748B] truncate">{sublabel}</p>
          ) : null}
        </div>
        {Icon ? (
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-[#E2E8F0] bg-[#F8FAFC] text-[#2563EB]">
            <Icon className="h-4 w-4" aria-hidden="true" />
          </div>
        ) : null}
      </div>
    </Card>
  );
}

