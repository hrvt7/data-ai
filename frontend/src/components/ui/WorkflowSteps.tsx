import Link from "next/link";

const STEPS = [
  { href: "/import", label: "Adatimport", short: "Import" },
  { href: "/quality", label: "Adatminőség", short: "Minőség" },
  { href: "/reports", label: "Riport", short: "Riport" },
] as const;

/** Where the user is in the import → quality → report chain, with the next step one tap away. */
export function WorkflowSteps({ current }: { current: (typeof STEPS)[number]["href"] }) {
  const at = STEPS.findIndex((s) => s.href === current);
  return (
    <nav aria-label="Munkafolyamat" className="px-4 sm:px-6 lg:px-10">
      <ol className="flex items-center gap-1.5 overflow-x-auto text-[13px]">
        {STEPS.map((s, i) => (
          <li key={s.href} className="flex shrink-0 items-center gap-1.5">
            {i > 0 && <span aria-hidden className="h-px w-4 shrink-0 bg-line-strong" />}
            <Link href={s.href} aria-current={i === at ? "step" : undefined}
              className={`pill h-9 shrink-0 ${i === at ? "bg-panel font-medium text-ink shadow-[0_1px_2px_rgb(17_19_20/0.08)]" : "text-ink-2 hover:text-ink"}`}>
              <span aria-hidden className={`grid h-5 w-5 place-items-center rounded-full text-[11px] ${i === at ? "bg-lime text-ink" : "bg-[#efede8] text-ink-2"}`}>
                {i + 1}
              </span>
              <span className="hidden sm:inline">{s.label}</span><span className="sm:hidden">{s.short}</span>
            </Link>
          </li>
        ))}
      </ol>
    </nav>
  );
}
