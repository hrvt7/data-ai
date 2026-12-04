# Phase 1 – CRI webalkalmazás: audit és architektúraterv

> **Lezárva (2026-12-04):** a W01–W19 kész. A folytatás: [`phase-2-plan.md`](phase-2-plan.md).

> Állapot: **jóváhagyva** (Ádám, 2026-12-01): ADR 0010 és 0011 elfogadva; első elemzések: Price Waterfall és Customer Profitability vevő × hónap szinten; első körben a CRI-sablon a támogatott feltöltési formátum.
> A `CLAUDE.md` frissítése (webes felület és API engedélyezése) Ádám feladata.
> A `docs/phase-1-plan.md` korábbi tervezetét ez a terv váltja fel. Az ott leírt motorfeladatok (ingest, betöltés, `run_id`, árlépcső) beépülnek az alábbi sorrendbe.

## 1. Audit – mi van a repóban

| Terület | Mi működik | Hogyan hívható |
| --- | --- | --- |
| Adatbázis | DuckDB, projektenként egy fájl; `raw` séma (szöveg és forrásmezők), `core` séma (kulcsok, CHECK, DECIMAL) | `cri.db.create_database`, `cri.db.connect(read_only=…)` |
| Adatminőség | 31 szabály Panderával; találat táblára, forrássorra, szabályra, oszlopra és értékre bontva; magyar Markdown-jelentés | `cri.schema.contracts.validate_frames / validate_database` → `QualityReport` |
| Betöltés | szövegből a `raw` rétegbe, forrásmezőkkel; típuskonverzió a `core` rétegbe; a számlasorok és a számlán kívüli tételek dúsítása (listaár, EUR, árfolyam) | jelenleg a szimulátor `write_run` függvényében él, nem önálló |
| Szimulátor | Alpenkorn Foods: 22 ezer számlasor, akciók, feltételek, sell-out; `truths.json` (35 állítás); piszkos másolat `defects.json`-nel | `cri.simulator.run.simulate`, `cri generate` |
| Tesztadat | aranyadat (12 számlasor, kézzel számolt várt eredményekkel), piszkos Excel-export, szimulátor seed 42 (tiszta és piszkos) | `data/golden/`, `cri generate --with-defects` |
| Learning Mode | leckeellenőrző, három lecke, notebookok | `cri learn …` |
| Power BI | export Parquetben és CSV-ben, kontrollösszegek | `cri powerbi-export` |
| Tesztek | 448 teszt (unit, golden, property, simulator, lessons), CI | `uv run pytest` |

### Kritikus problémák (döntés kell, mielőtt építek)

1. **Szabályütközés.** A `CLAUDE.md` 2. és 5. pontja tiltja a webes felületet, a FastAPI-t és a webframeworköket, ha nincs rá kérés. Az új függőségekhez ADR és Ádám jóváhagyása kell. A kérés most megvan, de a `CLAUDE.md` szövegét neked kell átírnod (én nem módosíthatom), az ADR 0010–0011-et pedig jóvá kell hagynod. Amíg ez nincs meg, nem telepítek Node- és webes Python-csomagokat.
2. **Nincs még egyetlen elkészült üzleti elemzés sem.** A Metric Library üres: nincs árlépcső, PVM, profitabilitás. A kérés szerint csak elkészült és tesztelt elemzés lehet futtatható, így az Analysis oldalon most semmi sem futna. Javaslat: elsőként a **Price Waterfall** és a **Customer Profitability** készüljön el vevő × hónap szinten, Pythonban. Ezek ellenőrizhetők az aranyadat kézzel számolt `customer_month_summary.csv` fájljával, amelyben pontosan ezek a lépcsők szerepelnek. Fruzsina aláírása azonban még hiányzik róla. Az SKU-profitabilitás a számlán kívüli tételek SKU-ra bontását igényli, a PVM és a promóciós elemzés pedig külön modellt; ezek „fejlesztés alatt” jelölést kapnak.
3. **Nincs általános ügyfélfájl-beolvasás.** Ma csak a saját sablonunk tölthető be: táblánként egy CSV a mi oszlopneveinkkel, vagy egy Excel-munkafüzet táblánkénti munkalapokkal. Egy valódi ERP-export oszlopait meg kell feleltetni a mi mezőinknek. Első körben a sablon a támogatott formátum, letölthető mintával; az oszlop-megfeleltetés a következő kör.
4. **Nincs döntés arról, mi kerül hibás adatból a `core`-ba.** Ideiglenes szabály (ADR 0011): ha egy feltöltésben van minőségi hiba, az csak a nyers rétegbe és a hibalistába kerül, a `core`-ba nem, és elemzés sem fut rajta. Semmi nem törlődik. Ha nincs hiba, betöltődik a `core`-ba. A részletes javítási szabályokat (például „teljes duplikációból egy sor marad”) Fruzsinával kell eldönteni.
5. **DuckDB és párhuzamosság.** Egy DuckDB-fájlba egyszerre csak egy folyamat írhat. Ezért ügyfelenként külön adatbázisfájl lesz (ez az ADR 0001-gyel is összhangban van), ügyfelenként egyszerre egy feldolgozási feladat fut, az API pedig csak olvasva nyitja meg az adatbázist.

