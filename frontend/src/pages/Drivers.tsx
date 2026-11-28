import { Award, Plus, TrendingUp, Users } from "lucide-react";
import { useState } from "react";
import { useApi, useAction } from "@/api/hooks";
import type { Driver, DriverInsight, Page } from "@/api/types";
import { CitySelect } from "./Loads";
import { Badge, Bar, Card, Drawer, Empty, Field, hosTone, KeyValue, Loading, Modal, PageHeader, Ring, SearchInput, StatusBadge, Tabs } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { can, fmt } from "@/lib/format";

const TIER_TONE = { Elite: "ok", Strong: "brand", Developing: "warn", "At risk": "bad" } as const;

function HosBars({ d }: { d: Driver }) {
  return (
    <div className="space-y-2">
      {[["Drive", d.hos_drive_remaining, 11], ["Duty", d.hos_duty_remaining, 14], ["Cycle", d.hos_cycle_remaining, 70]].map(([label, v, max]) => (
        <div key={label as string}>
          <div className="mb-1 flex justify-between text-[11px] text-muted"><span>{label} window</span><span>{(v as number).toFixed(1)} / {max} h</span></div>
          <Bar value={v as number} max={max as number} tone={label === "Cycle" ? ((v as number) < 10 ? "warn" : "ok") : hosTone(v as number)} />
        </div>
      ))}
    </div>
  );
}

function DriverDrawer({ driver, onClose }: { driver: Driver; onClose: () => void }) {
  const { user } = useAuth();
  const { data: insight } = useApi<DriverInsight>(["drivers", driver.id, "insights"], `/drivers/${driver.id}/insights`);
  const [hours, setHours] = useState(2);
  const hos = useAction<object, Driver>("POST", `/drivers/${driver.id}/hos`, { invalidate: ["drivers"], success: "HOS updated" });
  const remove = useAction("DELETE", `/drivers/${driver.id}`, { invalidate: ["drivers"], success: "Driver deactivated" });
  return (
    <Drawer open onClose={onClose} title={driver.full_name}
      subtitle={<span className="flex items-center gap-2"><StatusBadge value={driver.availability} /> {driver.current_location}</span>}
      footer={can(user?.role, "drivers") && <button className="btn-danger" onClick={() => remove.mutate(undefined, { onSuccess: onClose })}>Deactivate</button>}>
      <div className="space-y-6">
        {insight && (
          <div className="flex items-center gap-5 rounded-2xl border border-line bg-elevated/40 p-4">
            <Ring value={insight.score} tone={TIER_TONE[insight.tier as keyof typeof TIER_TONE]} />
            <div className="flex-1">
              <p className="label">Performance score</p>
              <p className="mt-1 text-lg font-bold">{insight.tier}</p>
              <div className="mt-2 flex flex-wrap gap-1.5">{insight.strengths.map((s) => <Badge key={s} tone="ok">{s}</Badge>)}</div>
            </div>
          </div>
        )}
        {insight?.improvements.length ? (
          <div className="rounded-2xl border border-warn/30 bg-warn/5 p-4">
            <p className="text-sm font-semibold text-warn">Coaching opportunities</p>
            <ul className="mt-2 space-y-1 text-sm text-muted">{insight.improvements.map((s) => <li key={s}>• {s}</li>)}</ul>
          </div>
        ) : null}
        <div>
          <p className="mb-3 text-sm font-semibold">Hours of Service</p>
          <HosBars d={driver} />
          {driver.hos_drive_remaining < 1 && <p className="mt-3 text-xs text-bad">Out of driving hours — a 10-hour off-duty break is required (49 CFR 395.3).</p>}
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <input type="number" className="input w-24" min={0.5} max={11} step={0.5} value={hours} onChange={(e) => setHours(Number(e.target.value))} />
            <button className="btn-ghost text-xs" onClick={() => hos.mutate({ driving_hours: hours, on_duty_hours: hours })}>Log driving</button>
            <button className="btn-ghost text-xs" onClick={() => hos.mutate({ reset: true })}>10-h reset</button>
            <button className="btn-ghost text-xs" onClick={() => hos.mutate({ cycle_restart: true })}>34-h restart</button>
          </div>
        </div>
        <KeyValue items={[
          ["Safety score", driver.safety_score.toFixed(1)], ["On-time rate", fmt.pct(driver.on_time_delivery_rate, 1)],
          ["Miles YTD", fmt.num(driver.total_miles_ytd)], ["Loads completed", driver.loads_completed],
          ["HOS violations", driver.hos_violations], ["Detention MTD", `${driver.detention_hours_mtd} h`],
          ["Home base", driver.home_base], ["Phone", driver.phone], ["Email", driver.email],
          ["CDL", `${driver.cdl_number} · exp ${fmt.date(driver.cdl_expiry)}`], ["Hired", fmt.date(driver.date_of_hire)],
        ]} />
      </div>
    </Drawer>
  );
}

