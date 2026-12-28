import { Inbox } from "lucide-react";

export default function EmptyState({
  title = "No records available",
  description = "There are no items to display right now.",
  action = null,
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-md border border-[#E2E8F0] bg-[#F8FAFC] text-[#64748B]">
        <Inbox className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="mt-3 text-sm font-medium text-[#0F172A]">{title}</h3>
      <p className="mt-1 max-w-sm text-xs text-[#64748B]">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

