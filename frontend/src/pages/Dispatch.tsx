import clsx from "clsx";
import { ArrowRight, ClipboardList, Flame, Sparkles } from "lucide-react";
import { useState } from "react";
import { useApi } from "@/api/hooks";
import type { Load } from "@/api/types";
import { LoadDrawer } from "@/components/LoadDrawer";
import { Bar, Loading, PageHeader, StatusBadge } from "@/components/ui";
import { fmt } from "@/lib/format";

const COLUMNS = [
  { key: "pending", title: "Awaiting dispatch", hint: "Click a load for AI driver recommendations", tone: "border-t-warn" },
  { key: "assigned", title: "Assigned", hint: "Driver heading to pickup", tone: "border-t-info" },
  { key: "in_transit", title: "On the road", hint: "Live progress", tone: "border-t-brand" },
  { key: "delivered", title: "Recently delivered", hint: "Last 15", tone: "border-t-ok" },
] as const;

function LoadCard({ load, onClick }: { load: Load; onClick: () => void }) {
  return (
    <button onClick={onClick} className="w-full rounded-xl border border-line bg-elevated/50 p-3 text-left transition hover:-translate-y-0.5 hover:border-brand/40 hover:shadow-glow">
      <div className="flex items-center justify-between">
        <span className="font-mono text-xs font-semibold">{load.load_number}</span>
        {load.priority === "critical" || load.priority === "high"
          ? <span className={clsx("flex items-center gap-1 text-[11px] font-semibold", load.priority === "critical" ? "text-bad" : "text-warn")}><Flame className="h-3 w-3" />{fmt.label(load.priority)}</span>
          : <StatusBadge value={load.status} />}
      </div>
      <p className="mt-2 flex items-center gap-1.5 text-sm font-medium">{load.origin_city}, {load.origin_state} <ArrowRight className="h-3 w-3 text-faint" /> {load.dest_city}, {load.dest_state}</p>
      <p className="mt-1 text-xs text-muted">{load.customer_name} · {fmt.num(load.estimated_miles)} mi · {fmt.money(load.rate_usd)}</p>
      <p className="mt-1 text-[11px] text-faint">{load.status === "delivered" ? `Delivered ${fmt.relative(load.delivery_actual)}` : `Pickup ${fmt.dateTime(load.pickup_appointment)}`} · {fmt.label(load.trailer_type_required)}</p>
      {["in_transit", "at_delivery", "loaded"].includes(load.status) && <Bar className="mt-2" value={load.progress_pct} />}
    </button>
  );
}

export default function Dispatch() {
  const { data, isLoading } = useApi<Record<string, Load[]>>(["board"], "/dispatch/board", { refetchInterval: 20_000 });
  const [selected, setSelected] = useState<Load | null>(null);
  if (isLoading || !data) return <Loading />;
  return (
    <>
      <PageHeader title="Dispatch Board" icon={<ClipboardList className="h-5 w-5" />}
        subtitle="Drag-free dispatching: open a pending load to see ranked driver recommendations and assign in one click."
        actions={<span className="flex items-center gap-2 rounded-full border border-brand/30 bg-brand/10 px-3 py-1 text-xs font-semibold text-brand"><Sparkles className="h-3.5 w-3.5" /> AI-assisted</span>} />
      <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-4">
        {COLUMNS.map((c) => (
          <section key={c.key} className={clsx("card flex max-h-[calc(100vh-200px)] flex-col border-t-2", c.tone)}>
            <header className="flex items-center justify-between px-4 pb-2 pt-4">
              <div><h3 className="text-sm font-semibold">{c.title}</h3><p className="text-[11px] text-faint">{c.hint}</p></div>
              <span className="rounded-lg bg-elevated px-2 py-0.5 text-xs font-bold">{data[c.key]?.length ?? 0}</span>
            </header>
            <div className="flex-1 space-y-2 overflow-y-auto p-3">
              {(data[c.key] ?? []).map((l) => <LoadCard key={l.id} load={l} onClick={() => setSelected(l)} />)}
            </div>
          </section>
        ))}
      </div>
      <LoadDrawer load={selected} onClose={() => setSelected(null)} />
    </>
  );
}
