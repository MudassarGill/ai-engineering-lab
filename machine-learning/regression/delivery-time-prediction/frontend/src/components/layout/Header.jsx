"use client";

import { usePathname } from "next/navigation";
import { Menu, Plus } from "lucide-react";
import Button from "@/components/ui/Button";
import { getPageTitle } from "@/constants/navigation";

export default function Header({ onOpenMobileSidebar }) {
  const pathname = usePathname();
  const title = getPageTitle(pathname);

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-[#E2E8F0] bg-white px-4 sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileSidebar}
          aria-label="Open navigation menu"
          className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[#E2E8F0] text-[#0F172A] hover:bg-[#F8FAFC] lg:hidden cursor-pointer"
        >
          <Menu className="h-4 w-4" aria-hidden="true" />
        </button>
        <h1 className="text-base font-semibold text-[#0F172A] sm:text-lg">
          {title}
        </h1>
      </div>

      <Button href="/predict" variant="primary" size="md">
        <Plus className="h-4 w-4" aria-hidden="true" />
        <span>New Prediction</span>
      </Button>
    </header>
  );
}

