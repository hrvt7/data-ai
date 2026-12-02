import type { Metadata } from "next";

import { BarList } from "@/components/charts/BarList";
import { ProductTable } from "@/components/products/ProductTable";
import { NoData } from "@/components/ui/NoData";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { getDataSource } from "@/lib/api";
import { percent } from "@/lib/format";
import { categoryLabel, t } from "@/lib/i18n";

export const metadata: Metadata = { title: "Termékek" };

export default async function ProductsPage() {
  const source = getDataSource();
  const [products, totals] = await Promise.all([source.products(), source.skuTotals()]);
  const byId = new Map(products.map((p) => [p.sku_id, p]));
  const rows = totals.flatMap((r) => {
    const product = byId.get(r.sku_id);
    return product ? [{ ...r, product }] : [];
  });
  const byMargin = [...rows].filter((r) => r.contribution_margin !== null)
    .sort((a, b) => (a.contribution_margin ?? 0) - (b.contribution_margin ?? 0));
  const toItem = (r: (typeof rows)[number]) => ({
    key: r.sku_id, label: r.product.sku_name, sublabel: categoryLabel(r.product.category),
    value: r.contribution_margin ?? 0, display: percent(r.contribution_margin), href: `/products/${r.sku_id}`,
  });
  return (
    <>
      <PageHeader eyebrow="Kereskedelem" title={t.nav.products}
        description={`${rows.length} termék (SKU) árlépcsője és fedezete a teljes időszakra, a vevői eredményekkel azonos motorszámításból.`} />
      <PageBody>
        {rows.length === 0 ? <NoData /> : <>
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-2">
          <Section title="Legalacsonyabb fedezeti hányad" description="Ezeknél a termékeknél marad a legkevesebb a nettó árbevételből.">
            <BarList items={byMargin.slice(0, 6).map(toItem)} />
          </Section>
          <Section title="Legmagasabb fedezeti hányad">
            <BarList items={byMargin.slice(-6).reverse().map(toItem)} />
          </Section>
        </div>
        <Section title="Összes termék" description="Rendezhető táblázat; kattints a termék nevére a részletekért.">
          <ProductTable rows={rows} />
        </Section>
        </>}
      </PageBody>
    </>
  );
}
