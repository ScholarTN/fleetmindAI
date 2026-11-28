import clsx from "clsx";
import {
  Bot, Fuel, LayoutDashboard, LogOut, Map, Menu, Moon, Route, Settings, ShieldAlert, Sun, Truck, Users,
  Wrench, X, ClipboardList, FileBarChart2, Package,
} from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";
import { useLive } from "@/hooks/useLive";
import { roleLabel } from "@/lib/format";
import { Logo } from "./Logo";

interface NavItem { to: string; label: string; icon: typeof Bot; end?: boolean; badge?: string }
const NAV: { section: string; items: NavItem[] }[] = [
  { section: "Operations", items: [
    { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/live", label: "Live Map", icon: Map },
    { to: "/dispatch", label: "Dispatch Board", icon: ClipboardList },
    { to: "/loads", label: "Loads", icon: Package },
    { to: "/incidents", label: "Incidents", icon: ShieldAlert },
  ] },
  { section: "Fleet", items: [
    { to: "/drivers", label: "Drivers", icon: Users },
    { to: "/fleet", label: "Trucks & Trailers", icon: Truck },
    { to: "/maintenance", label: "Maintenance", icon: Wrench },
    { to: "/fuel", label: "Fuel Analytics", icon: Fuel },
  ] },
  { section: "Intelligence", items: [
    { to: "/copilot", label: "AI Copilot", icon: Bot, badge: "AI" },
    { to: "/routes", label: "Route Planner", icon: Route },
    { to: "/reports", label: "Reports", icon: FileBarChart2 },
    { to: "/admin", label: "Admin", icon: Settings },
  ] },
];

function useTheme() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme ?? "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("fm-theme", theme); } catch { /* ignore */ }
  }, [theme]);
  return [theme, () => setTheme((t) => (t === "dark" ? "light" : "dark"))] as const;
}

export function Layout() {
  const { user, logout } = useAuth();
  const { connected } = useLive();
  const [theme, toggleTheme] = useTheme();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  useEffect(() => setOpen(false), [location.pathname]);

  const sidebar = (
    <nav className="flex h-full flex-col">
      <div className="flex items-center justify-between px-5 py-5">
        <Logo />
        <button className="rounded-lg p-1 text-muted lg:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X className="h-5 w-5" /></button>
      </div>
      <div className="flex-1 space-y-6 overflow-y-auto px-3 pb-6">
        {NAV.map((group) => (
          <div key={group.section}>
            <p className="label px-3 pb-2">{group.section}</p>
            <ul className="space-y-0.5">
              {group.items.filter((i) => i.to !== "/admin" || user?.role === "admin").map((item) => (
                <li key={item.to}>
                  <NavLink to={item.to} end={item.end}
                    className={({ isActive }) => clsx(
                      "group flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition",
                      isActive ? "bg-gradient-to-r from-brand/15 to-accent/10 text-ink ring-1 ring-inset ring-brand/25"
                        : "text-muted hover:bg-elevated hover:text-ink")}>
                    {({ isActive }) => (<>
                      <item.icon className={clsx("h-[18px] w-[18px]", isActive ? "text-brand" : "text-faint group-hover:text-muted")} />
                      <span className="flex-1">{item.label}</span>
                      {item.badge && <span className="rounded-md bg-gradient-to-r from-brand to-accent px-1.5 py-0.5 text-[9px] font-bold text-white">{item.badge}</span>}
                    </>)}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-line p-3">
        <div className="flex items-center gap-3 rounded-xl px-2 py-2">
          <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand to-accent text-sm font-bold text-white">
            {user?.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("")}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">{user?.full_name}</p>
            <p className="truncate text-xs text-muted">{roleLabel[user?.role ?? ""]}</p>
          </div>
          <button onClick={logout} className="rounded-lg p-2 text-muted hover:bg-elevated hover:text-bad" title="Sign out" aria-label="Sign out">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </nav>
  );

  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 border-r border-line/70 bg-surface/50 backdrop-blur lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-[900] bg-black/50 lg:hidden" onClick={() => setOpen(false)}>
          <aside className="h-full w-72 border-r border-line bg-surface" onClick={(e) => e.stopPropagation()}>{sidebar}</aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-[500] flex h-14 items-center gap-3 border-b border-line/70 bg-bg/70 px-4 backdrop-blur-xl lg:px-8">
          <button className="rounded-lg p-1.5 text-muted lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <div className="lg:hidden"><Logo compact /></div>
          <div className="flex-1" />
          <div className={clsx("flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium",
            connected ? "border-ok/30 bg-ok/10 text-ok" : "border-line text-faint")}>
            <span className={clsx("h-2 w-2 rounded-full", connected ? "animate-pulse2 bg-ok" : "bg-faint")} />
            {connected ? "Live" : "Offline"}
          </div>
          <NavLink to="/copilot" className="btn-ghost hidden py-1.5 sm:inline-flex"><Bot className="h-4 w-4 text-brand" /> Ask Copilot</NavLink>
          <button onClick={toggleTheme} className="rounded-xl border border-line p-2 text-muted hover:text-ink" aria-label="Toggle theme">
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </header>
        <main className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-[1500px] px-4 py-6 lg:px-8 lg:py-8"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}


