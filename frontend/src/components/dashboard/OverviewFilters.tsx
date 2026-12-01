"use client";

import { RotateCcw } from "lucide-react";

import { Select } from "@/components/ui/Select";
import { monthLabel } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";
import type { Customer, OverviewFilters as Filters } from "@/types/cri";

export function OverviewFilters({
  value,
  onChange,
  months,
  customers,
  categories,
  countries,
}: {
  value: Filters;
  onChange: (next: Filters) => void;
  months: string[];
  customers: Customer[];
  categories: string[];
  countries: string[];
}) {
  const set = (patch: Partial<Filters>) => onChange({ ...value, ...patch });
  const monthOptions = months.map((m) => ({ value: m, label: monthLabel(m) }));
  const active = Object.values(value).some(Boolean);
  return (
    <div className="flex flex-wrap items-end gap-3" role="group" aria-label="Szűrők">
      <Select label={t.filters.from} value={value.fromMonth ?? ""} options={monthOptions} allLabel={t.filters.all}
        onChange={(v) => set({ fromMonth: v || undefined })} />
      <Select label={t.filters.to} value={value.toMonth ?? ""} options={monthOptions} allLabel={t.filters.all}
        onChange={(v) => set({ toMonth: v || undefined })} />
      <Select label={t.filters.customer} value={value.customerId ?? ""} allLabel={t.filters.all}
        options={customers.map((c) => ({ value: c.customer_id, label: c.name }))}
        onChange={(v) => set({ customerId: v || undefined })} />
      <Select label={t.filters.category} value={value.category ?? ""} allLabel={t.filters.all}
        options={categories.map((c) => ({ value: c, label: categoryLabel(c) }))}
        onChange={(v) => set({ category: v || undefined })} />
      <Select label={t.filters.market} value={value.country ?? ""} allLabel={t.filters.all}
        options={countries.map((c) => ({ value: c, label: t.countries[c] ?? c }))}
        onChange={(v) => set({ country: v || undefined })} />
      {active && (
        <button type="button" onClick={() => onChange({})}
          className="inline-flex h-8 items-center gap-1.5 px-2 text-[12.5px] text-muted hover:text-ink">
          <RotateCcw size={13} /> {t.filters.reset}
        </button>
      )}
    </div>
  );
}
