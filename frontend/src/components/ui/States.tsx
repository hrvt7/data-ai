import type { ReactNode } from "react";

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="border border-dashed border-line-strong px-6 py-10 text-center">
      <p className="text-[14px] font-medium text-ink">{title}</p>
      {children && <div className="mx-auto mt-2 max-w-md text-[13px] text-muted">{children}</div>}
    </div>
  );
}

export function LoadingState({ label = "Betöltés…" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="flex items-center gap-3 py-10 text-[13px] text-muted">
      <span aria-hidden className="h-3 w-3 animate-pulse rounded-full bg-accent/40" />
      {label}
    </div>
  );
}
