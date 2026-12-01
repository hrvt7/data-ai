export type ModuleStatus = "available" | "partial" | "not_connected";

export interface AnalysisModule {
  id: string;
  title: string;
  question: string;
  description: string;
  status: ModuleStatus;
  engine: string;
  method: string[];
  requires: string[];
}

export const MODULES: AnalysisModule[] = [
  {
    id: "price-waterfall",
    title: "Árlépcső",
    question: "Mennyi marad a listaáras árbevételből a fedezetig, és melyik lépcsőn veszítjük a legtöbbet?",
    description: "Listaár → bruttó számlázott → nettó → nettó-nettó → fedezet, vevő × SKU × hónap szinten.",
    status: "available",
    engine: "cri.metrics.waterfall.price_waterfall",
    method: [
      "Listaáras árbevétel: a számlázás napján érvényes listaár × mennyiség.",
      "Áreltérés: listaáras árbevétel − bruttó számlázott árbevétel (akció és tartós eltérés).",
      "Számlán kívüli feltételek: a megállapodás összege a számlasorokra arányosan, centre pontosan felosztva.",
      "Fedezet: nettó-nettó árbevétel − önköltség (COGS).",
    ],
    requires: ["fact_sell_in", "dim_price_list", "fact_cogs", "fact_off_invoice (opcionális)"],
  },
  {
    id: "customer-profitability",
    title: "Vevői profitabilitás",
    question: "Melyik vevő hoz valóban pénzt a kedvezmények és a feltételek után?",
    description: "Árlépcső és fedezeti hányad vevőnként; veszteséges vevők kiemelése.",
    status: "available",
    engine: "cri.metrics.waterfall.customer_profitability",
    method: [
      "Az árlépcső mértékeinek összege vevőnként.",
      "Kedvezményráta = (áreltérés + számlán szereplő kedvezmény) / listaáras árbevétel.",
      "Fedezeti hányad = fedezet / nettó árbevétel.",
    ],
    requires: ["Árlépcső"],
  },
  {
    id: "sku-profitability",
    title: "SKU-profitabilitás",
    question: "Mely termékek viszik a fedezetet, és melyek élnek csak a volumenből?",
    description: "Ugyanaz a motorszámítás termék (SKU) szinten.",
    status: "available",
    engine: "cri.metrics.waterfall.customer_profitability(by=sku_id)",
    method: ["Az árlépcső mértékeinek összege termékenként, ugyanazokkal a hányados-definíciókkal."],
    requires: ["Árlépcső"],
  },
  {
    id: "pvm",
    title: "Ár–volumen–mix (PVM)",
    question: "Az árbevétel változásából mennyi az áremelés, a volumen és a termékmix hatása?",
    description: "A nettó árbevétel változásának felbontása két időszak között, vevő × termék szinten.",
    status: "available",
    engine: "cri.metrics.pvm.pvm",
    method: [
      "Tétel = vevő × termék. Egységár = nettó árbevétel / mennyiség, időszakonként.",
      "Árhatás = Σ új mennyiség × (új ár − régi ár) a mindkét időszakban értékesített tételeken.",
      "Volumenhatás = a teljes mennyiség változása × a régi átlagár; mixhatás = az összetétel eltolódása a régi árakon.",
      "Új és megszűnt tételek külön sorban; a nulla vagy negatív mennyiségű (csak visszárus) tételek „nem bontható” sorban.",
      "A komponensek összege centre pontosan a teljes változás (a kerekítési különbség a legnagyobb tételé).",
    ],
    requires: ["Árlépcső", "két nem átfedő időszak"],
  },
  {
    id: "promotion-evaluation",
    title: "Akcióértékelés",
    question: "Megérte-e az akció a pluszvolumen és a kannibalizáció után?",
    description: "Akciós uplift, előre- és utóhatás, fedezeti eredmény akciónként.",
    status: "not_connected",
    engine: "Még nincs implementálva a Python-motorban (Metric Library, Phase 1).",
    method: [
      "Tervezett: alapvonal az akció előtti hetekből, uplift statisztikailag indokolt tűréssel.",
      "A szimulátor akciós igazságai (truths.json) szolgálnak majd ellenőrzésül.",
    ],
    requires: ["fact_promo", "fact_sell_out", "Árlépcső"],
  },
  {
    id: "revenue-leakage",
    title: "Bevételszivárgás",
    question: "Hol vész el bevétel szabálytalanul: késve átvezetett áremelés, megállapodáson túli kedvezmény?",
    description: "A szivárgási lépcsők a motorból; automatikus szivárgásfelderítés még nincs.",
    status: "partial",
    engine: "Lépcsők: cri.metrics.waterfall · felderítő algoritmus: még nincs",
    method: [
      "Elérhető: a listaártól a nettó-nettóig tartó levonások vevőnként (motor).",
      "Elérhető: a szimulátorba beoltott, ismert szivárgások (truths.json) — ellenőrzési célra, nem felderítés.",
      "Tervezett: szabályalapú felderítés (pl. áremelés átvezetésének késése vevőnként).",
    ],
    requires: ["Árlépcső", "dim_price_list érvényességi időszakai"],
  },
];

export function moduleById(id: string): AnalysisModule | undefined {
  return MODULES.find((m) => m.id === id);
}
