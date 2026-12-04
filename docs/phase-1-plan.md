# Phase 1 – feladatlista (tervezet)

> **Lezárva (2026-12-04):** a P1-03 (`run_id`) a Phase 2 P2-10, az aranyadat-elvárások a P2-04 feladatában élnek tovább: [`phase-2-plan.md`](phase-2-plan.md).

> Állapot: **felváltva** a [`phase-1-web-architecture.md`](phase-1-web-architecture.md) tervvel (2026-12-01): a motorfeladatok (ingest, betöltés, `run_id`, árlépcső) annak W02–W03 szakaszába kerültek. Ez a dokumentum a feladatok részletes leírásaként marad meg.
> Előfeltétel: a Phase 0 nyitott pontjai lezárva (lásd `docs/phase-0-review.md`), különösen a T13 Power BI-próba eredménye.

## Cél

Az első valódi ügyfélmunka technikai alapja: egy ügyfél ERP-exportja dokumentált szabályokkal a validált rétegbe kerül, és ebből készül el az első Metric Library-elem, az **árlépcső** (*price waterfall*). Ez a Net Revenue Check gerince: megmutatja, hol szivárog el a pénz a listaártól a fedezetig.

**Árlépcső (vevő × SKU × hónap, EUR):**

```
listaáras árbevétel           = Σ list_price_eur × quantity_units
− listaártól való eltérés     = Σ (list_price_eur − invoice_unit_price_eur) × quantity_units
                                 (akció, egyedi vevői ár, késve átvezetett áremelés, árfolyam)
= bruttó számlázott árbevétel = Σ gross_amount_eur
− számlán szereplő kedvezmény = Σ on_invoice_discount_eur
= nettó számlázott árbevétel  = Σ net_invoice_amount_eur
− számlán kívüli feltételek   = fact_off_invoice, felosztva (allocation_basis szerint)
= nettó-nettó árbevétel
− önköltség (COGS)            = Σ cogs_per_unit_eur × quantity_units
= fedezet
```

Minden lépcső összege pontosan a teljes változás. Ez Hypothesis-teszt, és a CLAUDE.md 6. pontjában szereplő invariáns.

## Szabályok

Ugyanazok, mint a Phase 0-ban: egyszerre egy feladat, sorrendben; teszt nélkül nincs merge; minden új függőség vagy architekturális változás új ADR-rel; a várt eredményeket Fruzsina kézzel ellenőrzi.

## Állapot

| Feladat | Cím | Állapot |
| --- | --- | --- |
| P1-01 | Ingest: ügyfél-Excel/CSV → nyers réteg | – |
| P1-02 | Validált rétegbe töltés dokumentált szabályokkal | – |
| P1-03 | Számítási futások azonosítása (`run_id`) | – |
| P1-04 | Számlán kívüli feltételek felosztása | – |
| P1-05 | Árlépcső (Metric Library 1.) | – |
| P1-06 | Árlépcső átadása (Parquet / Power BI) | – |
| P1-07 | L04 lecke: táblák összekapcsolása (`JOIN`) | – |

---

## P1-01 – Ingest: ügyfél-Excel/CSV → nyers réteg

- **Mit:** `src/cri/ingest/`: Excel- és CSV-fájlok beolvasása szövegként, változtatás nélkül, forrásmezőkkel (`source_file`, `source_row`, `file_sha256`, `ingested_at`). Ügyfelenkénti oszlopmegfeleltetés egy YAML-fájlban (az ügyfél oszlopneve → a mi mezőnk). `cri ingest <ügyfél-mappa>`.
- **Miért:** most csak a szimulátor tölt be adatot; valódi ügyfélnél ez az első lépés.
- **Fájlok:** `src/cri/ingest/reader.py`, `mapping.py`, `tests/unit/test_ingest.py`, `docs/ingest.md`.
- **Teszt:** a `data/golden/erp_export_dirty.xlsx` és egy átnevezett oszlopú CSV pontosan a várt nyers sorokat adja; a cellaértékek nem változnak (szám, dátum, vezető nulla); ismeretlen oszlopnál érthető magyar hiba.
- **Kész:** a piszkos aranyexport betölthető a parancssorból, a T04 minőségellenőrzés ugyanazt a 2 duplikációt jelzi.

## P1-02 – Validált rétegbe töltés dokumentált szabályokkal

- **Mit:** `src/cri/load/`: `raw` → `core` betöltés. A szimulátor `output.py`-jában lévő dúsítás (listaár, EUR-értékek) ide költözik, és ezt használja a szimulátor is. Döntési szabályok a minőségi hibákra: teljes duplikáció → egy sor marad; azonos kulcs eltérő értékkel → a sor nem kerül be, és a betöltési naplóba kerül; hiányzó listaár, árfolyam vagy önköltség → hiba, csendes pótlás nincs (CLAUDE.md 4.6). Napló: `core.load_log` (melyik sor, melyik szabály, mi történt).
- **Miért:** CLAUDE.md 8. pont: „Ami a core-ba kerül, azt dokumentált, naplózott szabály dönti el.”
- **Fájlok:** `src/cri/load/core_loader.py`, `src/cri/schema/ddl/core/12_load_log.sql`, `tests/unit/test_core_loader.py`, ADR 0010 (betöltési szabályok).
- **Teszt:** a piszkos szimulátoradatból betöltve pontosan a `defects.json` szerinti sorok maradnak ki vagy kerülnek naplóba; a tiszta adat bájtra ugyanazt a core-t adja, mint a Phase 0 szimulátora.
- **Kész:** a szabályokat Fruzsina jóváhagyta (ADR 0010).