function NewDriver({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [f, setF] = useState({ first_name: "", last_name: "", email: "", phone: "", cdl_number: "", cdl_expiry: "", date_of_hire: new Date().toISOString().slice(0, 10), home_base: "" });
  const create = useAction<typeof f>("POST", "/drivers", { invalidate: ["drivers"], success: "Driver added" });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal open={open} onClose={onClose} title="Add driver"
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button form="nd" className="btn-primary" disabled={create.isPending}>Save</button></>}>
      <form id="nd" className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); create.mutate(f, { onSuccess: onClose }); }}>
        <Field label="First name"><input className="input" value={f.first_name} onChange={set("first_name")} required /></Field>
        <Field label="Last name"><input className="input" value={f.last_name} onChange={set("last_name")} required /></Field>
        <Field label="Email"><input className="input" type="email" value={f.email} onChange={set("email")} required /></Field>
        <Field label="Phone"><input className="input" value={f.phone} onChange={set("phone")} required /></Field>
        <Field label="CDL number"><input className="input" value={f.cdl_number} onChange={set("cdl_number")} required /></Field>
        <Field label="CDL expiry"><input className="input" type="date" value={f.cdl_expiry} onChange={set("cdl_expiry")} required /></Field>
        <Field label="Date of hire"><input className="input" type="date" value={f.date_of_hire} onChange={set("date_of_hire")} required /></Field>
        <CitySelect label="Home base" value={f.home_base} onChange={(v) => setF({ ...f, home_base: v })} />
      </form>
    </Modal>
  );
}

function Leaderboard() {
  const { data } = useApi<DriverInsight[]>(["drivers", "performance"], "/drivers/performance");
  if (!data) return <Loading />;
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card className="lg:col-span-2" title="Driver performance ranking" subtitle="Composite of safety (35%), on-time (30%), HOS compliance (15%), productivity (15%) and detention (5%)">
        <ul className="divide-y divide-line/60">
          {data.map((d, i) => (
            <li key={d.driver_id} className="flex items-center gap-4 py-2.5">
              <span className={`w-6 text-center text-sm font-bold ${i < 3 ? "gradient-text" : "text-faint"}`}>{i + 1}</span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{d.driver_name}</p>
                <Bar value={d.score} className="mt-1.5" tone={TIER_TONE[d.tier as keyof typeof TIER_TONE]} />
              </div>
              <Badge tone={TIER_TONE[d.tier as keyof typeof TIER_TONE]}>{d.tier}</Badge>
              <span className="w-10 text-right text-sm font-bold">{d.score}</span>
            </li>
          ))}
        </ul>
      </Card>
      <div className="space-y-4">
        <Card title={<span className="flex items-center gap-2"><Award className="h-4 w-4 text-ok" /> Top performers</span>}>
          <ul className="space-y-3">{data.slice(0, 3).map((d) => (
            <li key={d.driver_id}><p className="text-sm font-semibold">{d.driver_name}</p><p className="text-xs text-muted">{d.strengths.slice(0, 2).join(" · ")}</p></li>
          ))}</ul>
        </Card>
        <Card title={<span className="flex items-center gap-2"><TrendingUp className="h-4 w-4 text-warn" /> Coaching focus</span>}>
          <ul className="space-y-3">{data.slice(-3).reverse().map((d) => (
            <li key={d.driver_id}><p className="text-sm font-semibold">{d.driver_name} <span className="text-faint">· {d.score}</span></p><p className="text-xs text-muted">{d.improvements.slice(0, 2).join(" · ") || "Review recent loads"}</p></li>
          ))}</ul>
        </Card>
      </div>
    </div>
  );
}

