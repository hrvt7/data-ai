import { CircleAlert, CircleCheck, Info } from "lucide-react";

import { dateTime } from "@/lib/format";
import type { ActivityEvent } from "@/types/cri";

const icon = { info: Info, warning: CircleAlert, error: CircleAlert };
const tone = { info: "text-muted", warning: "text-warning", error: "text-negative" };

export function ActivityList({ events, limit }: { events: ActivityEvent[]; limit?: number }) {
  const list = [...events].sort((a, b) => b.at.localeCompare(a.at)).slice(0, limit);
  return (
    <ol className="flex flex-col">
      {list.map((e, i) => {
        const Icon = e.step === "done" && e.level === "info" ? CircleCheck : icon[e.level];
        return (
          <li key={`${e.upload_id}-${e.at}-${i}`} className="grid grid-cols-[1rem_1fr_auto] gap-3 border-b border-line py-2.5 text-[13px]">
            <Icon size={15} strokeWidth={1.7} className={`mt-0.5 ${tone[e.level]}`} aria-hidden />
            <div className="min-w-0">
              <p className="text-ink">{e.message}</p>
              <p className="text-[12px] text-muted">
                {e.label ?? e.upload_id} · {e.step}
              </p>
            </div>
            <time dateTime={e.at} className="num whitespace-nowrap text-[12px] text-muted">
              {dateTime(e.at)}
            </time>
          </li>
        );
      })}
    </ol>
  );
}
