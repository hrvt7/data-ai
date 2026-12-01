import Link from "next/link";
import { Database, FlaskConical } from "lucide-react";

import { getDataSource } from "@/lib/api";
import { t } from "@/lib/i18n";

/** Tells on every page where the numbers come from: synthetic demo or a real upload. */
export async function SourceNotice() {
  const source = getDataSource();
  const meta = await source.meta();
  if (source.kind === "demo") {
    return (
      <div role="note" className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line bg-warning-soft/60 px-5 py-2 text-[12.5px] text-ink-2 sm:px-8 lg:px-10">
        <span className="inline-flex items-center gap-1.5 font-medium text-warning">
          <FlaskConical size={14} strokeWidth={1.8} aria-hidden />
          {t.app.demoBadge}
        </span>
        <span>{meta.company} szimulátor · seed {meta.seed} · motor v{meta.code_version}</span>
        <span className="hidden text-muted md:inline">— {t.app.demoNotice}</span>
      </div>
    );
  }
  const current = meta.uploads.find((u) => u.upload_id === meta.current_upload_id);
  return (
    <div role="note" className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line bg-accent-soft/50 px-5 py-2 text-[12.5px] text-ink-2 sm:px-8 lg:px-10">
      <span className="inline-flex items-center gap-1.5 font-medium text-accent-ink">
        <Database size={14} strokeWidth={1.8} aria-hidden /> Python-motor
      </span>
      {current ? (
        <span>{meta.company} · {current.label ?? current.upload_id} ({current.upload_id}) · motor v{meta.code_version}</span>
      ) : (
        <span>Még nincs hibátlanul feldolgozott feltöltés. <Link href="/import" className="text-accent hover:underline">Adatimport →</Link></span>
      )}
    </div>
  );
}
