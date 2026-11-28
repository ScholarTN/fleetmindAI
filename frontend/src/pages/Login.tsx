import { ArrowRight, Bot, Gauge, MapPinned, ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Logo } from "@/components/Logo";
import { Spinner } from "@/components/ui";
import { useAuth } from "@/hooks/useAuth";

const DEMO = [
  { email: "admin@fleetmind.ai", role: "Administrator" },
  { email: "dispatcher@fleetmind.ai", role: "Dispatcher" },
  { email: "fleet@fleetmind.ai", role: "Fleet Manager" },
  { email: "safety@fleetmind.ai", role: "Safety Manager" },
];

const FEATURES = [
  { icon: Bot, title: "AI Copilot", text: "Ask in plain English — it reads live fleet data and FMCSA rules." },
  { icon: Sparkles, title: "AI Dispatch", text: "Ranks drivers by deadhead, Hours of Service, safety and on-time history." },
  { icon: MapPinned, title: "Live tracking", text: "Real-time positions, ETA prediction and late-delivery risk." },
  { icon: Gauge, title: "Predictive maintenance", text: "Breakdown risk scoring before failures happen." },
];

export default function Login() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [form, setForm] = useState({ email: "admin@fleetmind.ai", password: "password123", full_name: "", role: "dispatcher" });
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e?: React.FormEvent, override?: { email: string; password: string }) => {
    e?.preventDefault();
    setBusy(true);
    try {
      if (mode === "register" && !override) await register(form);
      else await login(override?.email ?? form.email, override?.password ?? form.password);
    } catch (err) {
      toast.error((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-full lg:grid-cols-[1.15fr_1fr]">
      <section className="relative hidden overflow-hidden border-r border-line lg:block">
        <div className="absolute inset-0 bg-[radial-gradient(800px_500px_at_20%_20%,rgb(var(--brand)/.18),transparent),radial-gradient(700px_500px_at_80%_80%,rgb(var(--accent)/.2),transparent)]" />
        <svg className="absolute inset-0 h-full w-full opacity-[0.15]" aria-hidden>
          <defs><pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="rgb(var(--muted))" strokeWidth=".5" /></pattern></defs>
          <rect width="100%" height="100%" fill="url(#grid)" />
        </svg>
        <div className="relative flex h-full flex-col justify-between p-12">
          <Logo />
          <div className="max-w-xl">
            <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-brand/30 bg-brand/10 px-3 py-1 text-xs font-semibold text-brand">
              <Sparkles className="h-3.5 w-3.5" /> AI-powered transportation management
            </p>
            <h1 className="text-5xl font-extrabold leading-[1.05] tracking-tight">
              Run your fleet with an <span className="gradient-text">AI operations copilot.</span>
            </h1>
            <p className="mt-5 text-lg text-muted">
              Dispatch smarter, predict delays and breakdowns before they happen, and keep every driver compliant with Hours of Service.
            </p>
            <div className="mt-10 grid grid-cols-2 gap-4">
              {FEATURES.map((f) => (
                <div key={f.title} className="card p-4">
                  <f.icon className="h-5 w-5 text-brand" />
                  <p className="mt-2 text-sm font-semibold">{f.title}</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted">{f.text}</p>
                </div>
              ))}
            </div>
          </div>
          <p className="flex items-center gap-2 text-xs text-faint"><ShieldCheck className="h-4 w-4" /> JWT auth · role-based access · FastAPI · PostgreSQL · React</p>
        </div>
      </section>

      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><Logo /></div>
          <h2 className="text-2xl font-bold">{mode === "login" ? "Welcome back" : "Create your account"}</h2>
          <p className="mt-1 text-sm text-muted">{mode === "login" ? "Sign in to the operations console." : "Join your team on FleetMind."}</p>
          <form onSubmit={submit} className="mt-6 space-y-4">
            {mode === "register" && (
              <input className="input" placeholder="Full name" value={form.full_name} onChange={set("full_name")} required minLength={2} />
            )}
            <input className="input" type="email" placeholder="Email" value={form.email} onChange={set("email")} required autoComplete="email" />
            <input className="input" type="password" placeholder="Password" value={form.password} onChange={set("password")} required minLength={mode === "register" ? 8 : 1} autoComplete="current-password" />
            {mode === "register" && (
              <select className="input" value={form.role} onChange={set("role")}>
                <option value="dispatcher">Dispatcher</option>
                <option value="fleet_manager">Fleet Manager</option>
                <option value="safety_manager">Safety Manager</option>
                <option value="driver_manager">Driver Manager</option>
              </select>
            )}
            <button className="btn-primary w-full py-2.5" disabled={busy}>
              {busy ? <Spinner className="h-4 w-4 text-white" /> : <>{mode === "login" ? "Sign in" : "Create account"} <ArrowRight className="h-4 w-4" /></>}
            </button>
          </form>
          <button className="mt-4 w-full text-center text-sm text-muted hover:text-ink" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "New here? Create an account" : "Already have an account? Sign in"}
          </button>

          {mode === "login" && (
            <div className="mt-8">
              <p className="label mb-2">One-click demo accounts</p>
              <div className="grid grid-cols-2 gap-2">
                {DEMO.map((d) => (
                  <button key={d.email} onClick={() => submit(undefined, { email: d.email, password: "password123" })}
                    className="rounded-xl border border-line bg-elevated/40 px-3 py-2 text-left transition hover:border-brand/40" disabled={busy}>
                    <p className="text-xs font-semibold">{d.role}</p>
                    <p className="truncate text-[11px] text-faint">{d.email}</p>
                  </button>
                ))}
              </div>
              <p className="mt-3 text-center text-[11px] text-faint">Demo password: <code className="font-mono">password123</code></p>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
