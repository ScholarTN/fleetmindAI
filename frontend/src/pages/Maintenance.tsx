import { CalendarPlus, Wrench } from "lucide-react";
import { useState } from "react";
import { useApi, useAction } from "@/api/hooks";
import type { MaintenanceRecord, MaintenanceRisk, Page, Truck } from "@/api/types";
import { RISK_TONE } from "./Fleet";
import { Stat } from "@/components/Stat";
import { Badge, Bar, Card, Empty, Field, Loading, Modal, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { can, fmt } from "@/lib/format";

const TYPES = ["preventive", "oil_change", "tires", "brakes", "engine", "transmission", "electrical", "inspection", "repair"];

function Schedule({ open, onClose, truckId }: { open: boolean; onClose: () => void; truckId?: string }) {
  const { data: trucks } = useApi<Page<Truck>>(["trucks", ""], "/trucks?limit=300");
  const [f, setF] = useState({ truck_id: truckId ?? "", maintenance_type: "preventive", description: "PM-A service", scheduled_date: new Date(Date.now() + 3 * 864e5).toISOString().slice(0, 10), cost_usd: 550, vendor: "In-house shop" });
  const create = useAction<typeof f>("POST", "/maintenance", { invalidate: ["maintenance", "trucks"], success: "Service scheduled", body: (v) => ({ ...v, cost_usd: Number(v.cost_usd) }) });
  return (
    <Modal open={open} onClose={onClose} title="Schedule maintenance"
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button form="sm" className="btn-primary">Schedule</button></>}>
      <form id="sm" className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); create.mutate(f, { onSuccess: onClose }); }}>
        <Field label="Tractor"><select className="input" value={f.truck_id} onChange={(e) => setF({ ...f, truck_id: e.target.value })} required>
          <option value="">Select…</option>{trucks?.items.map((t) => <option key={t.id} value={t.id}>{t.truck_number} — {t.make} {t.model}</option>)}</select></Field>
        <Field label="Type"><select className="input" value={f.maintenance_type} onChange={(e) => setF({ ...f, maintenance_type: e.target.value })}>
          {TYPES.map((t) => <option key={t} value={t}>{fmt.label(t)}</option>)}</select></Field>
        <Field label="Date"><input className="input" type="date" value={f.scheduled_date} onChange={(e) => setF({ ...f, scheduled_date: e.target.value })} required /></Field>
        <Field label="Estimated cost"><input className="input" type="number" value={f.cost_usd} onChange={(e) => setF({ ...f, cost_usd: +e.target.value })} /></Field>
        <Field label="Description" className="sm:col-span-2"><input className="input" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} required /></Field>
        <Field label="Vendor" className="sm:col-span-2"><input className="input" value={f.vendor} onChange={(e) => setF({ ...f, vendor: e.target.value })} /></Field>
      </form>
    </Modal>
  );
}

function RecordRow({ r, truck, writable }: { r: MaintenanceRecord; truck?: Truck; writable: boolean }) {
  const start = useAction("POST", `/maintenance/${r.id}/start`, { invalidate: ["maintenance", "trucks"], success: "Work started — truck moved to shop" });
  const done = useAction("POST", `/maintenance/${r.id}/complete`, { invalidate: ["maintenance", "trucks"], success: "Work completed — truck returned to service" });
  return (
    <tr className="hover:bg-elevated/40">
      <td className="table-cell font-mono font-semibold">{truck?.truck_number ?? "—"}</td>
      <td className="table-cell">{fmt.label(r.maintenance_type)}</td>
      <td className="table-cell text-muted">{r.description}</td>
      <td className="table-cell text-muted">{fmt.date(r.completed_date ?? r.scheduled_date)}</td>
      <td className="table-cell">{fmt.money(r.cost_usd)}</td>
      <td className="table-cell"><StatusBadge value={r.status} /></td>
      <td className="table-cell text-right">
        {writable && r.status === "scheduled" && <button className="btn-ghost py-1 text-xs" onClick={() => start.mutate({})}>Start</button>}
        {writable && r.status === "in_progress" && <button className="btn-primary py-1 text-xs" onClick={() => done.mutate({})}>Complete</button>}
      </td>
    </tr>
  );
}

