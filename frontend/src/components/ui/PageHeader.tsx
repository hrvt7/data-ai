import type { ReactNode } from "react";

/**
 * Page title in two tones, like a greeting: the title in ink, the description as a
 * quieter second line. Actions sit on the right as pills.
 */
export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="rise flex flex-col gap-5 px-5 pb-2 pt-7 sm:px-8 lg:flex-row lg:items-end lg:justify-between lg:px-10 lg:pt-9">
      <div className="max-w-3xl">
        {eyebrow && (
          <p className="mb-3 inline-flex items-center gap-2 rounded-full border border-line-strong bg-panel/70 px-3 py-1 text-[11.5px] font-medium text-ink-2">
            <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-lime shadow-[0_0_0_3px_rgb(214_241_92/0.35)]" />
            {eyebrow}
          </p>
        )}
        <h1 className="text-[32px] font-medium leading-[1.05] tracking-[-0.035em] text-ink sm:text-[40px]">{title}</h1>
        {description && (
          <div className="mt-2.5 max-w-2xl text-[15px] leading-relaxed tracking-[-0.01em] text-muted sm:text-[16px]">{description}</div>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function PageBody({ children }: { children: ReactNode }) {
  return <div className="flex flex-col gap-5 px-4 py-6 sm:px-6 lg:gap-6 lg:px-10 lg:py-8">{children}</div>;
}
