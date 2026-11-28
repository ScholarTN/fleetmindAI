import { Bot, CheckCircle2, ShieldAlert, Siren } from "lucide-react";
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "@/api/client";
import { useApi, useAction } from "@/api/hooks";
import type { Driver, Incident, Load, Page } from "@/api/types";
import { Badge, Card, Drawer, Empty, Field, KeyValue, Loading, Modal, PageHeader, Spinner, StatusBadge, Tabs } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";
import { can, fmt } from "@/lib/format";

const TYPES = ["breakdown", "accident", "weather_delay", "traffic_delay", "flat_tire", "fuel_issue", "dot_inspection", "customer_delay", "detention", "road_closure", "driver_illness", "cargo_issue", "other"];
const SEV_TONE = { low: "ok", medium: "warn", high: "bad", critical: "bad" } as const;

function Report({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { data: loads } = useApi<Page<Load>>(["loads", "active"], "/loads?status=in_transit&status=assigned&limit=200");
  const [f, setF] = useState({ incident_type: "breakdown", severity: "medium", title: "", description: "", location: "", load_id: "" });
  const load = loads?.items.find((l) => l.id === f.load_id);
  const create = useAction<typeof f, Incident>("POST", "/incidents", { invalidate: ["incidents", "drivers", "trucks"], success: (i) => `${i.incident_number} reported — AI playbook attached`,
    body: (v) => ({ ...v, load_id: v.load_id || null, driver_id: load?.assigned_driver_id ?? null, truck_id: load?.assigned_truck_id ?? null }) });
  return (
    <Modal open={open} onClose={onClose} title="Report an incident" wide
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button form="ri" className="btn-primary" disabled={create.isPending}>Submit</button></>}>
      <form id="ri" className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); create.mutate(f, { onSuccess: onClose }); }}>
        <Field label="Type"><select className="input" value={f.incident_type} onChange={(e) => setF({ ...f, incident_type: e.target.value })}>{TYPES.map((t) => <option key={t} value={t}>{fmt.label(t)}</option>)}</select></Field>
        <Field label="Severity"><select className="input" value={f.severity} onChange={(e) => setF({ ...f, severity: e.target.value })}>{["low", "medium", "high", "critical"].map((t) => <option key={t} value={t}>{fmt.label(t)}</option>)}</select></Field>
        <Field label="Title" className="sm:col-span-2"><input className="input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} required /></Field>
        <Field label="Description" className="sm:col-span-2"><textarea className="input min-h-24" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} required /></Field>
        <Field label="Location"><input className="input" value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} placeholder="I-40 near Amarillo, TX" /></Field>
        <Field label="Related load (optional)"><select className="input" value={f.load_id} onChange={(e) => setF({ ...f, load_id: e.target.value })}>
          <option value="">None</option>{loads?.items.map((l) => <option key={l.id} value={l.id}>{l.load_number} — {l.origin_city} → {l.dest_city}</option>)}</select></Field>
      </form>
    </Modal>
  );
}

