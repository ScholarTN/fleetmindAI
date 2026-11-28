import { useId } from "react";

export function Logo({ compact }: { compact?: boolean }) {
  const id = useId().replace(/:/g, "");
  return (
    <div className="flex items-center gap-2.5">
      <svg viewBox="0 0 64 64" className="h-8 w-8" aria-hidden>
        <defs><linearGradient id={id} x1="0" x2="1" y1="0" y2="1"><stop offset="0" stopColor="rgb(var(--brand))" /><stop offset="1" stopColor="rgb(var(--accent))" /></linearGradient></defs>
        <rect width="64" height="64" rx="16" fill="rgb(var(--elevated))" stroke="rgb(var(--line))" />
        <path d="M14 40h22l6-12h8M18 24h18" stroke={`url(#${id})`} strokeWidth="5" strokeLinecap="round" fill="none" />
        <circle cx="22" cy="46" r="4" fill="rgb(var(--brand))" /><circle cx="44" cy="46" r="4" fill="rgb(var(--accent))" />
      </svg>
      {!compact && (
        <div className="leading-tight">
          <p className="text-[15px] font-extrabold tracking-tight">FleetMind <span className="gradient-text">AI</span></p>
          <p className="text-[10px] font-medium uppercase tracking-[0.14em] text-faint">Logistics Copilot</p>
        </div>
      )}
    </div>
  );
}
