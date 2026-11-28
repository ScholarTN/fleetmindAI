import { AlertTriangle, ArrowUpRight, Bot, CircleDollarSign, Clock, Fuel, Gauge, Package, Truck, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApi } from "@/api/hooks";
import type { Dashboard as D, EtaResult, LivePosition } from "@/api/types";
import { FleetMap, useMergedPositions } from "@/components/FleetMap";
import { Stat } from "@/components/Stat";
import { Badge, Card, Empty, Loading, PageHeader } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { fmt } from "@/lib/format";

export const CHART = {
  grid: "rgb(var(--line) / .6)", axis: "rgb(var(--faint))",
  tooltip: { background: "rgb(var(--elevated))", border: "1px solid rgb(var(--line))", borderRadius: 12, fontSize: 12, color: "rgb(var(--ink))" },
  palette: ["rgb(var(--brand))", "rgb(var(--accent))", "rgb(var(--ok))", "rgb(var(--warn))", "rgb(var(--info))", "rgb(var(--bad))", "rgb(var(--faint))"],
};

const LOAD_COLORS: Record<string, string> = {
  pending: "rgb(var(--warn))", assigned: "rgb(var(--info))", at_pickup: "rgb(var(--info))", loaded: "rgb(var(--accent))",
  in_transit: "rgb(var(--brand))", at_delivery: "rgb(var(--accent))", delivered: "rgb(var(--ok))", cancelled: "rgb(var(--faint))",
};

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

