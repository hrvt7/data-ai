"use client";

import { DataTable, type Column } from "@/components/ui/DataTable";
import { ShareBar } from "@/components/ui/ShareBar";
import { eur, percent } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { Customer, CustomerTotals } from "@/types/cri";

type Row = CustomerTotals & { customer: Customer };

export function CustomerTable({ rows }: { rows: Row[] }) {
  const maxNet = Math.max(...rows.map((r) => r.net_invoice_eur));
  const columns: Column<Row>[] = [
    { key: "name", header: "Vevő", render: (r) => r.customer.name, sortValue: (r) => r.customer.name },
    { key: "channel", header: "Csatorna", hideBelow: "md", render: (r) => <span className="text-ink-2">{t.channels[r.customer.channel]}</span>,
      sortValue: (r) => r.customer.channel },
    { key: "country", header: "Piac", hideBelow: "md", render: (r) => <span className="text-ink-2">{t.countries[r.customer.country] ?? r.customer.country}</span> },
    { key: "net", header: t.measures.net_invoice_eur, align: "right", sortValue: (r) => r.net_invoice_eur,
      render: (r) => (
        <span className="flex items-center justify-end gap-3">
          <span className="hidden w-20 lg:block"><ShareBar value={r.net_invoice_eur} max={maxNet} /></span>
          {eur(r.net_invoice_eur)}
        </span>
      ) },
    { key: "price", header: t.measures.net_price_per_unit_eur, align: "right", hideBelow: "lg",
      render: (r) => `${r.net_price_per_unit_eur?.toLocaleString("hu-HU", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`,
      sortValue: (r) => r.net_price_per_unit_eur },
    { key: "disc", header: t.measures.discount_rate, align: "right", hideBelow: "sm", render: (r) => percent(r.discount_rate), sortValue: (r) => r.discount_rate },
    { key: "contrib", header: t.measures.contribution_eur, align: "right", sortValue: (r) => r.contribution_eur,
      render: (r) => <span className={r.contribution_eur < 0 ? "text-negative" : ""}>{eur(r.contribution_eur)}</span> },
    { key: "margin", header: "Fedezet %", align: "right", sortValue: (r) => r.contribution_margin,
      render: (r) => <span className={(r.contribution_margin ?? 0) < 0 ? "font-medium text-negative" : ""}>{percent(r.contribution_margin)}</span> },
  ];
  return (
    <DataTable rows={rows} columns={columns} rowKey={(r) => r.customer_id} rowHref={(r) => `/customers/${r.customer_id}`}
      initialSort={{ key: "contrib", dir: "desc" }} caption="Vevők profitabilitása" />
  );
}
