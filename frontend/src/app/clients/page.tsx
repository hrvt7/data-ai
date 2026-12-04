import type { Metadata } from "next";

import { ClientFolders, type ClientFolder } from "@/components/clients/ClientFolders";
import { EmptyState } from "@/components/ui/States";
import { PageBody, PageHeader } from "@/components/ui/PageHeader";
import { getDataSource, getEngineClient } from "@/lib/api";
import type { UploadDetail } from "@/types/cri";

export const metadata: Metadata = { title: "Ügyfelek" };

export default async function ClientsPage() {
  const source = getDataSource();
  const meta = await source.meta();
  const api = source.kind === "api" ? getEngineClient() : null;
  let folders: ClientFolder[];
  if (api) {
    const [clients, uploads] = await Promise.all([api.clients(), api.uploads()]);
    folders = clients.map((c) => ({
      id: c.client_id,
      name: c.name,
      country: c.country,
      audits: uploads.filter((u: UploadDetail) => u.client_id === c.client_id),
    }));
  } else {
    folders = [{ id: "sample", name: meta.company, country: "AT", audits: meta.uploads }];
  }
  return (
    <>
      <PageHeader title="Ügyfelek" description="Cégenként egy mappa, benne az elkészült auditok." />
      <PageBody>
        {folders.length === 0 ? (
          <EmptyState title="Még nincs ügyfél">Az első adatimportnál hozod létre az ügyfelet; utána itt jelenik meg a mappája.</EmptyState>
        ) : (
          <ClientFolders folders={folders} currentUploadId={meta.current_upload_id ?? folders.flatMap((f) => f.audits).find((a) => a.status === "ready")?.upload_id ?? null} selectable={source.kind === "api"} />
        )}
      </PageBody>
    </>
  );
}
