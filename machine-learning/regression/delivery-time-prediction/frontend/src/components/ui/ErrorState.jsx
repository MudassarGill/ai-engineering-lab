import { AlertCircle } from "lucide-react";
import Button from "@/components/ui/Button";

export default function ErrorState({
  title = "Unable to load data",
  message = "An unexpected error occurred while fetching dashboard metrics.",
  onRetry,
}) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center"
    >
      <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md bg-red-50 text-red-600">
        <AlertCircle className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-[#0F172A]">{title}</h3>
      <p className="mt-1 text-xs text-[#64748B]">{message}</p>
      {onRetry ? (
        <div className="mt-4">
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Retry
          </Button>
        </div>
      ) : null}
    </div>
  );
}

