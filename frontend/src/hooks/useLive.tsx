import { useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { auth, wsUrl } from "@/api/client";

interface PositionUpdate { load_id: string; load_number: string; truck_id: string | null; lat: number; lon: number; progress_pct: number }
interface LiveCtx { connected: boolean; positions: Record<string, PositionUpdate>; lastEventAt: number | null }
const Ctx = createContext<LiveCtx>({ connected: false, positions: {}, lastEventAt: null });

export function LiveProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const [connected, setConnected] = useState(false);
  const [positions, setPositions] = useState<Record<string, PositionUpdate>>({});
  const [lastEventAt, setLast] = useState<number | null>(null);
  const retry = useRef(0);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout>;
    let closed = false;
    const connect = () => {
      if (!auth.session) return;
      ws = new WebSocket(wsUrl("/ws/live"));
      ws.onopen = () => { setConnected(true); retry.current = 0; };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) timer = setTimeout(connect, Math.min(15000, 1000 * 2 ** retry.current++));
      };
      ws.onmessage = (e) => {
        const { event, data } = JSON.parse(e.data);
        setLast(Date.now());
        if (event === "positions") {
          setPositions((prev) => {
            const next = { ...prev };
            for (const p of data as PositionUpdate[]) if (p.truck_id) next[p.truck_id] = p;
            return next;
          });
        } else if (event === "incident_created") {
          toast.warning(`New ${data.severity} incident`, { description: data.title });
          qc.invalidateQueries({ queryKey: ["incidents"] });
        } else if (event === "load_delivered") {
          toast.success("Load delivered", { description: "Driver and equipment released automatically." });
          ["loads", "board", "drivers", "trucks"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
        } else if (event.startsWith("load_")) {
          ["loads", "board"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
        }
        if (event !== "ping" && event !== "hello") qc.invalidateQueries({ queryKey: ["dashboard"] });
      };
    };
    connect();
    return () => { closed = true; clearTimeout(timer); ws?.close(); };
  }, [qc]);

  return <Ctx.Provider value={{ connected, positions, lastEventAt }}>{children}</Ctx.Provider>;
}

export const useLive = () => useContext(Ctx);