export default function Maintenance() {
  const { user } = useAuth();
  const writable = can(user?.role, "fleet");
  const [tab, setTab] = useState<"forecast" | "records">("forecast");
  const [status, setStatus] = useState("");
  const [scheduling, setScheduling] = useState<string | null>(null);
  const { data: forecast, isLoading } = useApi<MaintenanceRisk[]>(["trucks", "forecast"], "/trucks/maintenance-forecast");
  const { data: records } = useApi<Page<MaintenanceRecord>>(["maintenance", status], `/maintenance?limit=300${status ? `&status=${status}` : ""}`);
  const { data: trucks } = useApi<Page<Truck>>(["trucks", ""], "/trucks?limit=300");
  const truckById = Object.fromEntries((trucks?.items ?? []).map((t) => [t.id, t]));
  if (isLoading || !forecast) return <Loading />;
  const count = (lvl: string) => forecast.filter((f) => f.risk_level === lvl).length;
  const spend = (records?.items ?? []).filter((r) => r.status === "completed").reduce((s, r) => s + r.cost_usd, 0);

  return (
    <>
      <PageHeader title="Maintenance" icon={<Wrench className="h-5 w-5" />} subtitle="Predictive risk scoring and the service schedule."
        actions={<>
          <Tabs value={tab} onChange={setTab} items={[{ value: "forecast", label: "Predictive forecast" }, { value: "records", label: "Service records" }]} />
          {writable && <button className="btn-primary" onClick={() => setScheduling("")}><CalendarPlus className="h-4 w-4" /> Schedule</button>}
        </>} />
      <div className="mb-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Critical risk" value={count("critical")} tone="bad" hint="Service within 48 hours" />
        <Stat label="High risk" value={count("high")} tone="warn" hint="Service this week" />
        <Stat label="In the shop" value={(records?.items ?? []).filter((r) => r.status === "in_progress").length} tone="accent" hint="Work in progress" />
        <Stat label="Maintenance spend" value={fmt.compactMoney(spend)} hint="Completed work on record" />
      </div>
      {tab === "forecast" ? (
        <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {forecast.map((f) => (
            <div key={f.truck_id} className="card p-4">
              <div className="flex items-start justify-between">
                <div>
                  <p className="font-mono font-semibold">{f.truck_number}</p>
                  <p className="text-xs text-muted">{f.make} {f.model} · {fmt.label(f.status)}</p>
                </div>
                <Badge tone={RISK_TONE[f.risk_level]}>{fmt.label(f.risk_level)} · {f.risk_score}</Badge>
              </div>
              <Bar className="mt-3" value={f.risk_score} tone={RISK_TONE[f.risk_level]} />
              <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                <div><p className="label">Failure 30d</p><p className="mt-0.5 font-semibold">{fmt.pct(f.failure_probability_30d)}</p></div>
                <div><p className="label">Service in</p><p className="mt-0.5 font-semibold">{f.days_to_service} d</p></div>
                <div><p className="label">Since svc</p><p className="mt-0.5 font-semibold">{fmt.num(f.miles_since_service)} mi</p></div>
              </div>
              <ul className="mt-3 space-y-0.5 text-xs text-muted">{f.factors.slice(0, 3).map((x) => <li key={x}>• {x}</li>)}</ul>
              <div className="mt-3 flex items-center justify-between gap-2 border-t border-line pt-3">
                <p className="text-xs text-muted">{f.recommended_action}</p>
                {writable && f.risk_level !== "low" && <button className="btn-ghost shrink-0 py-1 text-xs" onClick={() => setScheduling(f.truck_id)}>Schedule</button>}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <Card action={<select className="input w-40" value={status} onChange={(e) => setStatus(e.target.value)}>
          {["", "scheduled", "in_progress", "completed"].map((s) => <option key={s} value={s}>{s ? fmt.label(s) : "All"}</option>)}</select>} title="Service records">
          {!records?.items.length ? <Empty title="No records" /> : (
            <div className="-mx-5 overflow-x-auto">
              <table className="w-full min-w-[800px]">
                <thead className="border-b border-line"><tr>{["Truck", "Type", "Description", "Date", "Cost", "Status", ""].map((h) => <th key={h} className="table-head">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-line/60">{records.items.map((r) => <RecordRow key={r.id} r={r} truck={truckById[r.truck_id]} writable={writable} />)}</tbody>
              </table>
            </div>
          )}
        </Card>
      )}
      {scheduling !== null && <Schedule open onClose={() => setScheduling(null)} truckId={scheduling || undefined} />}
    </>
  );
}