## 2. Architektúra

```
böngésző
   │
   ▼
Next.js (web/)  – React, TypeScript, Tailwind; szerveroldali komponensek,
   │              a /api/* hívásokat a saját szervere továbbítja (nincs CORS)
   │ HTTP/JSON (localhost)
   ▼
FastAPI (src/cri/api/) – vékony réteg, üzleti logika nélkül:
   │   ügyfelek, feltöltések, feldolgozási feladatok és napló, minőség, elemzések, riportok
   ▼
cri motor (meglévő Python) – beolvasás → raw → Pandera-ellenőrzés → core → metrics (gold, run_id)
   │
   ├─ workspace/catalog.duckdb              ügyfelek, feltöltések, feladatok, napló (metaadat)
   └─ workspace/clients/<ügyfél>/
        └─ uploads/<feltöltés>/
             ├─ <eredeti fájlok>             változatlanul
             ├─ cri.duckdb                  raw, core, gold – ebből a feltöltésből
             └─ quality.md, manifest.json   hibalista, futási adatok
```

**Miért FastAPI, és nem a `cri` parancs meghívása?** A FastAPI-ból géppel ellenőrzött JSON-szerződés (OpenAPI) lesz, amelyből a TypeScript-típusok generálhatók. A háttérfeladatok állapota követhető, a tesztelés egyszerű (`TestClient`), és nem kell konzolkimenetet értelmezni. A réteg vékony: minden számítás a meglévő Python-motorban marad, a TypeScript nem számol.

**Új függőségek (ADR 0010):**
- Python, új `api` csoportban: `fastapi`, `uvicorn`, `python-multipart`; tesztekhez `httpx`.
- Node, a `web/` mappában: `next`, `react`, `react-dom`, `typescript`, `tailwindcss`; diagramokhoz `recharts`, táblázatokhoz `@tanstack/react-table`; tesztekhez `vitest`, `@testing-library/react`, `playwright`.

A `workspace/` nincs gitben.

## 3. Fejlesztési sorrend

Minden szakasz külön ág és külön pull request, tesztekkel, zöld CI-jal és rövid jelentéssel.

| # | Szakasz | Tartalom | Ellenőrzés |
| --- | --- | --- | --- |
| W01 | Audit és architektúra | ez a dokumentum, ADR 0010–0011 | jóváhagyás |
| W02 | Motor: munkaterület és betöltés | a `write_run` betöltőrészének kiemelése önálló modulba (a szimulátor is ezt használja, bájtra azonos kimenettel); sablon szerinti CSV/Excel beolvasása; katalógus (ügyfél, feltöltés, feladat, napló); ideiglenes `core`-szabály | pytest: aranyadat, piszkos export, Alpenkorn tiszta és piszkos |
| W03 | Motor: első elemzések | `gold_price_waterfall` és `gold_customer_profitability` vevő × hónap szinten, `run_id`-val | egyezik az aranyadat kézi eredményével; Hypothesis: lépcsők összege = teljes változás; szimulátor: Retailer D negatív fedezete visszajön |
| W04 | FastAPI | végpontok; feldolgozás háttérfeladatként, állapottal és naplóval; érthető magyar hibák | `TestClient`: valódi feltöltés, hibás fájl, Alpenkorn-adat |
| W05 | Webprojekt és design-rendszer | Next.js, tokenek (szín, betű, térköz), alapelrendezés, navigáció | lint, típusellenőrzés, vizuális ellenőrzés képernyőképpel |
| W06 | Overview és Clients | valódi adat a katalógusból | komponens- és integrációs teszt |
| W07 | Data Upload | feltöltés, feldolgozás indítása, állapot, napló | E2E: Alpenkorn-fájlok feltöltése böngészőből |
| W08 | Data Quality | sorszámok, hibák szabály szerint, hibás sorok okkal; semmit nem töröl | E2E: a piszkos adat 39 várt jelzése megjelenik |
| W09 | Analysis | Price Waterfall-diagram, Customer Profitability-táblázat; a többi modul „fejlesztés alatt” | a diagram számai egyeznek a gold táblával (API-teszt és E2E) |
| W10 | Reports, tesztelés, dokumentáció | futások listája, előnézet; reszponzív ellenőrzés (asztali, tablet, mobil); README | teljes tesztkör, Phase 0 tesztek zölden |

