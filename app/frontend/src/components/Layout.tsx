import {
  BarChart3,
  Bug,
  Crosshair,
  LayoutDashboard,
  Settings,
  ShoppingCart,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import clsx from "clsx";

const NAV = [
  { to: "/", icon: LayoutDashboard, label: "Overview" },
  { to: "/leads", icon: Crosshair, label: "Leads" },
  { to: "/trades", icon: ShoppingCart, label: "Trades" },
  { to: "/scraper", icon: Bug, label: "Scraper" },
  { to: "/settings", icon: Settings, label: "Settings" },
] as const;

export default function Layout() {
  return (
    <div className="flex h-screen">
      <aside className="w-56 shrink-0 border-r border-gray-200 bg-white flex flex-col">
        <div className="px-5 py-5 text-lg font-bold tracking-tight">
          Middleman
        </div>
        <nav className="flex-1 px-3 space-y-1">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                clsx(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-gray-100 text-gray-900"
                    : "text-gray-500 hover:bg-gray-50 hover:text-gray-700",
                )
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="px-5 py-4 text-xs text-gray-400">v0.1.0</div>
      </aside>

      <main className="flex-1 overflow-y-auto p-6">
        <Outlet />
      </main>
    </div>
  );
}
