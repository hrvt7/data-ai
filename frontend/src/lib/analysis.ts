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
    question: "Megérte-e az akció a pluszvolumen és az árengedmény után?",
    description: "Akciónkénti pluszvolumen, árengedmény-költség és többletfedezet, összesítve mechanika, mélység és vevő szerint.",
    status: "available",
    engine: "cri.metrics.promo.promo_evaluation",
    method: [
      "Alapvonal: ugyanannak a vevőnek ugyanazon termékből a ±28 napon belüli nem akciós rendelései (átlagos mennyiség, nettó egységár).",
      "Uplift = akciós mennyiség / alapvonal-mennyiség; ráfordítás = akciós mennyiség × (alapár − akciós ár) + akcióhoz kötött díj (display).",
      "Többletfedezet = az akciós hét fedezete (díjjal csökkentve) − az alapvonal fedezete, az akció napján érvényes önköltséggel.",
      "Megtérült, ha a többletfedezet pozitív. Alapvonal nélküli akció „nem értékelhető”, becslés nélkül.",
      "Nem számol még: akció utáni visszaesés (előrevásárlás) és más termékek kannibalizációja.",
    ],
    requires: ["fact_promo", "fact_sell_in (promo_id)", "fact_cogs", "fact_off_invoice (display díj, opcionális)"],
  },
  {
    id: "revenue-leakage",
    title: "Bevételszivárgás",
    question: "Hol vész el bevétel szabálytalanul: késve vagy egyáltalán nem átvezetett áremelés, és mennyi a levonás vevőnként?",
    description: "Késve átvezetett áremelés felderítése a számlákból, és a listaártól a nettó-nettóig tartó levonások vevőnként.",
    status: "available",
    engine: "cri.metrics.leakage.late_pass_through",
    method: [
      "Áremelés: a dim_price_list új, magasabb ára egy terméknél, az érvényesség kezdőnapjával.",
      "Régi ár: a vevő utolsó nem akciós számlaára az emelés előtt; első új árú számla: az első magasabb ár az emelés napjától.",
      "Kiesés = Σ (a vevő saját új ára − számlázott ár) × mennyiség a közbeeső, még régi áras nem akciós sorokon, EUR-ra váltva a sor havi árfolyamával.",
      "Ha a vevő az adat végéig sem kapta meg az új árat: „nem átvezetve”, kiesésösszeg nélkül (az új ár ismeretlen, nem becsüljük).",
      "Akciós sorok és jóváírások kimaradnak. A levonások táblája az árlépcsőből jön.",
    ],
    requires: ["dim_price_list (legalább két árperiódus)", "fact_sell_in"],
  },
];

export function moduleById(id: string): AnalysisModule | undefined {
  return MODULES.find((m) => m.id === id);
}
