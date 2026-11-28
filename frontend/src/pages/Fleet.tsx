import { Container, Plus, Truck as TruckIcon } from "lucide-react";
import { useState } from "react";
import { useApi, useAction } from "@/api/hooks";
import type { Driver, MaintenanceRisk, Page, Trailer, Truck } from "@/api/types";
import { CitySelect } from "./Loads";
import { Bar, Card, Drawer, Empty, Field, KeyValue, Loading, Modal, PageHeader, Ring, SearchInput, StatusBadge, Tabs } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { can, fmt } from "@/lib/format";

export const RISK_TONE = { low: "ok", medium: "warn", high: "bad", critical: "bad" } as const;

function TruckDrawer({ truck, onClose }: { truck: Truck; onClose: () => void }) {
  const { user } = useAuth();
  const { data: risk } = useApi<MaintenanceRisk>(["trucks", truck.id, "risk"], `/trucks/${truck.id}/maintenance-risk`);
  const { data: drivers } = useApi<Page<Driver>>(["drivers", "all"], "/drivers?limit=300");
  const assign = useAction<{ driver_id: string | null }>("POST", `/trucks/${truck.id}/assign-driver`, { invalidate: ["trucks", "drivers"], success: "Driver assignment updated" });
  const status = useAction<{ status: string }>("PATCH", `/trucks/${truck.id}`, { invalidate: ["trucks"], success: "Truck updated" });
  const writable = can(user?.role, "fleet");
  return (
    <Drawer open onClose={onClose} title={`${truck.truck_number} · ${truck.year} ${truck.make} ${truck.model}`}
      subtitle={<span className="flex items-center gap-2"><StatusBadge value={truck.status} /> {truck.current_location}</span>}>
      <div className="space-y-6">
        {risk && (
          <div className="flex items-center gap-5 rounded-2xl border border-line bg-elevated/40 p-4">
            <Ring value={risk.risk_score} tone={RISK_TONE[risk.risk_level]} />
            <div className="flex-1">
              <p className="label">Predictive maintenance</p>
              <p className="mt-1 font-semibold">{fmt.label(risk.risk_level)} risk · {fmt.pct(risk.failure_probability_30d)} 30-day failure probability</p>
              <p className="mt-1 text-xs text-muted">{risk.recommended_action}</p>
              <ul className="mt-2 space-y-0.5 text-xs text-muted">{risk.factors.map((f) => <li key={f}>• {f}</li>)}</ul>
            </div>
          </div>
        )}
        <div className="grid grid-cols-2 gap-4">
          <div><div className="mb-1 flex justify-between text-xs text-muted"><span>Fuel</span><span>{truck.fuel_level.toFixed(0)}%</span></div><Bar value={truck.fuel_level} tone={truck.fuel_level < 25 ? "bad" : "ok"} /></div>
          <div><div className="mb-1 flex justify-between text-xs text-muted"><span>Service interval</span><span>{fmt.num(truck.miles_since_service)} / {fmt.num(truck.service_interval_miles)} mi</span></div><Bar value={truck.miles_since_service} max={truck.service_interval_miles} tone={truck.miles_since_service > truck.service_interval_miles ? "bad" : "brand"} /></div>
        </div>
        <KeyValue items={[
          ["Odometer", `${fmt.num(truck.mileage)} mi`], ["Fuel type", fmt.label(truck.fuel_type)],
          ["VIN", <span key="v" className="font-mono text-xs">{truck.vin}</span>], ["Plate", truck.license_plate],
          ["Last service", fmt.date(truck.last_service_date)], ["Next service", fmt.date(truck.next_service_date)],
        ]} />
        {writable && (
          <div className="space-y-3">
            <Field label="Assigned driver">
              <select className="input" value={truck.assigned_driver_id ?? ""} disabled={!!truck.current_load_id}
                onChange={(e) => assign.mutate({ driver_id: e.target.value || null })}>
                <option value="">— Unassigned —</option>
                {drivers?.items.map((d) => <option key={d.id} value={d.id}>{d.full_name} ({d.current_location})</option>)}
              </select>
            </Field>
            {!truck.current_load_id && (
              <div className="flex flex-wrap gap-2">
                {["available", "maintenance", "out_of_service"].filter((s) => s !== truck.status).map((s) => (
                  <button key={s} className="btn-ghost text-xs" onClick={() => status.mutate({ status: s })}>Set {fmt.label(s)}</button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </Drawer>
  );
}

function NewTruck({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [f, setF] = useState({ truck_number: "", vin: "", license_plate: "", make: "Freightliner", model: "Cascadia", year: 2025, mileage: 0, current_location: "" });
  const create = useAction<typeof f>("POST", "/trucks", { invalidate: ["trucks"], success: "Truck added", body: (v) => ({ ...v, year: Number(v.year), mileage: Number(v.mileage) }) });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal open={open} onClose={onClose} title="Add tractor"
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button form="nt" className="btn-primary">Save</button></>}>
      <form id="nt" className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); create.mutate(f, { onSuccess: onClose }); }}>
        <Field label="Unit number"><input className="input" value={f.truck_number} onChange={set("truck_number")} placeholder="T-1050" required /></Field>
        <Field label="VIN (17 chars)"><input className="input" value={f.vin} onChange={set("vin")} minLength={17} maxLength={17} required /></Field>
        <Field label="License plate"><input className="input" value={f.license_plate} onChange={set("license_plate")} required /></Field>
        <Field label="Year"><input className="input" type="number" value={f.year} onChange={set("year")} required /></Field>
        <Field label="Make"><input className="input" value={f.make} onChange={set("make")} required /></Field>
        <Field label="Model"><input className="input" value={f.model} onChange={set("model")} required /></Field>
        <Field label="Odometer"><input className="input" type="number" value={f.mileage} onChange={set("mileage")} /></Field>
        <CitySelect label="Location" value={f.current_location} onChange={(v) => setF({ ...f, current_location: v })} />
      </form>
    </Modal>
  );
}

function NewTrailer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [f, setF] = useState({ trailer_number: "", trailer_type: "dry_van", length_ft: 53, capacity_lbs: 45000, current_location: "" });
  const create = useAction<typeof f>("POST", "/trailers", { invalidate: ["trailers"], success: "Trailer added", body: (v) => ({ ...v, length_ft: Number(v.length_ft), capacity_lbs: Number(v.capacity_lbs) }) });
  return (
    <Modal open={open} onClose={onClose} title="Add trailer"
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button form="ntr" className="btn-primary">Save</button></>}>
      <form id="ntr" className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); create.mutate(f, { onSuccess: onClose }); }}>
        <Field label="Unit number"><input className="input" value={f.trailer_number} onChange={(e) => setF({ ...f, trailer_number: e.target.value })} required /></Field>
        <Field label="Type"><select className="input" value={f.trailer_type} onChange={(e) => setF({ ...f, trailer_type: e.target.value })}>
          {["dry_van", "reefer", "flatbed", "step_deck", "tanker", "lowboy"].map((t) => <option key={t} value={t}>{fmt.label(t)}</option>)}</select></Field>
        <Field label="Length (ft)"><input className="input" type="number" value={f.length_ft} onChange={(e) => setF({ ...f, length_ft: +e.target.value })} /></Field>
        <Field label="Capacity (lbs)"><input className="input" type="number" value={f.capacity_lbs} onChange={(e) => setF({ ...f, capacity_lbs: +e.target.value })} /></Field>
        <CitySelect label="Location" value={f.current_location} onChange={(v) => setF({ ...f, current_location: v })} />
      </form>
    </Modal>
  );
}

