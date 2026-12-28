import Link from "next/link";

const VARIANT_CLASSES = {
  primary:
    "bg-[#2563EB] text-white hover:bg-[#1D4ED8] focus-visible:outline-[#2563EB] border border-transparent",
  secondary:
    "bg-white text-[#0F172A] hover:bg-[#F8FAFC] focus-visible:outline-[#2563EB] border border-[#E2E8F0]",
  ghost:
    "bg-transparent text-[#64748B] hover:text-[#0F172A] hover:bg-[#F1F5F9] focus-visible:outline-[#2563EB] border border-transparent",
};

const SIZE_CLASSES = {
  sm: "h-8 px-3 text-xs gap-1.5",
  md: "h-9 px-4 text-sm gap-2",
};

export default function Button({
  children,
  variant = "primary",
  size = "md",
  href,
  className = "",
  type = "button",
  ...props
}) {
  const baseClasses =
    "inline-flex items-center justify-center rounded-md font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 disabled:opacity-50 disabled:pointer-events-none cursor-pointer";
  const combined = `${baseClasses} ${VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary} ${SIZE_CLASSES[size] || SIZE_CLASSES.md} ${className}`.trim();

  if (href) {
    return (
      <Link href={href} className={combined} {...props}>
        {children}
      </Link>
    );
  }

  return (
    <button type={type} className={combined} {...props}>
      {children}
    </button>
  );
}