export default function Dashboard() {
  const { user } = useAuth();
  const { data, isLoading } = useApi<D>(["dashboard"], "/analytics/dashboard", { refetchInterval: 30_000 });
  const { data: live } = useApi<LivePosition[]>(["live"], "/analytics/live", { refetchInterval: 60_000 });
  const { data: risk } = useApi<EtaResult[]>(["loads", "at-risk"], "/loads/at-risk");
  const positions = useMergedPositions(live);

  if (isLoading || !data) return <Loading label="Loading operations overview…" />;
  const k = data.kpis;
  const trend = data.trend.map((t) => ({ ...t, label: new Date(t.date + "T12:00:00").toLocaleDateString("en-US", { month: "short", day: "numeric" }) }));
  const loadMix = Object.entries(data.loads.by_status).filter(([s, v]) => v > 0 && s !== "delivered" && s !== "cancelled").map(([name, value]) => ({ name, value }));

  return (
    <>
      <PageHeader title={`${greeting()}, ${user?.full_name.split(" ")[0]}`} subtitle="Here's what's happening across your fleet right now."
        actions={<Link to="/copilot" className="btn-primary"><Bot className="h-4 w-4" /> Ask for a briefing</Link>} />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Revenue · 30 days" value={fmt.compactMoney(k.revenue_30d)} hint={`${fmt.money(k.rate_per_mile_30d, 2)} per loaded mile`}
          icon={<CircleDollarSign className="h-4 w-4" />} trend={trend.map((t) => t.revenue)} />
        <Stat label="Active loads" value={k.active_loads} hint={`${k.in_transit} in transit · ${k.pending_loads} awaiting dispatch`}
          icon={<Package className="h-4 w-4" />} tone="accent" trend={trend.map((t) => t.loads)} />
        <Stat label="On-time delivery" value={fmt.pct(k.on_time_rate_30d, 1)} hint={`${k.delivered_30d} deliveries in 30 days`}
          icon={<Clock className="h-4 w-4" />} tone="ok" />
        <Stat label="Fleet utilization" value={fmt.pct(k.fleet_utilization)} hint={`${k.available_trucks} trucks · ${k.available_drivers} drivers available`}
          icon={<Gauge className="h-4 w-4" />} tone="warn" />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Revenue & volume" subtitle="Delivered loads, last 14 complete days">
          <div className="h-64">
            <ResponsiveContainer>
              <AreaChart data={trend} margin={{ left: -10, right: 8, top: 8 }}>
                <defs>
                  <linearGradient id="rev" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="rgb(var(--brand))" stopOpacity={0.35} /><stop offset="100%" stopColor="rgb(var(--brand))" stopOpacity={0} /></linearGradient>
                </defs>
                <CartesianGrid stroke={CHART.grid} vertical={false} />
                <XAxis dataKey="label" stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                <Tooltip contentStyle={CHART.tooltip} formatter={(v: number, n) => (n === "revenue" ? fmt.money(v) : v)} />
                <Area type="monotone" dataKey="revenue" stroke="rgb(var(--brand))" strokeWidth={2.5} fill="url(#rev)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Load pipeline" subtitle="Open loads by stage">
          <div className="flex items-center gap-4">
            <div className="h-44 w-44 shrink-0">
              <ResponsiveContainer>
                <PieChart>
                  <Pie data={loadMix} dataKey="value" nameKey="name" innerRadius={52} outerRadius={78} paddingAngle={3} stroke="none">
                    {loadMix.map((d) => <Cell key={d.name} fill={LOAD_COLORS[d.name]} />)}
                  </Pie>
                  <Tooltip contentStyle={CHART.tooltip} formatter={(v: number, n: string) => [v, fmt.label(n)]} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="flex-1 space-y-2 text-sm">
              {loadMix.map((d) => (
                <li key={d.name} className="flex items-center justify-between">
                  <span className="flex items-center gap-2 text-muted"><span className="h-2.5 w-2.5 rounded-full" style={{ background: LOAD_COLORS[d.name] }} />{fmt.label(d.name)}</span>
                  <span className="font-semibold">{d.value}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="mt-4 grid grid-cols-3 gap-2 border-t border-line pt-4 text-center">
            <div><p className="label">Fuel 30d</p><p className="mt-1 text-sm font-semibold">{fmt.compactMoney(k.fuel_cost_30d)}</p></div>
            <div><p className="label">Maint. 30d</p><p className="mt-1 text-sm font-semibold">{fmt.compactMoney(k.maintenance_cost_30d)}</p></div>
            <div><p className="label">Cost ratio</p><p className="mt-1 text-sm font-semibold">{fmt.pct(k.operating_ratio_30d)}</p></div>
          </div>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Live fleet" subtitle={`${positions.filter((p) => p.status === "in_transit").length} trucks moving now`}
          action={<Link to="/live" className="btn-ghost py-1 text-xs">Open map <ArrowUpRight className="h-3.5 w-3.5" /></Link>}>
          <FleetMap trucks={positions} height={360} />
        </Card>
        <Card title="Needs attention" subtitle="Generated from live data" action={<Badge tone={k.critical_incidents ? "bad" : "ok"}>{data.alerts.length}</Badge>}>
          {data.alerts.length === 0 ? <Empty title="All clear" hint="No alerts right now." /> : (
            <ul className="max-h-[360px] space-y-2 overflow-y-auto pr-1">
              {data.alerts.map((a, i) => (
                <li key={i} className="flex gap-3 rounded-xl border border-line/70 bg-elevated/40 p-3">
                  <AlertTriangle className={`mt-0.5 h-4 w-4 shrink-0 ${a.level === "critical" ? "text-bad" : a.level === "warning" ? "text-warn" : "text-info"}`} />
                  <div className="min-w-0">
                    <p className="text-sm font-medium leading-snug">{a.title}</p>
                    <p className="mt-0.5 text-xs text-muted">{fmt.label(a.category)}{a.detail ? ` · ${a.detail}` : ""}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card title="Delivery risk" subtitle="AI ETA prediction for active loads" action={<Link to="/loads" className="text-xs text-brand">All loads</Link>}>
          {!risk?.length ? <Empty title="Every load is on schedule" /> : (
            <ul className="space-y-3">
              {risk.slice(0, 5).map((r) => (
                <li key={r.load_id} className="flex items-center justify-between gap-3">
                  <div>
                    <p className="font-mono text-sm font-semibold">{r.load_number}</p>
                    <p className="text-xs text-muted">ETA {fmt.dateTime(r.eta)} · {r.slack_hours! > 0 ? "+" : ""}{r.slack_hours} h slack</p>
                  </div>
                  <Badge tone={r.risk === "high" ? "bad" : "warn"}>{fmt.pct(r.on_time_probability)} on-time</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Top lanes" subtitle="By booked revenue">
          <div className="h-56">
            <ResponsiveContainer>
              <BarChart data={data.top_lanes} layout="vertical" margin={{ left: 10, right: 10 }}>
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="lane" width={78} stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={CHART.tooltip} formatter={(v: number) => fmt.money(v)} cursor={{ fill: "rgb(var(--elevated))" }} />
                <Bar dataKey="revenue" radius={[0, 6, 6, 0]} fill="rgb(var(--accent))" barSize={14} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Fleet health">
          <div className="space-y-4">
            {[
              { icon: Users, label: "Drivers available", value: `${data.drivers.by_availability.available ?? 0} / ${data.drivers.total}`, sub: `Avg safety score ${data.drivers.avg_safety_score}` },
              { icon: Truck, label: "Trucks in maintenance", value: data.trucks.by_status.maintenance ?? 0, sub: `${data.trucks.service_due_14d} due for service within 14 days` },
              { icon: AlertTriangle, label: "Open incidents", value: data.incidents.open, sub: `${k.critical_incidents} high or critical` },
              { icon: Fuel, label: "Drivers low on hours", value: data.drivers.low_hos, sub: "Under 2 h of drive time left" },
            ].map((row) => (
              <div key={row.label} className="flex items-center gap-3">
                <div className="grid h-9 w-9 place-items-center rounded-xl bg-elevated text-muted"><row.icon className="h-4 w-4" /></div>
                <div className="flex-1"><p className="text-sm font-medium">{row.label}</p><p className="text-xs text-muted">{row.sub}</p></div>
                <p className="text-lg font-bold">{row.value}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}
