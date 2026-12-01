import type { Metadata } from "next";

import { ImportWorkbench } from "@/components/import/ImportWorkbench";
import { UploadHistory } from "@/components/import/UploadHistory";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { engineConnection, getDataSource } from "@/lib/api";

export const metadata: Metadata = { title: "Adatimport" };

export default async function ImportPage() {
  const source = getDataSource();
  const [template, meta] = await Promise.all([source.template(), source.meta()]);
  return (
    <>
      <PageHeader eyebrow="Adat" title="Adatimport"
        description="Ügyféladat betöltése a CRI-sablon szerint. A böngésző csak formai előellenőrzést végez; beolvasás, validáció és számítás a Python-motorban történik." />
      <PageBody>
        <ImportWorkbench template={template} engineConfigured={engineConnection().configured} />
        <Section title="Korábbi feldolgozások" description="A Python-pipeline által ténylegesen feldolgozott feltöltések (demó-munkaterület).">
          <UploadHistory uploads={meta.uploads} />
        </Section>
      </PageBody>
    </>
  );
}
