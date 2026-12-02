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
            <CartesianGrid vertical={false} stroke="var(--color-line)" strokeDasharray="2 4" />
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
                  <div className="rounded-2xl bg-ink px-3.5 py-2.5 text-[12px] text-white shadow-lg">
                    <p className="font-medium text-lime">{s.label}</p>
                    <p className="num text-white/80">{s.kind === "delta" && s.value > 0 ? "+" : ""}{eur(s.value)}</p>
                  </div>
                );
              }}
            />
            <Bar dataKey="base" stackId="b" fill="transparent" isAnimationActive={false} />
            <Bar dataKey="span" stackId="b" isAnimationActive={false} radius={[6, 6, 6, 6]} maxBarSize={44}>
              {data.map((s) => (
                <Cell key={s.key}
                  fill={s.kind === "total" ? (s.key === "current" ? "var(--color-accent-2)" : "var(--color-ink)") : s.value > 0 ? "var(--color-accent-2)" : "var(--color-rust)"}
                  fillOpacity={s.kind === "total" ? 0.9 : 0.75} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-1 text-[11.5px] text-muted">A függőleges tengely nem nulláról indul, hogy a néhány százalékos hatások is láthatók legyenek.</figcaption>
    </figure>
  );
}