### Állapot és folytatás (2026-12-01)

A W01–W10 lényegében kész: motor-munkaterület és pipeline (W02), árlépcső és profitabilitás (W03), Python-API (W04), webes felület demó és motor módban (W05–W10, PR #11 és #12). A W04 eltérése: a feldolgozás most szinkron fut (a helyi, egyfelhasználós működéshez elég); háttérfeladat akkor kell, ha a fájlok mérete indokolja.

| # | Feladat | Tartalom |
| --- | --- | --- |
| W11 | PVM a motorban (**kész**) | ár–volumen–mix felbontás két időszak között, Hypothesis: komponensek összege = teljes változás; API-végpont és elemzési modul |
| W12 | Akcióértékelés (**kész**) | alapvonal, uplift indokolt tűréssel, fedezeti eredmény akciónként; ellenőrzés a `truths.json` akciós igazságaival |
| W13 | Szivárgásfelderítés (**kész**) | késve átvezetett áremelés vevőnként; ellenőrzés a szimulátor ismert szivárgásaival |
| W14 | Ügyfélformátum (**kész**) | oszlop-hozzárendelés, dátum- és számformátum, kódfordítás, ügyfelenként mentve (ADR 0013) |
| W15 | Net Revenue Check PDF-riport (**kész**) | német és magyar PDF a motor számaiból (árlépcső, vevői profitabilitás, PVM, akciók, áremelés-átvezetés, módszertan), tervezet-jelzés jóváhagyásig; `cri report` és API-végpont (ADR 0014) |
| W16 | Lehetőség-becslés (**kész**) | számlán kívüli többlet csatornatársakhoz, veszteséges akciótípusok, késve átvezetett áremelés, évesítve (ADR 0015) |
| W17 | Prémium fekvő PDF (**kész**) | HTML-ből Chromiummal, akciócímekkel, RGM-ábrákkal, akciótervvel, vevői adatlappal (ADR 0016) |
| W18 | AI-értelmezés (**kész**) | Claude-szöveg a motor eredményeiből, számellenőrzéssel, Fruzsina jóváhagyásával (ADR 0017) |
| W19 | Commercial Pulse (**kész**) | havi riport: a hónap az előző év azonos hónapjához, árbevétel-híd, vevők, akciók, figyelendő pontok (ADR 0018) |
| T13 | Power BI-próba (a Phase 0-ból áthozva) | Windowson, `docs/spikes/powerbi-parquet.md` szerint |

## 4. Design-irány

Pénzügyi elemzőeszköz, nem admin-sablon:

- **Visszafogott, sűrű információ.** Nagy számok helyett jól olvasható táblázatok, tabulált számjegyek, finom vonalak; kártyák csak ott, ahol tényleg különálló egységet jelölnek.
- **Kis lekerekítés, kevés szín.** Semleges alap és egyetlen hangsúlyszín. A pirosat és a zöldet csak jelentéssel használjuk: hiba, illetve pozitív vagy negatív eltérés.
- **Mozgás csak állapotjelzésre** (például feldolgozás folyamatban). A tipográfia egyedi, nem alapértelmezett rendszerbetű.

A konkrét irányt a W05-ben a meglévő design-skillek (inspirációs könyvtár, design-tudásbázis) alapján választom ki, és képernyőképpel mutatom meg, mielőtt a többi oldal épülne. Pinterest-referenciák esetén azok elsőbbséget kapnak.

## 5. Határok

Nincs ügyfélportál, előfizetés, Supabase, hitelesítés (helyi, egyfelhasználós működés), AI-hívás a kódban, és nincs más iparági modul. A Phase 0 számítási logikája nem változik. A betöltőrész kiemelése áthelyezés, nem újraírás: a szimulátor kimenetének bájtra azonosnak kell maradnia, ezt teszt ellenőrzi.
