# ADR 0021 – Súlyossági szintek és karantén a minőségi hibákra

- **Állapot:** Elfogadva (Ádám, 2026-12-04: „jóváhagyom”); a szabályonkénti besorolást, az 5%-os küszöböt és a `DUP_FULL` kezelését Fruzsina szakmailag átnézi. Felváltja az ADR 0011 „ideiglenes feldolgozási szabályát”.
- **Dátum:** 2026-12-04
- **Döntéshozók:** Ádám, Fruzsina (jóváhagyás, a szabályonkénti besorolás szakmai átnézése), Claude Code (javaslat)

## Kontextus

Az ADR 0011 ideiglenes szabálya szerint ha egy feltöltésben **bármilyen** minőségi hiba van, az adat nem kerül a `core`-ba, és elemzés sem fut rajta. Az ADR 0011 maga is kimondja: „egyetlen hibás sor is megállítja az elemzést, amíg a javítási szabályokról nincs döntés.”

Valódi ERP-exportban mindig van hiba: egy-két SKU-nál hiányzó önköltség, hivatkozás nélküli jóváírás, duplán exportált sor. A szabály mellett az első ügyfélnél nem készülne riport (audit, `docs/audit-2026-12-04.md`, K2).

Kötöttségek:

- CLAUDE.md 4.6: adatot nem pótolunk csendben; hiányzó adatnál hibát dobunk vagy egyértelműen jelölünk.
- CLAUDE.md 8: ami a `core`-ba kerül, azt dokumentált, naplózott szabály dönti el; a `raw` réteg érintetlen marad.
- A minőségi szabályok ma nem különböztetik meg, hogy a hiba egy sort érint vagy a teljes állományt (pl. egy átfedő árlista-időszak minden érintett számlasor listaárát kétértelművé teszi).

## Döntés

**1. Három súlyossági szint** minden szabályhoz és táblához (`Rule.severity`):

| Szint | Mi történik | Mikor |
| --- | --- | --- |
| **blokkoló** | a feltöltés `quality_failed`, nincs `core`, nincs elemzés (mint ma) | a hiba sok sort tesz kétértelművé, vagy a teljes állomány megbízhatatlan |
| **karantén** | a hibás sor nem kerül a `core`-ba; a kizárás a `core.load_log` táblába kerül (tábla, forrásfájl, forrássor, szabály, érték); az elemzés a többi soron fut | a hiba egy sorra korlátozódik |
| **figyelmeztetés** | a sor bekerül, a hibalista és a riport jelzi | a sor értéke használható, de gyanús (ma ilyen szabály nincs; a későbbi hihetőségi ellenőrzéseké) |

**2. Javasolt besorolás** (Fruzsina szakmai átnézésére):

| Hiba | Javasolt szint | Indoklás |
| --- | --- | --- |
| Bármilyen hiba a törzs- és referenciatáblákban: `dim_product`, `dim_customer`, `dim_price_list`, `dim_fx_rate`, `fact_cogs` (pl. `PERIOD_OVERLAP`, `DUP_KEY`, `FX_EUR_NOT_ONE`, `FX_MONTH`, formátumhiba) | blokkoló | egy törzsadathiba sok számlasort érint; kizárása rejtetten torzítana |
| Számlasor, akció, számlán kívüli tétel, sell-out soron: formátumhiba, `REQUIRED`, `ENUM`, `FK` | karantén | egy sor nem értelmezhető, a többi igen |
| `SI_NO_LIST_PRICE`, `SI_NO_FX_RATE`, `SI_NO_COGS` | karantén | a sor nem értékelhető, de nem pótoljuk |
| `SI_GROSS`, `SI_NET`, `SI_DISCOUNT`, pénznem-eltérés | karantén | az összeg nem megbízható |
| Jóváírási hibák (`SI_CREDIT_*`, `SI_INVOICE_WITH_REFERENCE`, `SI_INVOICE_NOT_POSITIVE`) | karantén | CLAUDE.md 10: a szabályos jóváírás nem hiba, a hibás negatív mennyiség igen |
| `DUP_KEY` ténytáblában | karantén, **mindkét** sor | nem tudjuk, melyik a helyes; nem választunk |
| `DUP_FULL` ténytáblában | karantén, **minden** példány | Fruzsina döntése, hogy elfogadható-e „egy példány marad” szabály (alternatíva lent) |

**3. Láncolt kizárás:** ha egy számlasor karanténba kerül, a rá hivatkozó jóváírások is (különben a jóváírás árva maradna a `core`-ban). Ugyanez az akcióra hivatkozó számlasorokra nem vonatkozik: az akció hiánya esetén a sor akció nélküli sorként nem kerülhet be, ezért ezek is karanténba kerülnek.

