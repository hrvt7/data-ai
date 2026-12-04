"use client";

/**
 * Shown while files upload and the engine processes them. The bars are a stylised
 * list-price → net-net waterfall (no data, no progress claim): the stages named below
 * are the real ones, and the active phase is the real one reported by ProcessPanel.
 */
export type Phase = "client" | "upload" | "process" | "ready" | "attention";

const BARS: { kind: "total" | "leak" | "net"; top: number; height: number }[] = [
  { kind: "total", top: 0, height: 100 },
  { kind: "leak", top: 0, height: 9 },
  { kind: "leak", top: 9, height: 11 },
  { kind: "leak", top: 20, height: 7 },
  { kind: "leak", top: 27, height: 12 },
  { kind: "net", top: 39, height: 61 },
];

const STAGES: { phase: Phase[]; label: string }[] = [
  { phase: ["client", "upload"], label: "Feltöltés" },
  { phase: ["process"], label: "Ellenőrzés és elemzés" },
  { phase: ["ready", "attention"], label: "Kész" },
];

const TITLES: Record<Phase, string> = {
  client: "Ügyfél létrehozása",
  upload: "Fájlok feltöltése",
  process: "Feldolgozás",
  ready: "Kész",
  attention: "Kész, hibalistával",
};

export function ProcessingTile({ phase, detail }: { phase: Phase; detail?: string }) {
  const running = phase !== "ready" && phase !== "attention";
  const current = STAGES.findIndex((s) => s.phase.includes(phase));
  return (
    <div role="status" aria-live="polite" data-running={running}
      className="tile-process flex flex-col gap-5 rounded-[var(--radius-lg)] bg-ink p-5 text-paper sm:flex-row sm:items-center sm:gap-8">
      <div aria-hidden className="relative flex h-20 w-48 shrink-0 items-stretch gap-[6px] sm:h-24 sm:w-56">
        {BARS.map((b, i) => (
          <div key={i} className="relative flex-1">
            <span
              className={`wf-bar wf-${b.kind} absolute inset-x-0 rounded-[3px]`}
              style={{ top: `${b.top}%`, height: `${b.height}%`, animationDelay: `${i * 0.16}s` }}
            />
          </div>
        ))}
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-[19px] font-medium tracking-[-0.01em]">
          {TITLES[phase]}
          {running && <span className="wf-dots" aria-hidden />}
        </p>
        {detail && <p className="mt-0.5 text-[13px] text-paper/70">{detail}</p>}
        <ol className="mt-4 flex flex-col gap-1.5 text-[12.5px] sm:flex-row sm:flex-wrap sm:gap-x-5">
          {STAGES.map((s, i) => (
            <li key={s.label} className={`flex items-center gap-2 ${i === current ? "text-paper" : i < current ? "text-paper/70" : "text-paper/40"}`}>
              <span className={`size-1.5 rounded-full ${i < current || !running ? "bg-lime" : i === current ? "wf-pulse bg-lime" : "bg-paper/30"}`} />
              {s.label}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
