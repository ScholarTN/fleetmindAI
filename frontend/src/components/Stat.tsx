import clsx from "clsx";
import type { ReactNode } from "react";
import { Area, AreaChart, ResponsiveContainer } from "recharts";

export function Stat({ label, value, hint, icon, trend, tone = "brand", className }: {
  label: string; value: ReactNode; hint?: ReactNode; icon?: ReactNode; trend?: number[]; tone?: "brand" | "accent" | "ok" | "warn" | "bad"; className?: string;
}) {
  const color = `rgb(var(--${tone}))`;
  const id = `g-${label.replace(/\W/g, "")}`;
  return (
    <div className={clsx("card relative overflow-hidden p-4 animate-fade-up", className)}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="label">{label}</p>
          <p className="mt-1.5 whitespace-nowrap text-2xl font-bold tracking-tight">{value}</p>
          {hint && <p className="mt-1 text-xs leading-snug text-muted">{hint}</p>}
        </div>
        {icon && <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl" style={{ background: `rgb(var(--${tone}) / .12)`, color }}>{icon}</div>}
      </div>
      {trend && trend.length > 1 && (
        <div className="-mx-4 -mb-4 mt-2 h-12">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trend.map((v, i) => ({ i, v }))} margin={{ top: 4, bottom: 0, left: 0, right: 0 }}>
              <defs>
                <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={color} stopOpacity={0.35} />
                  <stop offset="100%" stopColor={color} stopOpacity={0} />
                </linearGradient>
              </defs>
              <Area type="monotone" dataKey="v" stroke={color} strokeWidth={2} fill={`url(#${id})`} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
