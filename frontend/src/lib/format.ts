export const fmt = {
  money: (n: number | null | undefined, digits = 0) =>
    n == null ? "—" : n.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: digits }),
  compactMoney: (n: number) =>
    n.toLocaleString("en-US", { style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 1 }),
  num: (n: number | null | undefined, digits = 0) =>
    n == null ? "—" : n.toLocaleString("en-US", { maximumFractionDigits: digits }),
  pct: (n: number | null | undefined, digits = 0) => (n == null ? "—" : `${(n * 100).toFixed(digits)}%`),
  hours: (n: number) => `${n.toFixed(1)} h`,
  label: (s: string | null | undefined) => (s ?? "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
  date: (s: string | null | undefined) =>
    s ? new Date(s).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : "—",
  dateTime: (s: string | null | undefined) =>
    s ? new Date(s).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "—",
  relative: (s: string | null | undefined) => {
    if (!s) return "—";
    const diff = (new Date(s).getTime() - Date.now()) / 1000;
    const abs = Math.abs(diff);
    const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
    if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute");
    if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour");
    return rtf.format(Math.round(diff / 86400), "day");
  },
};

export const roleLabel: Record<string, string> = {
  admin: "Administrator", dispatcher: "Dispatcher", driver_manager: "Driver Manager",
  fleet_manager: "Fleet Manager", safety_manager: "Safety Manager",
};

const WRITE: Record<string, string[]> = {
  fleet: ["admin", "fleet_manager"],
  drivers: ["admin", "driver_manager", "fleet_manager"],
  dispatch: ["admin", "dispatcher", "fleet_manager"],
  safety: ["admin", "safety_manager", "dispatcher", "fleet_manager"],
  admin: ["admin"],
};
export const can = (role: string | undefined, area: keyof typeof WRITE) => !!role && WRITE[area].includes(role);
