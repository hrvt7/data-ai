import type { ReactNode } from "react";

/** A titled white card. */
export function Section({
  title,
  description,
  actions,
  children,
  id,
  className = "",
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  id?: string;
  className?: string;
}) {
  return (
    <section id={id} aria-labelledby={id ? `${id}-title` : undefined} className={`card rise min-w-0 p-5 sm:p-6 ${className}`}>
      <div className="mb-5 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 id={id ? `${id}-title` : undefined} className="text-[15px] font-semibold tracking-[-0.015em] text-ink">
            {title}
          </h2>
          {description && <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-muted">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
      {children}
    </section>
  );
}
