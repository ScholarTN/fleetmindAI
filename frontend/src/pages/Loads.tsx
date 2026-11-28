import { Package, Plus } from "lucide-react";
import { useState } from "react";
import { useApi, useAction } from "@/api/hooks";
import type { Load, Page } from "@/api/types";
import { LoadDrawer } from "@/components/LoadDrawer";
import { Card, Empty, Field, Loading, Modal, PageHeader, SearchInput, StatusBadge } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { can, fmt } from "@/lib/format";

const STATUSES = ["", "pending", "assigned", "in_transit", "delivered", "cancelled"];

export function CitySelect({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  const { data } = useApi<{ name: string }[]>(["locations"], "/routes/locations", { staleTime: Infinity });
  return (
    <Field label={label}>
      <select className="input" value={value} onChange={(e) => onChange(e.target.value)} required>
        <option value="">Select a city…</option>
        {data?.map((c) => <option key={c.name}>{c.name}</option>)}
      </select>
    </Field>
  );
}

function NewLoad({ open, onClose }: { open: boolean; onClose: () => void }) {
  const tomorrow = new Date(Date.now() + 86400e3).toISOString().slice(0, 16);
  const later = new Date(Date.now() + 3 * 86400e3).toISOString().slice(0, 16);
  const [f, setF] = useState({ origin: "", dest: "", pickup: tomorrow, delivery: later, commodity: "General Freight", weight_lbs: 30000,
    trailer_type_required: "dry_van", priority: "normal", customer_name: "", rate_usd: 2500 });
  const create = useAction<typeof f, Load>("POST", "/loads", {
    invalidate: ["loads", "board"], success: (l) => `Load ${l.load_number} created (${l.estimated_miles} mi)`,
    body: (v) => {
      const [oc, os] = v.origin.split(", "); const [dc, ds] = v.dest.split(", ");
      return { origin_city: oc, origin_state: os, dest_city: dc, dest_state: ds, pickup_appointment: new Date(v.pickup).toISOString(),
        delivery_appointment: new Date(v.delivery).toISOString(), commodity: v.commodity, weight_lbs: Number(v.weight_lbs),
        trailer_type_required: v.trailer_type_required, priority: v.priority, customer_name: v.customer_name, rate_usd: Number(v.rate_usd) };
    },
  });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal open={open} onClose={onClose} title="Book a new load" wide
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button form="new-load" className="btn-primary" disabled={create.isPending}>Create load</button></>}>
      <form id="new-load" className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); create.mutate(f, { onSuccess: onClose }); }}>
        <CitySelect label="Origin" value={f.origin} onChange={(v) => setF({ ...f, origin: v })} />
        <CitySelect label="Destination" value={f.dest} onChange={(v) => setF({ ...f, dest: v })} />
        <Field label="Pickup appointment"><input className="input" type="datetime-local" value={f.pickup} onChange={set("pickup")} required /></Field>
        <Field label="Delivery appointment"><input className="input" type="datetime-local" value={f.delivery} onChange={set("delivery")} required /></Field>
        <Field label="Customer"><input className="input" value={f.customer_name} onChange={set("customer_name")} required /></Field>
        <Field label="Commodity"><input className="input" value={f.commodity} onChange={set("commodity")} required /></Field>
        <Field label="Weight (lbs)"><input className="input" type="number" min={0} max={80000} value={f.weight_lbs} onChange={set("weight_lbs")} /></Field>
        <Field label="Rate (USD)"><input className="input" type="number" min={0} value={f.rate_usd} onChange={set("rate_usd")} /></Field>
        <Field label="Equipment">
          <select className="input" value={f.trailer_type_required} onChange={set("trailer_type_required")}>
            {["dry_van", "reefer", "flatbed", "step_deck", "tanker", "lowboy"].map((t) => <option key={t} value={t}>{fmt.label(t)}</option>)}
          </select>
        </Field>
        <Field label="Priority">
          <select className="input" value={f.priority} onChange={set("priority")}>
            {["low", "normal", "high", "critical"].map((t) => <option key={t} value={t}>{fmt.label(t)}</option>)}
          </select>
        </Field>
        <p className="text-xs text-muted sm:col-span-2">Miles are calculated automatically from the route.</p>
      </form>
    </Modal>
  );
}

export default function Loads() {
  const { user } = useAuth();
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<Load | null>(null);
  const [creating, setCreating] = useState(false);
  const qs = new URLSearchParams({ limit: "200", ...(status && { status }), ...(search && { search }) });
  const { data, isLoading } = useApi<Page<Load>>(["loads", status, search], `/loads?${qs}`);
  const rows = [...(data?.items ?? [])].sort((a, b) => +new Date(b.pickup_appointment) - +new Date(a.pickup_appointment));

  return (
    <>
      <PageHeader title="Loads" icon={<Package className="h-5 w-5" />} subtitle={`${data?.total ?? "…"} shipments`}
        actions={<>
          <SearchInput value={search} onChange={setSearch} placeholder="Search load, customer, city…" />
          <select className="input w-40" value={status} onChange={(e) => setStatus(e.target.value)}>
            {STATUSES.map((s) => <option key={s} value={s}>{s ? fmt.label(s) : "All statuses"}</option>)}
          </select>
          {can(user?.role, "dispatch") && <button className="btn-primary" onClick={() => setCreating(true)}><Plus className="h-4 w-4" /> New load</button>}
        </>} />
      <Card>
        {isLoading ? <Loading /> : rows.length === 0 ? <Empty title="No loads match" /> : (
          <div className="-m-5 overflow-x-auto">
            <table className="w-full min-w-[900px]">
              <thead className="border-b border-line"><tr>
                {["Load", "Lane", "Customer", "Pickup", "Delivery", "Miles", "Rate", "Priority", "Status"].map((h) => <th key={h} className="table-head">{h}</th>)}
              </tr></thead>
              <tbody className="divide-y divide-line/60">
                {rows.map((l) => (
                  <tr key={l.id} className="cursor-pointer transition hover:bg-elevated/50" onClick={() => setSelected(l)}>
                    <td className="table-cell font-mono font-semibold">{l.load_number}</td>
                    <td className="table-cell">{l.origin_city}, {l.origin_state} → {l.dest_city}, {l.dest_state}</td>
                    <td className="table-cell text-muted">{l.customer_name}</td>
                    <td className="table-cell text-muted">{fmt.dateTime(l.pickup_appointment)}</td>
                    <td className="table-cell text-muted">{fmt.dateTime(l.delivery_actual ?? l.delivery_appointment)}</td>
                    <td className="table-cell">{fmt.num(l.estimated_miles)}</td>
                    <td className="table-cell">{fmt.money(l.rate_usd)}<span className="ml-1 text-xs text-faint">{fmt.money(l.rate_per_mile, 2)}/mi</span></td>
                    <td className="table-cell"><StatusBadge value={l.priority} /></td>
                    <td className="table-cell"><StatusBadge value={l.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <LoadDrawer load={selected} onClose={() => setSelected(null)} />
      <NewLoad open={creating} onClose={() => setCreating(false)} />
    </>
  );
}
