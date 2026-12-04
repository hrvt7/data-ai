/** Display formatting only (Hungarian locale). No business logic here. */
const LOCALE = "hu-HU";

// Group every number of four or more digits (hu-HU leaves 4-digit numbers ungrouped),
// and print a true minus sign, so columns of figures read the same.
const G = { useGrouping: "always" } as const;
const eurFull = new Intl.NumberFormat(LOCALE, { ...G, maximumFractionDigits: 0 });
const eurCents = new Intl.NumberFormat(LOCALE, { ...G, minimumFractionDigits: 2, maximumFractionDigits: 2 });
const intFmt = new Intl.NumberFormat(LOCALE, { ...G, maximumFractionDigits: 0 });
const pctFmt = new Intl.NumberFormat(LOCALE, { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
const minus = (s: string) => s.replace(/^-/, "\u2212");

/** 42 056 369 € */
export function eur(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return `${minus(eurFull.format(value))} €`;
}

/** 2,48 € */
export function eurPrecise(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return `${minus(eurCents.format(value))} €`;
}

/** 42,1 M € / 856 E € / 6 624 € (small amounts stay exact to the euro) */
export function eurCompact(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  const abs = Math.abs(value);
  const fmt = (v: number, digits: number) =>
    minus(new Intl.NumberFormat(LOCALE, { ...G, minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v));
  if (abs >= 1_000_000) return `${fmt(value / 1_000_000, abs >= 10_000_000 ? 1 : 2)} M €`;
  if (abs >= 100_000) return `${fmt(value / 1_000, 0)} E €`;
  return `${fmt(value, 0)} €`;
}

/** One unit for a whole column: −0,85 M € (two decimals). */
export function eurMillions2(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return `${minus(new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value / 1_000_000))} M €`;
}

/** Axis ticks on one unit: 0,6 M € / 1,8 M € (never mixes E € and M €). */
export function eurMillions(value: number): string {
  return `${minus(new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(value / 1_000_000))} M €`;
}

export function integer(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return minus(intFmt.format(value));
}

/** 0.2463 → 24,6% */
export function percent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return minus(pctFmt.format(value));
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
