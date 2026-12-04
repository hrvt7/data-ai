"use client";

import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { eur, eurMillions, monthLabel } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { MonthPoint } from "@/types/cri";

export function TrendChart({ data, height = 260 }: { data: MonthPoint[]; height?: number }) {
  return (
    <figure className="w-full" aria-label="Nettó árbevétel és fedezet havonta">
      <div style={{ ["--h" as string]: `${height}px` }} className="h-[200px] w-full sm:h-[var(--h)]">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
            <defs>
              <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#ffcf33" stopOpacity={0.5} />
                <stop offset="100%" stopColor="#ffcf33" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="var(--color-line)" strokeDasharray="2 4" />
            <XAxis
              dataKey="month"
              tickFormatter={(m: string) => monthLabel(m)}
              tickLine={false}
              axisLine={{ stroke: "var(--color-line-strong)" }}
              tick={{ fontSize: 11.5, fill: "var(--color-ink-2)" }}
              minTickGap={24}
            />
            <YAxis
              tickFormatter={(v: number) => eurMillions(v)}
              tickLine={false}
              axisLine={false}
              width={64}
              tick={{ fontSize: 11.5, fill: "var(--color-ink-2)" }}
            />
            <Tooltip
              content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null;
                const p = payload[0].payload as MonthPoint;
                return (
                  <div className="rounded-[10px] bg-ink px-3.5 py-2.5 text-[12px] text-white shadow-lg">
                    <p className="font-medium text-white">{monthLabel(String(label), false)}</p>
                    <p className="num text-white/80">
                      {t.measures.net_invoice_eur}: {eur(p.net_invoice_eur)}
                    </p>
                    <p className="num text-white/80">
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
              wrapperStyle={{ fontSize: 12 }}
              formatter={(value: string) => <span style={{ color: "var(--color-ink-2)" }}>{value}</span>}
            />
            <Area
              type="monotone"
              dataKey="net_invoice_eur"
              name={t.measures.net_invoice_eur}
              stroke="var(--color-lime-deep)"
              strokeWidth={2}
              fill="url(#trendFill)"
              fillOpacity={1}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="contribution_eur"
              name={t.measures.contribution_eur}
              stroke="var(--color-ink)"
              strokeWidth={1.8}
              strokeDasharray="1 0"
              dot={false}
              activeDot={{ r: 4, fill: "var(--color-ink)", stroke: "#fff", strokeWidth: 2 }}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
