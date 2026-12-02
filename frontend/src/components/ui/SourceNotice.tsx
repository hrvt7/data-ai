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
      <div role="note" className="px-4 pt-2 sm:px-6 lg:px-10">
        <p className="inline-flex max-w-full flex-wrap items-center gap-x-2 gap-y-1 rounded-full bg-warning-soft px-3.5 py-1.5 text-[12px] text-ink-2">
          <span className="inline-flex items-center gap-1.5 font-medium text-warning">
            <FlaskConical size={13} strokeWidth={1.9} aria-hidden />
            {t.app.demoBadge}
          </span>
          <span className="text-muted">·</span>
          <span>{meta.company} szimulátor · seed {meta.seed} · motor v{meta.code_version}</span>
          <span className="hidden text-muted xl:inline">— {t.app.demoNotice}</span>
        </p>
      </div>
    );
  }
  const current = meta.uploads.find((u) => u.upload_id === meta.current_upload_id);
  return (
    <div role="note" className="px-4 pt-2 sm:px-6 lg:px-10">
      <p className="inline-flex max-w-full flex-wrap items-center gap-x-2 gap-y-1 rounded-full bg-accent-soft px-3.5 py-1.5 text-[12px] text-ink-2">
        <span className="inline-flex items-center gap-1.5 font-medium text-accent-ink">
          <Database size={13} strokeWidth={1.9} aria-hidden /> Python-motor
        </span>
        <span className="text-muted">·</span>
        {current ? (
          <span>{meta.company} · {current.label ?? current.upload_id} ({current.upload_id}) · motor v{meta.code_version}</span>
        ) : (
          <span>Még nincs hibátlanul feldolgozott feltöltés. <Link href="/import" className="font-medium text-ink underline-offset-2 hover:underline">Adatimport →</Link></span>
        )}
      </p>
    </div>
  );
}
