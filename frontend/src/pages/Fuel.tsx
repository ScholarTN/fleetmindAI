import { Fuel as FuelIcon, Leaf, Lightbulb, Plus } from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useApi, useAction } from "@/api/hooks";
import type { FuelAnalytics, Page, Truck } from "@/api/types";
import { CHART } from "./Dashboard";
import { Stat } from "@/components/Stat";
import { Card, Field, Loading, Modal, PageHeader, Tabs } from "@/components/ui";
import { fmt } from "@/lib/format";

function LogFuel({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { data: trucks } = useApi<Page<Truck>>(["trucks", ""], "/trucks?limit=300");
  const [f, setF] = useState({ truck_id: "", gallons: 120, price_per_gallon: 3.89, odometer: 0, location: "" });
  const truck = trucks?.items.find((t) => t.id === f.truck_id);
  const create = useAction<typeof f>("POST", "/fuel", { invalidate: ["fuel", "trucks"], success: "Fuel purchase logged",
    body: (v) => ({ ...v, gallons: +v.gallons, price_per_gallon: +v.price_per_gallon, odometer: +v.odometer || truck?.mileage || 0 }) });
  return (
    <Modal open={open} onClose={onClose} title="Log fuel purchase"
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button form="lf" className="btn-primary">Save</button></>}>
      <form id="lf" className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); create.mutate(f, { onSuccess: onClose }); }}>
        <Field label="Tractor" className="sm:col-span-2"><select className="input" value={f.truck_id} onChange={(e) => setF({ ...f, truck_id: e.target.value })} required>
          <option value="">Select…</option>{trucks?.items.map((t) => <option key={t.id} value={t.id}>{t.truck_number} ({fmt.num(t.mileage)} mi)</option>)}</select></Field>
        <Field label="Gallons"><input className="input" type="number" step="0.1" value={f.gallons} onChange={(e) => setF({ ...f, gallons: +e.target.value })} /></Field>
        <Field label="Price / gal"><input className="input" type="number" step="0.001" value={f.price_per_gallon} onChange={(e) => setF({ ...f, price_per_gallon: +e.target.value })} /></Field>
        <Field label="Odometer" hint="Leave 0 to use current odometer"><input className="input" type="number" value={f.odometer} onChange={(e) => setF({ ...f, odometer: +e.target.value })} /></Field>
        <Field label="Location"><input className="input" value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} /></Field>
      </form>
    </Modal>
  );
}

export default function Fuel() {
  const [days, setDays] = useState<"30" | "90" | "180">("90");
  const [logging, setLogging] = useState(false);
  const { data } = useApi<FuelAnalytics>(["fuel", days], `/fuel/analytics?days=${days}`);
  if (!data) return <Loading />;
  const mpg = data.per_truck.filter((t) => t.mpg).sort((a, b) => (b.mpg ?? 0) - (a.mpg ?? 0));
  return (
    <>
      <PageHeader title="Fuel Analytics" icon={<FuelIcon className="h-5 w-5" />} subtitle="Consumption, efficiency and savings opportunities from fuel-card data."
        actions={<>
          <Tabs value={days} onChange={setDays} items={[{ value: "30", label: "30 d" }, { value: "90", label: "90 d" }, { value: "180", label: "180 d" }]} />
          <button className="btn-primary" onClick={() => setLogging(true)}><Plus className="h-4 w-4" /> Log fuel</button>
        </>} />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Fuel spend" value={fmt.compactMoney(data.total_cost)} hint={`${fmt.num(data.total_gallons)} gallons`} trend={data.weekly.map((w) => w.cost)} />
        <Stat label="Fleet MPG" value={data.fleet_avg_mpg ?? "—"} hint="Target 6.8 mpg" tone="ok" />
        <Stat label="Avg diesel price" value={fmt.money(data.avg_price_per_gallon, 3)} hint="per gallon" tone="warn" />
        <Stat label="CO₂ emitted" value={`${fmt.num(data.co2_tonnes, 1)} t`} hint="EPA 10.18 kg/gal" tone="accent" icon={<Leaf className="h-4 w-4" />} />
      </div>
      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Fuel efficiency by tractor" subtitle="Miles per gallon measured between fill-ups; dashed line = fleet average">
          <div className="h-80">
            <ResponsiveContainer>
              <BarChart data={mpg} margin={{ left: -15, right: 10 }}>
                <CartesianGrid stroke={CHART.grid} vertical={false} />
                <XAxis dataKey="truck_number" stroke={CHART.axis} fontSize={10} tickLine={false} axisLine={false} interval={0} angle={-45} textAnchor="end" height={50} />
                <YAxis stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} domain={[4, 8.5]} />
                <Tooltip contentStyle={CHART.tooltip} cursor={{ fill: "rgb(var(--elevated))" }} formatter={(v: number) => [`${v} mpg`, "Efficiency"]} />
                {data.fleet_avg_mpg && <ReferenceLine y={data.fleet_avg_mpg} stroke="rgb(var(--muted))" strokeDasharray="4 4" />}
                <Bar dataKey="mpg" radius={[6, 6, 0, 0]}>
                  {mpg.map((t) => <Cell key={t.truck_id} fill={(t.vs_fleet_pct ?? 0) < -8 ? "rgb(var(--bad))" : (t.vs_fleet_pct ?? 0) < 0 ? "rgb(var(--warn))" : "rgb(var(--ok))"} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title={<span className="flex items-center gap-2"><Lightbulb className="h-4 w-4 text-warn" /> AI insights</span>}>
          {data.insights.length ? <ul className="space-y-3">{data.insights.map((i) => <li key={i} className="rounded-xl border border-line bg-elevated/40 p-3 text-sm leading-relaxed">{i}</li>)}</ul>
            : <p className="text-sm text-muted">All tractors are performing within range.</p>}
        </Card>
      </div>
      <Card className="mt-4" title="Weekly fuel spend">
        <div className="h-56">
          <ResponsiveContainer>
            <BarChart data={data.weekly} margin={{ left: -5 }}>
              <CartesianGrid stroke={CHART.grid} vertical={false} />
              <XAxis dataKey="week" stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} tickFormatter={(w) => fmt.date(w).replace(/, \d{4}/, "")} />
              <YAxis stroke={CHART.axis} fontSize={11} tickLine={false} axisLine={false} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
              <Tooltip contentStyle={CHART.tooltip} cursor={{ fill: "rgb(var(--elevated))" }} formatter={(v: number) => fmt.money(v)} />
              <Bar dataKey="cost" fill="rgb(var(--brand))" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
      <LogFuel open={logging} onClose={() => setLogging(false)} />
    </>
  );
}
