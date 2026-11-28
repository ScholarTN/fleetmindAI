import type { User } from "./types";

const BASE = (import.meta.env.VITE_API_URL ?? "") + "/api/v1";
const TOKEN_KEY = "fm-auth";

export interface Session { access_token: string; refresh_token: string; user: User }

export class ApiError extends Error {
  constructor(public status: number, message: string, public body?: unknown) {
    super(message);
  }
}

function readSession(): Session | null {
  try {
    const raw = localStorage.getItem(TOKEN_KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

let session: Session | null = readSession();
const listeners = new Set<(s: Session | null) => void>();

export const auth = {
  get session() { return session; },
  set(s: Session | null) {
    session = s;
    try {
      if (s) localStorage.setItem(TOKEN_KEY, JSON.stringify(s));
      else localStorage.removeItem(TOKEN_KEY);
    } catch { /* storage unavailable */ }
    listeners.forEach((l) => l(s));
  },
  subscribe(fn: (s: Session | null) => void) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
};

let refreshing: Promise<boolean> | null = null;
async function tryRefresh(): Promise<boolean> {
  if (!session?.refresh_token) return false;
  refreshing ??= (async () => {
    try {
      const r = await fetch(`${BASE}/auth/refresh`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: session!.refresh_token }),
      });
      if (!r.ok) return false;
      auth.set(await r.json());
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => (refreshing = null), 0);
    }
  })();
  return refreshing;
}

function errorMessage(body: any, status: number): string {
  if (!body) return `Request failed (${status})`;
  if (typeof body.detail === "string") {
    if (body.errors?.length) {
      const e = body.errors[0];
      return `${(e.loc ?? []).filter((x: unknown) => x !== "body").join(".")}: ${e.msg}`;
    }
    return body.detail;
  }
  return `Request failed (${status})`;
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers);
  if (session) headers.set("Authorization", `Bearer ${session.access_token}`);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }
  const res = await fetch(`${BASE}${path}`, { ...init, headers, body });
  if (res.status === 401 && retry && session && (await tryRefresh())) return api<T>(path, init, false);
  if (res.status === 401 && session && !path.startsWith("/auth/")) auth.set(null);
  if (res.status === 204) return undefined as T;
  const ct = res.headers.get("content-type") ?? "";
  const data = ct.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) throw new ApiError(res.status, errorMessage(data, res.status), data);
  return data as T;
}

export async function download(path: string, filename: string) {
  const res = await fetch(`${BASE}${path}`, { headers: { Authorization: `Bearer ${session?.access_token ?? ""}` } });
  if (!res.ok) throw new ApiError(res.status, "Download failed");
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  a.click();
  URL.revokeObjectURL(url);
}

export function wsUrl(path: string): string {
  const base = import.meta.env.VITE_WS_URL ?? `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}`;
  return `${base}${path}?token=${encodeURIComponent(session?.access_token ?? "")}`;
}