**4. Lefedettségi küszöb:** ha a karanténba kerülő számlasorok nettó árbevétele meghaladja a teljes (eredeti pénznemről EUR-ra a `dim_fx_rate` szerint átváltott) nettó árbevétel **5%-át** (`MAX_QUARANTINE_SHARE`, konstans a kódban), a feltöltés blokkoló hibával áll meg. A küszöb értéke Fruzsina döntése. Ha a sor összege nem értelmezhető, a küszöb a sorszám arányával számol.

**5. Átláthatóság:** a feltöltés állapota `ready_with_exclusions`; a felület, a hibalista és a riport (fedőlap és módszertan) kiírja a lefedettséget: hány sor és a nettó árbevétel hány százaléka került elemzésbe, szabályonként a kizárt sorok számával. A lefedettséget kód számolja (CLAUDE.md 4.1).

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Marad az ADR 0011 szabálya (minden hiba blokkol) | Valódi adaton nem készül riport; az ügyféltől minden hiba javítását kérni hetekkel csúsztatja a 3 hetes diagnózist. |
| Automatikus javítás (pl. hiányzó COGS a legközelebbi időszakból) | Ütközik a CLAUDE.md 4.6 pontjával: kitalált adat. |
| `DUP_FULL` esetén egy példány marad | Szakmailag valószínűleg helyes (exportduplikáció), és a `phase-1-plan.md` P1-02 is ezt javasolta; de előfordulhat két valóban azonos szállítás. Fruzsina dönt; ha elfogadja, ez az egyetlen „javító” szabály, naplózva. |
| A hibás sor bekerül, csak jelöljük | A riport számai a hibás összeggel számolnának; az ellenőrizhetőség elvész. |

## Következmények

- Pozitív: valódi adaton is készül riport; minden kizárás visszakövethető a forrássorig; a riport őszintén megmondja, mekkora részen alapul.
- Negatív / kockázat: a karantén torzíthat, ha a kizárt sorok nem véletlenszerűek (pl. egy vevő minden sora). Ezért a lefedettséget vevőnként is ki kell mutatni, és a küszöb mellett vevőnkénti figyelmeztetés kell, ha egy vevő nettó árbevételének 10%-a fölött kizárás van.
- Mit kell ezért másképp csinálni: `cri.quality.rules.Rule` új `severity` mezővel; `core.load_log` tábla; a pipeline új állapottal; tesztek: a piszkos szimulátoradatból a kizárt sorok pontosan a `defects.json` karanténos hibái, a tiszta adat `core` rétege bájtra változatlan, blokkoló hiba továbbra is megállít. Megvalósítás: `docs/phase-2-plan.md` P2-03.

## Megvalósítási megjegyzések (P2-03, 2026-12-04)

Az ADR szövegétől eltérő vagy azt pontosító megoldások. Ádám jóváhagyta (2026-12-04: „jóváhagyom”); a szakmai pontokat Fruzsina a besorolással együtt nézi át:

- **Nincs új `ready_with_exclusions` állapot.** A feltöltés állapota `ready`; a karantén az üzenetben („N sor karanténban (lefedettség X)”), a `quality.json` `coverage` kulcsában, a minőségi oldalon és a riportban látszik. Indok: az új állapot a felület kb. 12 pontját érintette volna funkciófagyasztás alatt.
- **A mező neve `handling`, nem `severity`,** mert a `severity` már a hibakategória súlyát jelöli (`high` / `medium`). A szint a `cri.quality.quarantine.handling_of(tábla, szabály)` függvényből jön, nem a `Rule` osztályból: ma a tábla dönt (törzs/referencia → blokkoló, tételsor → karantén); figyelmeztetési szabály még nincs (`WARNING_RULES` üres).
- **A `map_retailer_sku` is blokkoló**, mert referenciatábla (a sell-out hozzárendelése).
- **Olvashatatlan összeg:** a küszöbnél az érték és a sorszám szerinti kizárási arány közül a nagyobb számít (az ismeretlen értékű sor nem tűnhet kisebbnek, mint a sorok aránya).
- **Láncolt kizárás** a 3. pont szerint mindkét irányban: jóváírás → eredeti számlasor, számlasor → akció; a láncolt sor szabálya `REF_QUARANTINED`.
- A ReportLab-alapú részletes melléklet még nem írja ki a lefedettséget (a prémium riport és a Pulse igen).
