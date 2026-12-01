"use client";

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { bridgeSteps } from "@/lib/bridge";
import { eur, eurCompact } from "@/lib/format";
import type { PvmBridge } from "@/types/cri";

/** Revenue bridge from the base to the current period. The y axis starts near the data
 * (not at zero) so that effects of a few percent stay visible; this is stated on screen. */
export function BridgeChart({ bridge, height = 300 }: { bridge: PvmBridge; height?: number }) {
  const steps = bridgeSteps(bridge);
  const low = Math.min(...steps.map((s) => (s.kind === "total" ? s.end : s.start)));
  const high = Math.max(...steps.map((s) => s.end));
  const pad = (high - low) * 0.15 || Math.abs(high) * 0.05 || 1;
  const floor = Math.max(0, low - pad);
  const data = steps.map((s) => ({ ...s, base: s.kind === "total" ? floor : s.start, span: s.kind === "total" ? s.end - floor : s.end - s.start }));
  return (
    <figure className="w-full" aria-label="Árbevétel-híd az alapidőszaktól az összevetett időszakig">
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }} barCategoryGap="20%">
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: "var(--color-line-strong)" }}
              tick={{ fontSize: 10.5, fill: "var(--color-muted)" }} interval={0} angle={-30} textAnchor="end" height={64} />
            <YAxis domain={[floor, "auto"]} tickFormatter={(v: number) => eurCompact(v)} tickLine={false} axisLine={false}
              width={68} tick={{ fontSize: 11, fill: "var(--color-muted)" }} allowDataOverflow />
            <Tooltip
              cursor={{ fill: "var(--color-line)", opacity: 0.35 }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const s = payload[0].payload as (typeof data)[number];
                return (
                  <div className="rounded-sm border border-line-strong bg-panel px-3 py-2 text-[12px] shadow-sm">
                    <p className="font-medium text-ink">{s.label}</p>
                    <p className="num text-ink-2">{s.kind === "delta" && s.value > 0 ? "+" : ""}{eur(s.value)}</p>
                  </div>
                );
              }}
            />
            <Bar dataKey="base" stackId="b" fill="transparent" isAnimationActive={false} />
            <Bar dataKey="span" stackId="b" isAnimationActive={false}>
              {data.map((s) => (
                <Cell key={s.key}
                  fill={s.kind === "total" ? (s.key === "current" ? "var(--color-accent)" : "var(--color-ink-2)") : s.value > 0 ? "var(--color-positive)" : "var(--color-negative)"}
                  fillOpacity={s.kind === "total" ? 0.85 : 0.6} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-1 text-[11.5px] text-muted">A függőleges tengely nem nulláról indul, hogy a néhány százalékos hatások is láthatók legyenek.</figcaption>
    </figure>
  );
}