export default function Fleet() {
  const { user } = useAuth();
  const [tab, setTab] = useState<"trucks" | "trailers">("trucks");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const { data: trucks, isLoading } = useApi<Page<Truck>>(["trucks", search], `/trucks?limit=300${search ? `&search=${encodeURIComponent(search)}` : ""}`);
  const { data: trailers } = useApi<Page<Trailer>>(["trailers", search], `/trailers?limit=300${search ? `&search=${encodeURIComponent(search)}` : ""}`);
  const { data: forecast } = useApi<MaintenanceRisk[]>(["trucks", "forecast"], "/trucks/maintenance-forecast");
  const riskById = Object.fromEntries((forecast ?? []).map((r) => [r.truck_id, r]));
  const current = trucks?.items.find((t) => t.id === selected);

  return (
    <>
      <PageHeader title="Trucks & Trailers" icon={<TruckIcon className="h-5 w-5" />} subtitle="Equipment status, utilization and maintenance risk."
        actions={<>
          <SearchInput value={search} onChange={setSearch} placeholder="Search unit, make, city…" />
          <Tabs value={tab} onChange={setTab} items={[{ value: "trucks", label: `Tractors ${trucks?.total ?? ""}` }, { value: "trailers", label: `Trailers ${trailers?.total ?? ""}` }]} />
          {can(user?.role, "fleet") && <button className="btn-primary" onClick={() => setCreating(true)}><Plus className="h-4 w-4" /> Add {tab === "trucks" ? "tractor" : "trailer"}</button>}
        </>} />
      <Card>
        {isLoading ? <Loading /> : tab === "trucks" ? (
          !trucks?.items.length ? <Empty title="No tractors" /> : (
            <div className="-m-5 overflow-x-auto">
              <table className="w-full min-w-[900px]">
                <thead className="border-b border-line"><tr>{["Unit", "Vehicle", "Status", "Location", "Odometer", "Fuel", "Service", "Risk"].map((h) => <th key={h} className="table-head">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-line/60">
                  {trucks.items.map((t) => {
                    const r = riskById[t.id];
                    return (
                      <tr key={t.id} className="cursor-pointer hover:bg-elevated/50" onClick={() => setSelected(t.id)}>
                        <td className="table-cell font-mono font-semibold">{t.truck_number}</td>
                        <td className="table-cell">{t.year} {t.make} {t.model}</td>
                        <td className="table-cell"><StatusBadge value={t.status} /></td>
                        <td className="table-cell text-muted">{t.current_location}</td>
                        <td className="table-cell">{fmt.num(t.mileage)}</td>
                        <td className="table-cell w-28"><Bar value={t.fuel_level} tone={t.fuel_level < 25 ? "bad" : "ok"} /><span className="text-[11px] text-faint">{t.fuel_level.toFixed(0)}%</span></td>
                        <td className="table-cell text-muted">{fmt.date(t.next_service_date)}</td>
                        <td className="table-cell">{r && <StatusBadge value={r.risk_level} />}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        ) : !trailers?.items.length ? <Empty title="No trailers" icon={<Container className="h-5 w-5" />} /> : (
          <div className="-m-5 overflow-x-auto">
            <table className="w-full min-w-[760px]">
              <thead className="border-b border-line"><tr>{["Unit", "Type", "Length", "Capacity", "Status", "Location", "Inspection due"].map((h) => <th key={h} className="table-head">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-line/60">
                {trailers.items.map((t) => (
                  <tr key={t.id} className="hover:bg-elevated/50">
                    <td className="table-cell font-mono font-semibold">{t.trailer_number}</td>
                    <td className="table-cell">{fmt.label(t.trailer_type)}</td>
                    <td className="table-cell">{t.length_ft} ft</td>
                    <td className="table-cell">{fmt.num(t.capacity_lbs)} lbs</td>
                    <td className="table-cell"><StatusBadge value={t.status} /></td>
                    <td className="table-cell text-muted">{t.current_location}</td>
                    <td className="table-cell text-muted">{fmt.date(t.next_inspection_due)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {current && <TruckDrawer truck={current} onClose={() => setSelected(null)} />}
      {tab === "trucks" ? <NewTruck open={creating} onClose={() => setCreating(false)} /> : <NewTrailer open={creating} onClose={() => setCreating(false)} />}
    </>
  );
}
