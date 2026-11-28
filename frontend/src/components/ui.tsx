import clsx from "clsx";
import { X, Loader2, Inbox } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { fmt } from "@/lib/format";

export function Card({ className, children, title, action, subtitle }: {
  className?: string; children: ReactNode; title?: ReactNode; action?: ReactNode; subtitle?: ReactNode;
}) {
  return (
    <section className={clsx("card animate-fade-up", className)}>
      {(title || action) && (
        <header className="flex items-start justify-between gap-3 px-5 pt-4">
          <div>
            <h3 className="text-sm font-semibold text-ink">{title}</h3>
            {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className={clsx(title || action ? "p-5 pt-3" : "p-5")}>{children}</div>
    </section>
  );
}

export function PageHeader({ title, subtitle, actions, icon }: { title: string; subtitle?: string; actions?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="flex items-center gap-3">
        {icon && <div className="grid h-11 w-11 place-items-center rounded-2xl border border-line bg-elevated/70 text-brand">{icon}</div>}
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
          {subtitle && <p className="mt-0.5 text-sm text-muted">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

const TONES = {
  ok: "bg-ok/12 text-ok ring-ok/25",
  warn: "bg-warn/12 text-warn ring-warn/25",
  bad: "bg-bad/12 text-bad ring-bad/25",
  info: "bg-info/12 text-info ring-info/25",
  brand: "bg-brand/12 text-brand ring-brand/25",
  accent: "bg-accent/12 text-accent ring-accent/25",
  muted: "bg-faint/10 text-muted ring-line",
} as const;
export type Tone = keyof typeof TONES;

export function Badge({ tone = "muted", children, dot, className }: { tone?: Tone; children: ReactNode; dot?: boolean; className?: string }) {
  return (
    <span className={clsx("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset", TONES[tone], className)}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

const STATUS_TONE: Record<string, Tone> = {
  available: "ok", delivered: "ok", completed: "ok", low: "ok", resolved: "ok",
  limited: "warn", assigned: "info", at_pickup: "info", loaded: "info", scheduled: "info", normal: "muted",
  in_transit: "brand", at_delivery: "brand", driving: "brand", in_progress: "accent", in_use: "brand",
  pending: "warn", medium: "warn", high: "bad", critical: "bad", maintenance: "warn",
  unavailable: "muted", home_time: "accent", off_duty: "muted", on_duty: "info", sleeper: "muted",
  out_of_service: "bad", cancelled: "muted", open: "bad",
};
export function StatusBadge({ value }: { value: string }) {
  return <Badge tone={STATUS_TONE[value] ?? "muted"} dot>{fmt.label(value)}</Badge>;
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={clsx("animate-spin text-brand", className ?? "h-5 w-5")} />;
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted"><Spinner /> {label}</div>;
}

export function Empty({ title, hint, icon }: { title: string; hint?: string; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-12 text-center">
      <div className="grid h-12 w-12 place-items-center rounded-2xl bg-elevated text-faint">{icon ?? <Inbox className="h-5 w-5" />}</div>
      <p className="text-sm font-medium">{title}</p>
      {hint && <p className="max-w-sm text-xs text-muted">{hint}</p>}
    </div>
  );
}

export function Bar({ value, max = 100, tone = "brand", className }: { value: number; max?: number; tone?: Tone; className?: string }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  const color = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad", info: "bg-info", brand: "bg-gradient-to-r from-brand to-accent", accent: "bg-accent", muted: "bg-faint" }[tone];
  return (
    <div className={clsx("h-1.5 w-full overflow-hidden rounded-full bg-line/60", className)}>
      <div className={clsx("h-full rounded-full transition-all duration-700", color)} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function hosTone(hours: number): Tone {
  return hours < 2 ? "bad" : hours < 4 ? "warn" : "ok";
}

export function Ring({ value, size = 76, stroke = 8, tone = "brand", label }: { value: number; size?: number; stroke?: number; tone?: Tone; label?: ReactNode }) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const color = { ok: "rgb(var(--ok))", warn: "rgb(var(--warn))", bad: "rgb(var(--bad))", info: "rgb(var(--info))", brand: "rgb(var(--brand))", accent: "rgb(var(--accent))", muted: "rgb(var(--faint))" }[tone];
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="rgb(var(--line))" strokeWidth={stroke} fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth={stroke} fill="none" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - Math.min(1, value / 100))} style={{ transition: "stroke-dashoffset .8s" }} />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center text-sm font-bold">{label ?? Math.round(value)}</div>
    </div>
  );
}

function Overlay({ onClose, children, side }: { onClose: () => void; children: ReactNode; side?: boolean }) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", h); document.body.style.overflow = prev; };
  }, [onClose]);
  return createPortal(
    <div className={clsx("fixed inset-0 z-[1000] flex bg-black/55 backdrop-blur-sm", side ? "justify-end" : "items-center justify-center p-4")}
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      {children}
    </div>,
    document.body,
  );
}

export function Modal({ open, onClose, title, children, footer, wide }: {
  open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode; wide?: boolean;
}) {
  if (!open) return null;
  return (
    <Overlay onClose={onClose}>
      <div className={clsx("card flex max-h-[90vh] w-full flex-col animate-fade-up bg-surface", wide ? "max-w-3xl" : "max-w-lg")}>
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <h2 className="text-base font-semibold">{title}</h2>
          <button className="rounded-lg p-1 text-muted hover:bg-elevated hover:text-ink" onClick={onClose} aria-label="Close"><X className="h-4 w-4" /></button>
        </div>
        <div className="overflow-y-auto px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-5 py-3">{footer}</div>}
      </div>
    </Overlay>
  );
}

export function Drawer({ open, onClose, title, subtitle, children, footer }: {
  open: boolean; onClose: () => void; title: ReactNode; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode;
}) {
  if (!open) return null;
  return (
    <Overlay onClose={onClose} side>
      <aside className="flex h-full w-full max-w-xl animate-fade-up flex-col border-l border-line bg-surface shadow-2xl">
        <div className="flex items-start justify-between border-b border-line px-6 py-5">
          <div>
            <h2 className="text-lg font-semibold">{title}</h2>
            {subtitle && <div className="mt-1 text-sm text-muted">{subtitle}</div>}
          </div>
          <button className="rounded-lg p-1.5 text-muted hover:bg-elevated hover:text-ink" onClick={onClose} aria-label="Close"><X className="h-4 w-4" /></button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-6 py-4">{footer}</div>}
      </aside>
    </Overlay>
  );
}

export function Field({ label, children, hint, className }: { label: string; children: ReactNode; hint?: string; className?: string }) {
  return (
    <label className={clsx("block", className)}>
      <span className="mb-1.5 block text-xs font-medium text-muted">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[11px] text-faint">{hint}</span>}
    </label>
  );
}

export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { value: T; label: ReactNode }[] }) {
  return (
    <div className="inline-flex rounded-xl border border-line bg-elevated/50 p-1">
      {items.map((it) => (
        <button key={it.value} onClick={() => onChange(it.value)}
          className={clsx("rounded-lg px-3 py-1.5 text-xs font-semibold transition",
            value === it.value ? "bg-surface text-ink shadow-card" : "text-muted hover:text-ink")}>
          {it.label}
        </button>
      ))}
    </div>
  );
}

export function KeyValue({ items }: { items: [ReactNode, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-3">
      {items.map(([k, v], i) => (
        <div key={i}>
          <dt className="label">{k}</dt>
          <dd className="mt-0.5 text-sm">{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

export function SearchInput({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder?: string }) {
  return <input className="input w-64 max-w-full" placeholder={placeholder ?? "Search…"} value={value} onChange={(e) => onChange(e.target.value)} />;
}
