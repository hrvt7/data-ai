import Link from "next/link";
import { Check } from "lucide-react";

const STEPS = [
  { href: "/import", label: "Adatimport" },
  { href: "/quality", label: "Adatminőség" },
  { href: "/reports", label: "Riport" },
] as const;

/** Where the user is in the import → quality → report chain, with the next step one tap away. */
export function WorkflowSteps({ current }: { current: (typeof STEPS)[number]["href"] }) {
  const at = STEPS.findIndex((s) => s.href === current);
  return (
    <nav aria-label="Munkafolyamat" className="px-4 sm:px-6 lg:px-10">
      <ol className="flex flex-wrap items-center gap-1.5 text-[13px]">
        {STEPS.map((s, i) => (
          <li key={s.href} className="flex items-center gap-1.5">
            {i > 0 && <span aria-hidden className="h-px w-5 bg-line-strong" />}
            <Link href={s.href} aria-current={i === at ? "step" : undefined}
              className={`pill h-9 ${i === at ? "bg-ink font-medium text-white" : i < at ? "bg-panel text-ink" : "border border-line-strong text-ink-2 hover:text-ink"}`}>
              <span aria-hidden className={`grid h-5 w-5 place-items-center rounded-full text-[11px] ${i === at ? "bg-lime text-ink" : i < at ? "bg-ink text-white" : "bg-paper text-ink-2"}`}>
                {i < at ? <Check size={12} /> : i + 1}
              </span>
              {s.label}
            </Link>
          </li>
        ))}
      </ol>
    </nav>
  );
}
