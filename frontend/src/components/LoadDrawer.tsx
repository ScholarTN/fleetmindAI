import { ArrowRight, Check, Clock, Sparkles, TriangleAlert, Truck, User } from "lucide-react";
import { useApi, useAction } from "@/api/hooks";
import type { Driver, EtaResult, Load, LoadStatus, RecommendationResult } from "@/api/types";
import { Badge, Bar, Drawer, KeyValue, Loading, StatusBadge } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { can, fmt } from "@/lib/format";

const NEXT: Partial<Record<LoadStatus, { status: LoadStatus; label: string }[]>> = {
  assigned: [{ status: "at_pickup", label: "Arrived at pickup" }, { status: "in_transit", label: "Start trip" }],
  at_pickup: [{ status: "loaded", label: "Mark loaded" }],
  loaded: [{ status: "in_transit", label: "Depart" }],
  in_transit: [{ status: "at_delivery", label: "Arrived at delivery" }, { status: "delivered", label: "Delivered" }],
  at_delivery: [{ status: "delivered", label: "Mark delivered" }],
};

function Recommendations({ load, onDone }: { load: Load; onDone: () => void }) {
  const { user } = useAuth();
  const { data, isLoading } = useApi<RecommendationResult>(["recs", load.id], `/dispatch/recommendations/${load.id}`);
  const assign = useAction<{ load_id: string; driver_id: string; truck_id: string | null; trailer_id: string | null }>(
    "POST", "/dispatch/assign", { invalidate: ["loads", "board", "drivers", "trucks"], success: "Load dispatched" });
  if (isLoading || !data) return <Loading label="Scoring drivers…" />;
  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><Sparkles className="h-4 w-4 text-brand" /> AI dispatch recommendations</h3>
        <span className="text-xs text-muted">{data.candidates_evaluated} drivers evaluated</span>
      </div>
      <p className="mb-3 text-xs text-muted">
        Trip plan: {data.trip_plan.drive_hours} h driving · {data.trip_plan.elapsed_hours} h door-to-door
        {data.trip_plan.rest_periods ? ` · ${data.trip_plan.rest_periods} × 10 h rest` : ""}
      </p>
      {data.recommendations.length === 0 && <p className="text-sm text-muted">No drivers are currently available.</p>}
      <ul className="space-y-3">
        {data.recommendations.map((r, i) => (
          <li key={r.driver_id} className={`rounded-2xl border p-4 ${i === 0 ? "border-brand/40 bg-brand/5 shadow-glow" : "border-line bg-elevated/40"}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="flex items-center gap-2 font-semibold">{r.driver_name} {i === 0 && <Badge tone="brand">Best match</Badge>}</p>
                <p className="text-xs text-muted">{r.location}</p>
              </div>
              <div className="text-right">
                <p className="text-2xl font-bold gradient-text">{r.score}</p>
                <p className="text-[10px] uppercase tracking-wider text-faint">match score</p>
              </div>
            </div>
            <div className="mt-3 grid grid-cols-5 gap-1.5">
              {Object.entries(r.score_breakdown).map(([k, v]) => {
                const max = { proximity: 35, hos: 25, safety: 20, on_time: 15, cycle: 5 }[k] ?? 100;
                return (<div key={k}><Bar value={v} max={max} /><p className="mt-1 text-[10px] text-faint">{fmt.label(k)}</p></div>);
              })}
            </div>
            <ul className="mt-3 space-y-1 text-xs text-muted">
              {r.reasons.map((x) => <li key={x} className="flex gap-1.5"><Check className="mt-0.5 h-3 w-3 shrink-0 text-ok" />{x}</li>)}
              {r.warnings.map((x) => <li key={x} className="flex gap-1.5 text-warn"><TriangleAlert className="mt-0.5 h-3 w-3 shrink-0" />{x}</li>)}
            </ul>
            <div className="mt-3 flex items-center justify-between gap-2">
              <p className="text-xs text-muted">
                <Truck className="mr-1 inline h-3 w-3" />{r.suggested_truck_number ?? "No tractor"} · {r.suggested_trailer_number ?? "no trailer"}
              </p>
              {can(user?.role, "dispatch") && (
                <button className={i === 0 ? "btn-primary py-1.5 text-xs" : "btn-ghost py-1.5 text-xs"} disabled={assign.isPending}
                  onClick={() => assign.mutate({ load_id: load.id, driver_id: r.driver_id, truck_id: r.suggested_truck_id, trailer_id: r.suggested_trailer_id }, { onSuccess: onDone })}>
                  Assign <ArrowRight className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Eta({ load }: { load: Load }) {
  const { data } = useApi<EtaResult>(["eta", load.id, load.progress_pct], `/loads/${load.id}/eta`);
  if (!data || data.status === "delivered") return null;
  const tone = data.risk === "high" ? "bad" : data.risk === "medium" ? "warn" : "ok";
  return (
    <div className="rounded-2xl border border-line bg-elevated/40 p-4">
      <div className="flex items-center justify-between">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><Clock className="h-4 w-4 text-brand" /> Predicted ETA</h3>
        <Badge tone={tone}>{fmt.pct(data.on_time_probability)} on-time</Badge>
      </div>
      <p className="mt-2 text-xl font-bold">{fmt.dateTime(data.eta)}</p>
      <p className="text-xs text-muted">Appointment {fmt.dateTime(data.delivery_appointment)} · {data.slack_hours! >= 0 ? "+" : ""}{data.slack_hours} h slack</p>
      <ul className="mt-3 space-y-1 text-xs text-muted">{data.factors.map((f) => <li key={f}>• {f}</li>)}</ul>
    </div>
  );
}

export function LoadDrawer({ load, onClose }: { load: Load | null; onClose: () => void }) {
  const { user } = useAuth();
  const { data: driver } = useApi<Driver>(["drivers", load?.assigned_driver_id], load?.assigned_driver_id ? `/drivers/${load.assigned_driver_id}` : null);
  const status = useAction<{ status: LoadStatus }>("POST", () => `/loads/${load!.id}/status`, { invalidate: ["loads", "board", "drivers", "trucks", "eta"], success: "Status updated" });
  const unassign = useAction("POST", () => `/dispatch/unassign/${load!.id}`, { invalidate: ["loads", "board", "drivers", "trucks"], success: "Load unassigned" });
  if (!load) return null;
  const canWrite = can(user?.role, "dispatch");
  return (
    <Drawer open onClose={onClose}
      title={<span className="flex items-center gap-3 font-mono">{load.load_number} <StatusBadge value={load.status} /></span>}
      subtitle={<span className="flex items-center gap-2">{load.origin_city}, {load.origin_state} <ArrowRight className="h-3.5 w-3.5" /> {load.dest_city}, {load.dest_state} · {fmt.num(load.estimated_miles)} mi</span>}
      footer={canWrite && (<>
        {(load.status === "assigned" || load.status === "at_pickup") && <button className="btn-ghost" onClick={() => unassign.mutate(undefined, { onSuccess: onClose })}>Unassign</button>}
        {load.status === "pending" && <button className="btn-danger" onClick={() => status.mutate({ status: "cancelled" }, { onSuccess: onClose })}>Cancel load</button>}
        {(NEXT[load.status] ?? []).map((n) => (
          <button key={n.status} className="btn-primary" onClick={() => status.mutate({ status: n.status }, { onSuccess: onClose })}>{n.label}</button>
        ))}
      </>)}>
      <div className="space-y-6">
        {["in_transit", "at_delivery"].includes(load.status) && (
          <div>
            <div className="mb-1.5 flex justify-between text-xs text-muted"><span>Trip progress</span><span>{load.progress_pct.toFixed(0)}%</span></div>
            <Bar value={load.progress_pct} />
          </div>
        )}
        <KeyValue items={[
          ["Customer", load.customer_name], ["Reference", load.customer_reference],
          ["Commodity", load.commodity], ["Weight", `${fmt.num(load.weight_lbs)} lbs`],
          ["Equipment", fmt.label(load.trailer_type_required)], ["Priority", <StatusBadge key="p" value={load.priority} />],
          ["Pickup", fmt.dateTime(load.pickup_appointment)], ["Delivery", fmt.dateTime(load.delivery_appointment)],
          ["Rate", fmt.money(load.rate_usd)], ["Rate / mile", fmt.money(load.rate_per_mile, 2)],
        ]} />
        {driver && (
          <div className="flex items-center gap-3 rounded-2xl border border-line bg-elevated/40 p-4">
            <div className="grid h-10 w-10 place-items-center rounded-full bg-brand/15 text-brand"><User className="h-4 w-4" /></div>
            <div className="flex-1">
              <p className="font-semibold">{driver.full_name}</p>
              <p className="text-xs text-muted">{driver.current_location} · {driver.hos_drive_remaining.toFixed(1)} h drive left · safety {driver.safety_score.toFixed(0)}</p>
            </div>
          </div>
        )}
        {!["pending", "delivered", "cancelled"].includes(load.status) && <Eta load={load} />}
        {load.status === "pending" && <Recommendations load={load} onDone={onClose} />}
      </div>
    </Drawer>
  );
}
