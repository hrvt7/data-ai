import { FlaskConical } from "lucide-react";

import type { DatasetMeta } from "@/types/cri";
import { t } from "@/lib/i18n";

/** Marks every page that shows synthetic data. Never hidden while the demo source is active. */
export function DemoNotice({ meta }: { meta: DatasetMeta }) {
  return (
    <div
      role="note"
      className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line bg-warning-soft/60 px-5 py-2 text-[12.5px] text-ink-2 sm:px-8 lg:px-10"
    >
      <span className="inline-flex items-center gap-1.5 font-medium text-warning">
        <FlaskConical size={14} strokeWidth={1.8} aria-hidden />
        {t.app.demoBadge}
      </span>
      <span>{meta.company} szimulátor · seed {meta.seed} · motor v{meta.code_version}</span>
      <span className="hidden text-muted md:inline">— {t.app.demoNotice}</span>
    </div>
  );
}
