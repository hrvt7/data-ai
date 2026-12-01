/** Display formatting only (Hungarian locale). No business logic here. */
const LOCALE = "hu-HU";

const eurFull = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 });
const eurCents = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const intFmt = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 });
const pctFmt = new Intl.NumberFormat(LOCALE, { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** 42 056 369 € */
export function eur(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return `${eurFull.format(value)} €`;
}

/** 2,48 € */
export function eurPrecise(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return `${eurCents.format(value)} €`;
}

/** 42,1 M € / 856 E € / 6624 € (small amounts stay exact to the euro) */
export function eurCompact(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  const abs = Math.abs(value);
  const fmt = (v: number, digits: number) =>
    new Intl.NumberFormat(LOCALE, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
  if (abs >= 1_000_000) return `${fmt(value / 1_000_000, abs >= 10_000_000 ? 1 : 2)} M €`;
  if (abs >= 100_000) return `${fmt(value / 1_000, 0)} E €`;
  return `${fmt(value, 0)} €`;
}

export function integer(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return intFmt.format(value);
}

/** 0.2463 → 24,6% */
export function percent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return pctFmt.format(value);
}

/** 2026-03 → 2026. márc. */
export function monthLabel(month: string, short = true): string {
  const [year, m] = month.split("-").map(Number);
  const name = new Intl.DateTimeFormat(LOCALE, { month: short ? "short" : "long" }).format(new Date(year, m - 1, 1));
  return `${year}. ${name}`;
}

export function dateTime(iso: string): string {
  return new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
}

export function bytes(value: number): string {
  if (value >= 1024 * 1024) return `${(value / 1024 / 1024).toLocaleString(LOCALE, { maximumFractionDigits: 1 })} MB`;
  if (value >= 1024) return `${Math.round(value / 1024).toLocaleString(LOCALE)} KB`;
  return `${value} B`;
}
