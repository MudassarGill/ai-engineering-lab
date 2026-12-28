export default function LoadingState({ label = "Loading dashboard data..." }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="space-y-6"
    >
      <span className="sr-only">{label}</span>
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((item) => (
          <div
            key={item}
            className="h-28 rounded-lg border border-[#E2E8F0] bg-white p-5 animate-pulse"
          >
            <div className="h-3 w-24 rounded bg-[#E2E8F0]" />
            <div className="mt-4 h-7 w-28 rounded bg-[#E2E8F0]" />
          </div>
        ))}
      </div>
      <div className="h-80 rounded-lg border border-[#E2E8F0] bg-white p-5 animate-pulse" />
      <div className="h-64 rounded-lg border border-[#E2E8F0] bg-white p-5 animate-pulse" />
    </div>
  );
}

