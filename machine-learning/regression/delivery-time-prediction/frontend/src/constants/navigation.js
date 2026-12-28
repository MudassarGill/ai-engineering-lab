export const NAV_ITEMS = [
  {
    label: "Dashboard",
    href: "/",
    icon: "LayoutDashboard",
  },
  {
    label: "Delivery Prediction",
    href: "/predict",
    icon: "PackageCheck",
  },
  {
    label: "Prediction History",
    href: "/history",
    icon: "History",
  },
  {
    label: "Model Analytics",
    href: "/analytics",
    icon: "BarChart3",
  },
];

export const ROUTE_TITLES = {
  "/": "Dashboard",
  "/predict": "Delivery Prediction",
  "/history": "Prediction History",
  "/analytics": "Model Analytics",
};

export function getPageTitle(pathname) {
  if (!pathname) return "Dashboard";
  if (ROUTE_TITLES[pathname]) return ROUTE_TITLES[pathname];
  const matched = NAV_ITEMS.find(
    (item) => item.href !== "/" && pathname.startsWith(item.href)
  );
  return matched ? matched.label : "Dashboard";
}

