import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useMemo } from "react";
import { MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import type { LivePosition } from "@/api/types";
import { useLive } from "@/hooks/useLive";

const STATUS_COLOR: Record<string, string> = {
  in_transit: "rgb(34 211 238)", assigned: "rgb(96 165 250)", available: "rgb(52 211 153)",
  maintenance: "rgb(251 191 36)", out_of_service: "rgb(248 113 113)",
};

function icon(status: string, selected: boolean) {
  const color = STATUS_COLOR[status] ?? "rgb(148 160 184)";
  const size = selected ? 20 : 14;
  return L.divIcon({
    className: "truck-marker",
    html: `<div class="truck-dot ${status === "in_transit" ? "moving" : ""}" style="background:${color};width:${size}px;height:${size}px"></div>`,
    iconSize: [size, size], iconAnchor: [size / 2, size / 2],
  });
}

export function useTileUrl() {
  const dark = (document.documentElement.dataset.theme ?? "dark") === "dark";
  return dark
    ? "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
    : "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png";
}

export function Tiles() {
  return <TileLayer url={useTileUrl()} attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> &copy; <a href="https://carto.com/">CARTO</a>' />;
}

function FlyTo({ target }: { target: [number, number] | null }) {
  const map = useMap();
  useEffect(() => { if (target) map.flyTo(target, 6, { duration: 0.8 }); }, [target, map]);
  return null;
}

/** Merge REST snapshot with live WebSocket deltas. */
export function useMergedPositions(base: LivePosition[] | undefined) {
  const { positions } = useLive();
  return useMemo(() => (base ?? []).map((p) => {
    const live = positions[p.truck_id];
    return live ? { ...p, lat: live.lat, lon: live.lon, progress_pct: live.progress_pct } : p;
  }), [base, positions]);
}

export function FleetMap({ trucks, height = 380, selected, onSelect, routes = [], zoom = 4 }: {
  trucks: LivePosition[]; height?: number | string; selected?: string | null; onSelect?: (id: string) => void;
  routes?: { points: [number, number][]; color?: string }[]; zoom?: number;
}) {
  const target = useMemo(() => {
    const t = trucks.find((x) => x.truck_id === selected);
    return t ? ([t.lat, t.lon] as [number, number]) : null;
  }, [selected, trucks]);
  return (
    <div style={{ height }} className="overflow-hidden rounded-xl border border-line">
      <MapContainer center={[38.5, -96]} zoom={zoom} scrollWheelZoom style={{ height: "100%", width: "100%" }} zoomControl={false}>
        <Tiles />
        {routes.map((r, i) => (
          <Polyline key={i} positions={r.points} pathOptions={{ color: r.color ?? "rgb(139 92 246)", weight: 3, opacity: 0.8, dashArray: "6 6" }} />
        ))}
        {trucks.map((t) => (
          <Marker key={t.truck_id} position={[t.lat, t.lon]} icon={icon(t.status, t.truck_id === selected)}
            eventHandlers={{ click: () => onSelect?.(t.truck_id) }}>
            <Popup>
              <strong>{t.truck_number}</strong> · {t.status.replace(/_/g, " ")}<br />
              {t.driver_name && <>Driver: {t.driver_name}<br /></>}
              {t.load_number ? <>Load {t.load_number}: {t.origin} → {t.destination}<br />Progress {t.progress_pct?.toFixed(0)}%<br /></> : <>{t.location}<br /></>}
              Fuel {t.fuel_level.toFixed(0)}%
            </Popup>
          </Marker>
        ))}
        <FlyTo target={target} />
      </MapContainer>
    </div>
  );
}
