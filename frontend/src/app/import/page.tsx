import type { Metadata } from "next";

import { ActivityList } from "@/components/dashboard/ActivityList";
import { ImportWorkbench } from "@/components/import/ImportWorkbench";
import { UploadHistory } from "@/components/import/UploadHistory";
import { WorkflowSteps } from "@/components/ui/WorkflowSteps";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { Section } from "@/components/ui/Section";
import { EmptyState } from "@/components/ui/States";
import { engineConnection, getDataSource } from "@/lib/api";

export const metadata: Metadata = { title: "Adatimport" };

export default async function ImportPage() {
  const source = getDataSource();
  const [template, meta, activity] = await Promise.all([source.template(), source.meta(), source.activity()]);
  return (
    <>
      <div className="pt-6 lg:pt-8"><WorkflowSteps current="/import" /></div>
      <PageHeader title="Adatimport"
        description="Ügyféladat betöltése a CRI-sablon szerint: táblánként egy CSV, vagy egy Excel-munkafüzet." />
      <PageBody>
        <ImportWorkbench template={template} engineConfigured={engineConnection().configured} />
        <Section title="Korábbi feldolgozások" description={source.kind === "demo" ? "Feldolgozott feltöltések (demó-munkaterület)." : "A munkaterület feltöltései, legújabb elöl."}>
          {meta.uploads.length ? <UploadHistory uploads={meta.uploads} /> : <EmptyState title="Még nincs feltöltés." />}
        </Section>
        {activity.length > 0 && (
          <details className="card group p-5 sm:p-6">
            <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between text-[15px] font-semibold text-ink">
              Feldolgozási napló <span className="text-[12.5px] font-normal text-ink-2 group-open:hidden">megnyitás</span>
            </summary>
            <div className="mt-4"><ActivityList events={activity} limit={20} /></div>
          </details>
        )}
      </PageBody>
    </>
  );
}
