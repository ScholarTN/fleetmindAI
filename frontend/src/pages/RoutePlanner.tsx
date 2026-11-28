import { ArrowDown, Leaf, Plus, Route as RouteIcon, Sparkles, X } from "lucide-react";
import { useEffect, useState } from "react";
import { CircleMarker, MapContainer, Polyline, Tooltip as LTooltip, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { useApi, useAction } from "@/api/hooks";
import type { RouteResult } from "@/api/types";
import { Tiles } from "@/components/FleetMap";
import { Stat } from "@/components/Stat";
import { Card, Empty, Field, PageHeader } from "@/components/ui";
import { fmt } from "@/lib/format";

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap();
  useEffect(() => { if (points.length > 1) map.fitBounds(points, { padding: [60, 60] }); }, [points, map]);
  return null;
}

export default function RoutePlanner() {
  const { data: cities } = useApi<{ name: string; lat: number; lon: number }[]>(["locations"], "/routes/locations", { staleTime: Infinity });
  const [start, setStart] = useState("Chicago, IL");
  const [stops, setStops] = useState<string[]>(["Dallas, TX", "Memphis, TN", "Atlanta, GA", "Indianapolis, IN"]);
  const [returnTrip, setReturnTrip] = useState(false);
  const [next, setNext] = useState("");
  const [result, setResult] = useState<RouteResult | null>(null);
  const optimize = useAction<object, RouteResult>("POST", "/routes/optimize");
  const run = () => optimize.mutate({ start, stops, return_to_start: returnTrip }, { onSuccess: setResult });
  const coords = Object.fromEntries((cities ?? []).map((c) => [c.name, [c.lat, c.lon] as [number, number]]));
  const original = [start, ...stops, ...(returnTrip ? [start] : [])].map((s) => coords[s]).filter(Boolean);

  return (
    <>
      <PageHeader title="Route Planner" icon={<RouteIcon className="h-5 w-5" />}
        subtitle="Multi-stop route optimisation (nearest-neighbour + 2-opt) with HOS-aware drive time, fuel cost and emissions." />
      <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
        <Card title="Stops">
          <div className="space-y-3">
            <Field label="Start">
              <select className="input" value={start} onChange={(e) => setStart(e.target.value)}>{cities?.map((c) => <option key={c.name}>{c.name}</option>)}</select>
            </Field>
            <ul className="space-y-2">
              {stops.map((s, i) => (
                <li key={s} className="flex items-center gap-2 rounded-xl border border-line bg-elevated/40 px-3 py-2 text-sm">
                  <span className="grid h-5 w-5 place-items-center rounded-full bg-accent/20 text-[10px] font-bold text-accent">{i + 1}</span>
                  <span className="flex-1">{s}</span>
                  <button onClick={() => setStops(stops.filter((x) => x !== s))} className="text-faint hover:text-bad" aria-label={`Remove ${s}`}><X className="h-4 w-4" /></button>
                </li>
              ))}
            </ul>
            <div className="flex gap-2">
              <select className="input" value={next} onChange={(e) => setNext(e.target.value)}>
                <option value="">Add a stop…</option>
                {cities?.filter((c) => c.name !== start && !stops.includes(c.name)).map((c) => <option key={c.name}>{c.name}</option>)}
              </select>
              <button className="btn-ghost" disabled={!next || stops.length >= 12} onClick={() => { setStops([...stops, next]); setNext(""); }}><Plus className="h-4 w-4" /></button>
            </div>
            <label className="flex items-center gap-2 text-sm text-muted"><input type="checkbox" checked={returnTrip} onChange={(e) => setReturnTrip(e.target.checked)} /> Return to start</label>
            <button className="btn-primary w-full" disabled={!stops.length || optimize.isPending} onClick={run}><Sparkles className="h-4 w-4" /> Optimise route</button>
          </div>
          {result && (
            <div className="mt-6 border-t border-line pt-4">
              <p className="label mb-3">Optimised sequence</p>
              <ol className="space-y-1">
                {result.legs.map((l, i) => (
                  <li key={i} className="text-sm">
                    {i === 0 && <p className="font-semibold">{l.from}</p>}
                    <p className="flex items-center gap-2 py-1 pl-1 text-xs text-faint"><ArrowDown className="h-3 w-3" />{l.miles} mi · {l.drive_hours} h</p>
                    <p className="font-semibold">{l.to}</p>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </Card>
        <div className="space-y-4">
          {result ? (
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Stat label="Total distance" value={`${fmt.num(result.total_miles)} mi`} hint={`Saved ${fmt.num(result.miles_saved)} mi (${result.savings_pct}%)`} tone="ok" />
              <Stat label="Trip time" value={`${result.elapsed_hours} h`} hint={`${result.drive_hours} h driving · ${result.rest_periods} rest · ${result.breaks} breaks`} />
              <Stat label="Fuel cost" value={fmt.money(result.fuel_cost)} hint={`${result.fuel_gallons} gal at 6.8 mpg`} tone="warn" />
              <Stat label="CO₂" value={`${fmt.num(result.co2_kg)} kg`} hint={result.algorithm} tone="accent" icon={<Leaf className="h-4 w-4" />} />
            </div>
          ) : (
            <Card><Empty title="Plan a route" hint="Pick stops on the left and run the optimiser. The dashed line shows your original order; the bright line is the optimised route." icon={<RouteIcon className="h-5 w-5" />} /></Card>
          )}
          <div className="card p-2">
            <div style={{ height: 520 }} className="overflow-hidden rounded-xl border border-line">
              <MapContainer center={[38.5, -94]} zoom={4} style={{ height: "100%" }} zoomControl={false}>
                <Tiles />
                {original.length > 1 && <Polyline positions={original} pathOptions={{ color: "rgb(148 160 184)", weight: 2, dashArray: "5 7", opacity: 0.7 }} />}
                {result && <Polyline positions={result.path.map((p) => [p.lat, p.lon])} pathOptions={{ color: "rgb(34 211 238)", weight: 4 }} />}
                {result && <FitBounds points={result.path.map((p) => [p.lat, p.lon] as [number, number])} />}
                {(result ? result.path : [start, ...stops].map((n) => ({ name: n, lat: coords[n]?.[0], lon: coords[n]?.[1] }))).filter((p) => p.lat).map((p, i) => (
                  <CircleMarker key={`${p.name}-${i}`} center={[p.lat!, p.lon!]} radius={i === 0 ? 9 : 7}
                    pathOptions={{ color: i === 0 ? "rgb(52 211 153)" : "rgb(139 92 246)", fillOpacity: 0.9, weight: 2 }}>
                    <LTooltip direction="top" permanent={!!result}>{result ? `${i}. ` : ""}{p.name}</LTooltip>
                  </CircleMarker>
                ))}
              </MapContainer>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
