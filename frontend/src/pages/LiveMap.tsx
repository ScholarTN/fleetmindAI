import clsx from "clsx";
import { Map as MapIcon, Radio } from "lucide-react";
import { useMemo, useState } from "react";
import { useApi } from "@/api/hooks";
import type { LivePosition } from "@/api/types";
import { FleetMap, useMergedPositions } from "@/components/FleetMap";
import { Bar, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { useLive } from "@/hooks/useLive";
import { fmt } from "@/lib/format";

export default function LiveMap() {
  const { data } = useApi<LivePosition[]>(["live"], "/analytics/live", { refetchInterval: 30_000 });
  const { connected, lastEventAt } = useLive();
  const trucks = useMergedPositions(data);
  const [filter, setFilter] = useState<"all" | "in_transit" | "available" | "maintenance">("all");
  const [selected, setSelected] = useState<string | null>(null);
  const ORDER: Record<string, number> = { in_transit: 0, assigned: 1, available: 2, maintenance: 3, out_of_service: 4 };
  const shown = useMemo(() => trucks.filter((t) => filter === "all" || t.status === filter)
    .sort((a, b) => (ORDER[a.status] ?? 9) - (ORDER[b.status] ?? 9) || a.truck_number.localeCompare(b.truck_number)), [trucks, filter]);

  return (
    <>
      <PageHeader title="Live Fleet Map" icon={<MapIcon className="h-5 w-5" />}
        subtitle="Real-time positions streamed over WebSocket from the fleet telematics simulator."
        actions={<span className={clsx("flex items-center gap-2 text-xs", connected ? "text-ok" : "text-faint")}>
          <Radio className="h-4 w-4" /> {connected ? `Streaming · last update ${lastEventAt ? fmt.relative(new Date(lastEventAt).toISOString()) : "—"}` : "Reconnecting…"}
        </span>} />
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <div className="card p-2"><FleetMap trucks={shown} height="calc(100vh - 230px)" selected={selected} onSelect={setSelected} /></div>
        <div className="card flex max-h-[calc(100vh-214px)] flex-col">
          <div className="border-b border-line p-4">
            <Tabs value={filter} onChange={setFilter} items={[
              { value: "all", label: `All ${trucks.length}` },
              { value: "in_transit", label: "Moving" },
              { value: "available", label: "Idle" },
              { value: "maintenance", label: "Shop" },
            ]} />
          </div>
          <ul className="flex-1 divide-y divide-line overflow-y-auto">
            {shown.map((t) => (
              <li key={t.truck_id}>
                <button onClick={() => setSelected(t.truck_id)}
                  className={clsx("w-full px-4 py-3 text-left transition hover:bg-elevated/60", selected === t.truck_id && "bg-brand/10")}>
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm font-semibold">{t.truck_number}</span>
                    <StatusBadge value={t.status} />
                  </div>
                  <p className="mt-1 text-xs text-muted">{t.driver_name ?? "Unassigned"} · {t.location}</p>
                  {t.load_number && (
                    <div className="mt-2">
                      <div className="mb-1 flex justify-between text-[11px] text-faint"><span>{t.load_number}: {t.origin} → {t.destination}</span><span>{t.progress_pct?.toFixed(0)}%</span></div>
                      <Bar value={t.progress_pct ?? 0} />
                    </div>
                  )}
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </>
  );
}
