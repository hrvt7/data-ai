"use client";

import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { eur, eurCompact, monthLabel } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { MonthPoint } from "@/types/cri";

export function TrendChart({ data, height = 260 }: { data: MonthPoint[]; height?: number }) {
  return (
    <figure className="w-full" aria-label="Nettó árbevétel és fedezet havonta">
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis
              dataKey="month"
              tickFormatter={(m: string) => monthLabel(m)}
              tickLine={false}
              axisLine={{ stroke: "var(--color-line-strong)" }}
              tick={{ fontSize: 11, fill: "var(--color-muted)" }}
              minTickGap={24}
            />
            <YAxis
              tickFormatter={(v: number) => eurCompact(v)}
              tickLine={false}
              axisLine={false}
              width={64}
              tick={{ fontSize: 11, fill: "var(--color-muted)" }}
            />
            <Tooltip
              content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null;
                const p = payload[0].payload as MonthPoint;
                return (
                  <div className="rounded-sm border border-line-strong bg-panel px-3 py-2 text-[12px] shadow-sm">
                    <p className="font-medium text-ink">{monthLabel(String(label), false)}</p>
                    <p className="num text-ink-2">
                      {t.measures.net_invoice_eur}: {eur(p.net_invoice_eur)}
                    </p>
                    <p className="num text-ink-2">
                      {t.measures.contribution_eur}: {eur(p.contribution_eur)}
                    </p>
                  </div>
                );
              }}
            />
            <Legend
              verticalAlign="top"
              align="right"
              height={28}
              iconSize={10}
              wrapperStyle={{ fontSize: 12, color: "var(--color-ink-2)" }}
            />
            <Area
              type="monotone"
              dataKey="net_invoice_eur"
              name={t.measures.net_invoice_eur}
              stroke="var(--color-accent)"
              strokeWidth={1.6}
              fill="var(--color-accent-soft)"
              fillOpacity={0.7}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="contribution_eur"
              name={t.measures.contribution_eur}
              stroke="var(--color-ink)"
              strokeWidth={1.6}
              dot={false}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
