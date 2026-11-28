import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, auth, type Session } from "@/api/client";
import type { User } from "@/api/types";

interface AuthCtx {
  user: User | null;
  login: (email: string, password: string) => Promise<void>;
  register: (data: { email: string; full_name: string; password: string; role: string }) => Promise<void>;
  logout: () => void;
}
const Ctx = createContext<AuthCtx>(null!);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(auth.session?.user ?? null);
  useEffect(() => {
    const unsubscribe = auth.subscribe((s) => setUser(s?.user ?? null));
    return () => { unsubscribe(); };
  }, []);
  useEffect(() => {
    if (auth.session) api<User>("/auth/me").then((u) => auth.session && auth.set({ ...auth.session, user: u })).catch(() => {});
  }, []);

  const login = async (email: string, password: string) => {
    auth.set(await api<Session>("/auth/login", { method: "POST", json: { email, password } }));
  };
  const register = async (data: { email: string; full_name: string; password: string; role: string }) => {
    await api("/auth/register", { method: "POST", json: data });
    await login(data.email, data.password);
  };
  return <Ctx.Provider value={{ user, login, register, logout: () => auth.set(null) }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
