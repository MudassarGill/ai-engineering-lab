export function Card({ children, className = "" }) {
  return (
    <section
      className={`bg-white border border-[#E2E8F0] rounded-lg shadow-[0_1px_2px_rgba(15,23,42,0.04)] ${className}`.trim()}
    >
      {children}
    </section>
  );
}

export function CardHeader({ children, className = "" }) {
  return (
    <div
      className={`px-5 py-4 border-b border-[#E2E8F0] flex items-center justify-between gap-4 ${className}`.trim()}
    >
      {children}
    </div>
  );
}

export function CardTitle({ children, className = "" }) {
  return (
    <h2 className={`text-sm font-semibold text-[#0F172A] ${className}`.trim()}>
      {children}
    </h2>
  );
}

export function CardContent({ children, className = "" }) {
  return <div className={`p-5 ${className}`.trim()}>{children}</div>;
}

