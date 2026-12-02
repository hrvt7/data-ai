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
    <header className="rise flex flex-col gap-4 px-4 pb-1 pt-5 sm:gap-5 sm:px-8 sm:pb-2 sm:pt-7 lg:flex-row lg:items-end lg:justify-between lg:px-10 lg:pt-9">
      <div className="max-w-3xl">
        {eyebrow && (
          <p className="mb-2 text-[13px] font-medium text-ink-2">{eyebrow}</p>
        )}
        <h1 className="text-[28px] font-medium leading-[1.05] tracking-[-0.035em] text-ink sm:text-[40px]">{title}</h1>
        {description && (
          <div className="mt-2 max-w-2xl text-[14.5px] leading-relaxed tracking-[-0.01em] text-ink-2 sm:mt-2.5 sm:text-[16px]">{description}</div>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function PageBody({ children }: { children: ReactNode }) {
  return <div className="flex flex-col gap-5 px-4 py-6 sm:px-6 lg:gap-6 lg:px-10 lg:py-8">{children}</div>;
}
