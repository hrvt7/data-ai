"use client";

import { useState } from "react";

import { DataTable, type Column } from "@/components/ui/DataTable";
import { Select } from "@/components/ui/Select";
import { EmptyState } from "@/components/ui/States";
import { eur, eurPrecise, integer, percent } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";
import type { Product, SkuTotals } from "@/types/cri";

export type ProductRow = SkuTotals & { product: Product };

export function ProductTable({ rows }: { rows: ProductRow[] }) {
  const [category, setCategory] = useState("");
  const [tier, setTier] = useState("");
  const [query, setQuery] = useState("");
  const categories = [...new Set(rows.map((r) => r.product.category))];
  const visible = rows.filter(
        (r) =>
          (!category || r.product.category === category) &&
          (!tier || r.product.price_tier === tier) &&
          (!query || `${r.product.sku_name} ${r.sku_id}`.toLowerCase().includes(query.toLowerCase())),
  );
  const columns: Column<ProductRow>[] = [
    { key: "name", header: "Termék", render: (r) => r.product.sku_name, sortValue: (r) => r.product.sku_name },
    { key: "cat", header: "Kategória", hideBelow: "md", render: (r) => <span className="text-ink-2">{categoryLabel(r.product.category)}</span>,
      sortValue: (r) => r.product.category },
    { key: "tier", header: "Ársáv", hideBelow: "lg", render: (r) => <span className="text-ink-2">{t.tiers[r.product.price_tier]}</span> },
    { key: "units", header: "Mennyiség", align: "right", hideBelow: "lg", render: (r) => integer(r.units), sortValue: (r) => r.units },
    { key: "net", header: t.measures.net_invoice_eur, align: "right", render: (r) => eur(r.net_invoice_eur), sortValue: (r) => r.net_invoice_eur },
    { key: "price", header: "Nettó ár / db", align: "right", hideBelow: "md", render: (r) => eurPrecise(r.net_price_per_unit_eur), sortValue: (r) => r.net_price_per_unit_eur },
    { key: "contrib", header: t.measures.contribution_eur, align: "right", sortValue: (r) => r.contribution_eur,
      render: (r) => <span className={r.contribution_eur < 0 ? "text-negative" : ""}>{eur(r.contribution_eur)}</span> },
    { key: "margin", header: "Fedezet %", align: "right", sortValue: (r) => r.contribution_margin,
      render: (r) => <span className={(r.contribution_margin ?? 0) < 0 ? "text-negative" : ""}>{percent(r.contribution_margin)}</span> },
  ];
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1">
          <span className="eyebrow">Keresés</span>
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Név vagy SKU"
            className="h-9 w-56 rounded-full border border-line-strong bg-panel px-3 text-[13px] placeholder:text-faint" />
        </label>
        <Select label="Kategória" value={category} onChange={setCategory} allLabel={t.filters.all}
          options={categories.map((c) => ({ value: c, label: categoryLabel(c) }))} />
        <Select label="Ársáv" value={tier} onChange={setTier} allLabel={t.filters.all}
          options={Object.entries(t.tiers).map(([value, label]) => ({ value, label }))} />
        <p className="num ml-auto self-center text-[12.5px] text-muted">{visible.length} / {rows.length} termék</p>
      </div>
      {visible.length === 0 ? (
        <EmptyState title={t.common.empty} />
      ) : (
        <DataTable rows={visible} columns={columns} rowKey={(r) => r.sku_id} rowHref={(r) => `/products/${r.sku_id}`}
          initialSort={{ key: "contrib", dir: "desc" }} caption="Termékek profitabilitása" />
      )}
    </div>
  );
}
