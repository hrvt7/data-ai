import type { ReactNode } from "react";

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
    <header className="flex flex-col gap-4 border-b border-line px-5 pb-6 pt-7 sm:px-8 lg:flex-row lg:items-end lg:justify-between lg:px-10 lg:pt-10">
      <div className="max-w-3xl">
        {eyebrow && <p className="eyebrow mb-2">{eyebrow}</p>}
        <h1 className="font-serif text-[30px] leading-[1.1] tracking-[-0.01em] text-ink sm:text-[34px]">{title}</h1>
        {description && <div className="mt-3 max-w-2xl text-[14px] leading-relaxed text-ink-2">{description}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function PageBody({ children }: { children: ReactNode }) {
  return <div className="flex flex-col gap-10 px-5 py-8 sm:px-8 lg:px-10">{children}</div>;
}