export default function Drivers() {
  const { user } = useAuth();
  const [tab, setTab] = useState<"roster" | "performance">("roster");
  const [search, setSearch] = useState("");
  const [availability, setAvailability] = useState("");
  const [selected, setSelected] = useState<Driver | null>(null);
  const [creating, setCreating] = useState(false);
  const qs = new URLSearchParams({ limit: "200", ...(search && { search }), ...(availability && { availability }) });
  const { data, isLoading } = useApi<Page<Driver>>(["drivers", search, availability], `/drivers?${qs}`);
  const current = selected && data?.items.find((d) => d.id === selected.id);

  return (
    <>
      <PageHeader title="Drivers" icon={<Users className="h-5 w-5" />} subtitle="Roster, Hours of Service compliance and performance insights."
        actions={<>
          <Tabs value={tab} onChange={setTab} items={[{ value: "roster", label: "Roster" }, { value: "performance", label: "Performance" }]} />
          {can(user?.role, "drivers") && <button className="btn-primary" onClick={() => setCreating(true)}><Plus className="h-4 w-4" /> Add driver</button>}
        </>} />
      {tab === "performance" ? <Leaderboard /> : (
        <>
          <div className="mb-4 flex flex-wrap gap-2">
            <SearchInput value={search} onChange={setSearch} placeholder="Search name, city, CDL…" />
            <select className="input w-44" value={availability} onChange={(e) => setAvailability(e.target.value)}>
              {["", "available", "limited", "unavailable", "home_time"].map((a) => <option key={a} value={a}>{a ? fmt.label(a) : "All availability"}</option>)}
            </select>
          </div>
          {isLoading ? <Loading /> : !data?.items.length ? <Empty title="No drivers found" /> : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
              {data.items.map((d) => (
                <button key={d.id} onClick={() => setSelected(d)} className="card p-4 text-left transition hover:-translate-y-0.5 hover:border-brand/40">
                  <div className="flex items-center gap-3">
                    <div className="grid h-10 w-10 place-items-center rounded-full bg-gradient-to-br from-brand/30 to-accent/30 text-sm font-bold">
                      {d.first_name[0]}{d.last_name[0]}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-semibold">{d.full_name}</p>
                      <p className="truncate text-xs text-muted">{d.current_location}</p>
                    </div>
                    <StatusBadge value={d.availability} />
                  </div>
                  <div className="mt-4"><HosBars d={d} /></div>
                  <div className="mt-4 flex justify-between border-t border-line pt-3 text-xs text-muted">
                    <span>Safety <b className="text-ink">{d.safety_score.toFixed(0)}</b></span>
                    <span>On-time <b className="text-ink">{fmt.pct(d.on_time_delivery_rate)}</b></span>
                    <span>{d.current_load_id ? <Badge tone="brand">On load</Badge> : `${fmt.num(d.total_miles_ytd)} mi`}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </>
      )}
      {current && <DriverDrawer driver={current} onClose={() => setSelected(null)} />}
      <NewDriver open={creating} onClose={() => setCreating(false)} />
    </>
  );
}
