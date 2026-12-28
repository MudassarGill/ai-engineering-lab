"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  History,
  LayoutDashboard,
  Package,
  PackageCheck,
} from "lucide-react";
import { NAV_ITEMS } from "@/constants/navigation";

const ICON_MAP = {
  LayoutDashboard,
  PackageCheck,
  History,
  BarChart3,
};

export function SidebarContent({ onNavigate }) {
  const pathname = usePathname();

  return (
    <div className="flex h-full flex-col bg-[#101C30] text-white">
      <div className="flex h-16 items-center gap-2.5 border-b border-white/10 px-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#2563EB]">
          <Package className="h-4 w-4 text-white" aria-hidden="true" />
        </div>
        <div>
          <span className="block text-sm font-semibold tracking-tight text-white">
            LogistiQ
          </span>
          <span className="block text-[11px] text-slate-400">
            Delivery Intelligence
          </span>
        </div>
      </div>

      <nav aria-label="Main navigation" className="flex-1 px-3 py-4 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = ICON_MAP[item.icon] || LayoutDashboard;
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);

          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              aria-current={isActive ? "page" : undefined}
              className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-[#2563EB] text-white"
                  : "text-slate-300 hover:bg-white/8 hover:text-white"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-white/10 px-5 py-3.5">
        <p className="text-[11px] font-medium text-slate-400">
          Environment: Demo Mode
        </p>
        <p className="mt-0.5 text-[11px] text-slate-500">
          Olist Regression Platform
        </p>
      </div>
    </div>
  );
}

export default function Sidebar() {
  return (
    <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-60 lg:flex-col">
      <SidebarContent />
    </aside>
  );
}