## P1-03 – Számítási futások azonosítása (`run_id`)

- **Mit:** `gold_run` tábla és segédfüggvény: minden számítási futás kap egy `run_id`-t (bemeneti fájlok SHA-256-ja, kódverzió és git-commit, időbélyeg, paraméterek). Minden `gold_*` sor hordozza.
- **Miért:** CLAUDE.md 4.5: minden szám visszakövethető a bemenetig.
- **Fájlok:** `src/cri/metrics/run.py`, `src/cri/schema/ddl/gold/01_gold_run.sql`, `tests/unit/test_run.py`.
- **Teszt:** azonos bemenet és kód esetén azonos tartalmi lenyomat; bármelyik bemeneti fájl változása új `run_id`-t ad.
- **Kész:** a `gold` séma létezik, és egy üres futás rögzíthető.

## P1-04 – Számlán kívüli feltételek felosztása

- **Mit:** a `fact_off_invoice` tételeinek felosztása vevő × SKU × hónap szintre az `allocation_basis` szerint (`net_invoice`: a nettó árbevétel arányában; `units`: a darabszám arányában; `sku_specific`: csak az adott SKU-ra), a tétel időszakán belül. Kerekítési maradék egy dokumentált helyre (a legnagyobb sorra) kerül, így a felosztott összeg centre egyezik az eredetivel.
- **Miért:** az árlépcső „nettó-nettó” lépcsője enélkül nem számolható SKU-szinten.
- **Fájlok:** `src/cri/metrics/allocation.py`, `tests/unit/test_allocation.py`, `tests/property/test_allocation_properties.py`, új várt eredmény az aranyadathoz (`data/golden/expected/off_invoice_allocation.csv`, Fruzsina kézzel ellenőrzi).
- **Teszt:** Hypothesis: a felosztott összegek összege = az eredeti összeg (centre); nincs felosztás az időszakon kívülre; aranyadat: a 300 EUR-s listázási díj teljes egészében az S02-re esik.
- **Kész:** a felosztási szabályt Fruzsina szakmailag elfogadta.

## P1-05 – Árlépcső (Metric Library 1.)

- **Mit:** `gold_price_waterfall` vevő × SKU × hónap szinten, EUR-ban, a fenti lépcsőkkel, `run_id`-val. A listaártól való eltérés okok szerint bontva, ahol az adat megmondja: akció (`promo_id`), árfolyam (nem EUR-os számla), egyéb (egyedi ár, késve átvezetett emelés). Kerekítés csak a végeredménynél (CLAUDE.md 4.3).
- **Miért:** ez a Net Revenue Check első, ügyfélnek bemutatható eredménye.
- **Fájlok:** `src/cri/metrics/price_waterfall.py`, `sql/price_waterfall.sql`, `tests/golden/test_price_waterfall.py`, `tests/property/test_price_waterfall_properties.py`, `tests/simulator/test_price_waterfall_truths.py`, `data/golden/expected/price_waterfall.csv` (Fruzsina kézzel ellenőrzi).
- **Teszt:**
  - aranyadat: minden lépcső egyezik a kézzel számolt értékkel;
  - Hypothesis: a lépcsők összege = a listaáras árbevétel − fedezet;
  - szimulátor: az árlépcső visszaadja a `truths.json` állításait (a késve átvezetett áremelés vesztesége vevőnként; Retailer D negatív fedezete).
- **Kész:** Fruzsina a szimulált adaton végignézte, és szakmailag helyesnek találta.

## P1-06 – Árlépcső átadása (Parquet / Power BI)

- **Mit:** a `gold_price_waterfall` és a dimenziók átadása a T13 próba eredménye szerinti úton (Parquet vagy CSV a SharePointban, vagy ADLS), kontrollösszegekkel; egy egyoldalas Power BI-riport (vízesésdiagram vevőre és hónapra szűrve), a DAX-ban csak összegzés.
- **Miért:** a Commercial Pulse havi követés formája.
- **Fájlok:** `src/cri/export/`, `powerbi/price_waterfall/` (PBIP), `docs/powerbi.md`.
- **Teszt:** a riport számai egyeznek a kontrollösszegekkel (kézi ellenőrzés, eredménylappal); az export fájljaiból újraszámolt összegek centre egyeznek (automatikus).
- **Kész:** egy ütemezett frissítés sikeres a Power BI Service-ben.

## P1-07 – L04 lecke: táblák összekapcsolása (`JOIN`)

- **Mit:** az L01–L03 visszajelzése alapján javított sablonnal az L04: „Hol hiányzik az önköltség?” A számlasorokat a COGS-táblához kell kapcsolni a dátum szerint (`LEFT JOIN`, `IS NULL`). Adat: a szimulátor piszkos másolata (a COGS-rés).
- **Miért:** az árlépcső fedezeti lépcsőjéhez kell; és ez a következő új fogalom Fruzsinának.
- **Fájlok:** `learning/lessons/L04_hianyzo_onkoltseg/*`, a `learning/curriculum.yaml` frissítése.
- **Teszt:** mint az L01–L03-nál: a referenciamegoldás átmegy, a tipikus hibák a várt lépésnél buknak, a notebook lefut.
- **Kész:** Fruzsina segítség nélkül végigcsinálta.

## Ami szándékosan nem része a Phase 1-nek

PVM-híd, promóció-értékelés, PDF-riport, webes felület, Claude API a termékkódban. Ezek a Phase 2-ben jönnek, külön tervvel. A PDF-riporthoz új függőség kell, ezért ADR is.
