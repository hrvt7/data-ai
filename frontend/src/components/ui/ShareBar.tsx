/** A thin inline bar for a share or a signed value inside a table cell. */
export function ShareBar({ value, max, tone = "accent" }: { value: number; max: number; tone?: "accent" | "negative" }) {
  const width = max > 0 ? Math.min(100, (Math.abs(value) / max) * 100) : 0;
  return (
    <span aria-hidden className="block h-[5px] w-full rounded-full bg-line">
      <span
        className={`block h-full rounded-full ${value < 0 || tone === "negative" ? "bg-negative/70" : "bg-ink/35"}`}
        style={{ width: `${width}%` }}
      />
    </span>
  );
}