function IncidentDrawer({ incident, onClose }: { incident: Incident; onClose: () => void }) {
  const { user } = useAuth();
  const [notes, setNotes] = useState("");
  const [analysis, setAnalysis] = useState<string | null>(null);
  const [thinking, setThinking] = useState(false);
  const { data: driver } = useApi<Driver>(["drivers", incident.driver_id], incident.driver_id ? `/drivers/${incident.driver_id}` : null);
  const resolve = useAction<{ resolution_notes: string }>("POST", `/incidents/${incident.id}/resolve`, { invalidate: ["incidents"], success: "Incident resolved" });
  const analyse = async () => {
    setThinking(true);
    try { setAnalysis((await api<{ analysis: string }>(`/incidents/${incident.id}/ai-analysis`, { method: "POST" })).analysis); }
    finally { setThinking(false); }
  };
  return (
    <Drawer open onClose={onClose} title={incident.title}
      subtitle={<span className="flex flex-wrap items-center gap-2"><Badge tone={SEV_TONE[incident.severity]}>{fmt.label(incident.severity)}</Badge> {fmt.label(incident.incident_type)} · {incident.incident_number}</span>}>
      <div className="space-y-6">
        <p className="text-sm leading-relaxed text-muted">{incident.description}</p>
        <KeyValue items={[["Occurred", fmt.dateTime(incident.occurred_at)], ["Location", incident.location], ["Driver", driver?.full_name], ["Status", incident.is_resolved ? "Resolved" : "Open"]]} />
        <div className="rounded-2xl border border-brand/30 bg-brand/5 p-4">
          <div className="mb-2 flex items-center justify-between">
            <p className="flex items-center gap-2 text-sm font-semibold"><Bot className="h-4 w-4 text-brand" /> AI response playbook</p>
            {!incident.is_resolved && <button className="btn-ghost py-1 text-xs" onClick={analyse} disabled={thinking}>{thinking ? <Spinner className="h-3.5 w-3.5" /> : "Deep analysis"}</button>}
          </div>
          <div className="prose-chat text-sm text-muted"><ReactMarkdown remarkPlugins={[remarkGfm]}>{(analysis ?? incident.ai_recommended_action ?? "").replace(/\n/g, "  \n")}</ReactMarkdown></div>
        </div>
        {incident.is_resolved ? (
          <div className="rounded-2xl border border-ok/30 bg-ok/5 p-4 text-sm">
            <p className="flex items-center gap-2 font-semibold text-ok"><CheckCircle2 className="h-4 w-4" /> Resolved {fmt.relative(incident.resolved_at)}</p>
            <p className="mt-1 text-muted">{incident.resolution_notes}</p>
          </div>
        ) : can(user?.role, "safety") && (
          <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); resolve.mutate({ resolution_notes: notes }, { onSuccess: onClose }); }}>
            <Field label="Resolution notes"><textarea className="input min-h-20" value={notes} onChange={(e) => setNotes(e.target.value)} required /></Field>
            <button className="btn-primary w-full">Mark resolved</button>
          </form>
        )}
      </div>
    </Drawer>
  );
}

export default function Incidents() {
  const [tab, setTab] = useState<"open" | "resolved" | "all">("open");
  const [reporting, setReporting] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const qs = tab === "all" ? "" : `&is_resolved=${tab === "resolved"}`;
  const { data, isLoading } = useApi<Page<Incident>>(["incidents", tab], `/incidents?limit=200${qs}`);
  const current = data?.items.find((i) => i.id === selected);
  return (
    <>
      <PageHeader title="Incidents" icon={<ShieldAlert className="h-5 w-5" />} subtitle="Roadside events with AI-generated response playbooks grounded in company SOPs."
        actions={<>
          <Tabs value={tab} onChange={setTab} items={[{ value: "open", label: "Open" }, { value: "resolved", label: "Resolved" }, { value: "all", label: "All" }]} />
          <button className="btn-primary" onClick={() => setReporting(true)}><Siren className="h-4 w-4" /> Report incident</button>
        </>} />
      <Card>
        {isLoading ? <Loading /> : !data?.items.length ? <Empty title={tab === "open" ? "No open incidents" : "Nothing here"} hint="Great job keeping the fleet safe." /> : (
          <ul className="-m-5 divide-y divide-line/60">
            {data.items.map((i) => (
              <li key={i.id}>
                <button className="flex w-full items-center gap-4 px-5 py-4 text-left hover:bg-elevated/40" onClick={() => setSelected(i.id)}>
                  <div className={`h-10 w-1 rounded-full ${i.severity === "critical" ? "bg-bad" : i.severity === "high" ? "bg-bad/70" : i.severity === "medium" ? "bg-warn" : "bg-ok"}`} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium">{i.title}</p>
                    <p className="mt-0.5 text-xs text-muted">{fmt.label(i.incident_type)} · {i.location ?? "Unknown location"} · {fmt.relative(i.occurred_at)}</p>
                  </div>
                  <Badge tone={SEV_TONE[i.severity]}>{fmt.label(i.severity)}</Badge>
                  <StatusBadge value={i.is_resolved ? "resolved" : "open"} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>
      {current && <IncidentDrawer incident={current} onClose={() => setSelected(null)} />}
      <Report open={reporting} onClose={() => setReporting(false)} />
    </>
  );
}
