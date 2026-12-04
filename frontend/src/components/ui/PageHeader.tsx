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
    <header className="rise flex flex-col gap-4 px-4 pb-1 pt-5 sm:gap-5 sm:px-8 sm:pb-1 sm:pt-6 lg:flex-row lg:items-end lg:justify-between lg:px-10 lg:pt-7">
      <div className="max-w-3xl">
        {eyebrow && (
          <p className="mb-2 text-[13px] font-medium text-ink-2">{eyebrow}</p>
        )}
        <h1 className="text-[28px] font-bold leading-[1.05] tracking-[-0.035em] text-ink sm:text-[36px]">{title}</h1>
        {description && (
          <div className="mt-1.5 max-w-2xl text-[14px] leading-relaxed text-ink-2 sm:text-[15px]">{description}</div>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function PageBody({ children }: { children: ReactNode }) {
  return <div className="flex flex-col gap-4 px-4 py-5 sm:px-6 lg:gap-5 lg:px-10 lg:py-6">{children}</div>;
}
