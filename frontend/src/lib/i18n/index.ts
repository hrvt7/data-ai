import { hu, type Messages } from "./hu";

export type Locale = "hu" | "de";

const dictionaries: Partial<Record<Locale, Messages>> = { hu };

/** Interface texts for a locale; German falls back to Hungarian until `de.ts` exists. */
export function messages(locale: Locale = "hu"): Messages {
  return dictionaries[locale] ?? hu;
}

export const t = messages("hu");

export function categoryLabel(id: string): string {
  return t.categories[id] ?? id;
}
