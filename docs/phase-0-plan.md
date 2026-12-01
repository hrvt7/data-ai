# Phase 0 – fejlesztési feladatlista

> Ez a repóban élő, munkára használt változat. A teljes indoklás, a technológiai ellenőrzés és az adatmodell ábrája a „Phase 0 – Fejlesztési alapok” tervdokumentumban van.
> Jóváhagyva: 2026-12-01, a négy kötelező pontosítással együtt (ADR 0007).

## Szabályok

- Szigorú sorrend; **egyszerre egy feladat**. A következő csak akkor indul, ha az előző „Kész” feltételei teljesültek, és Ádám jóváhagyta a folytatást.
- Kivétel: a T13 (Power BI-próba) Windows-gépen, a T07 után bármikor futhat.
- Minden feladat a `CLAUDE.md` „Definition of Done” pontjai szerint zárul.
- Egy feladat = egy ág (`tNN-rovid-nev`), és egy pull request a `main` ágra.

## Állapot

| Feladat | Cím | Állapot |
| --- | --- | --- |
| T01 | Repó és eszközlánc | Kész, a main ágon |
| T02 | CLAUDE.md és ADR-ek | Kész, a main ágon |
| T03 | Adatbázis-séma (DDL) | Kész, a main ágon |
| T04 | Adatszerződések Panderában | Kész, a main ágon |
| T05 | Aranyadatkészlet | Elkészült, CI zöld – Fruzsina kézi ellenőrzésére vár |
| T06 | Szimulátor: dimenziók | Kész, CI zöld – az ADR 0008 (numpy) Ádám jóváhagyására vár |
| T07 | Szimulátor: sell-in és keresleti modell | Kész, CI zöld |
| T08 | Szimulátor: akciók, off-invoice, sell-out, igazságok | Elkészült, CI zöld – Fruzsina szakmai átnézésére vár (paraméterek hihetősége) |
| T09 | Szimulátor: szándékos adathibák | Kész, CI zöld |
| T10 | Leckeellenőrző | Kész, CI zöld – az ADR 0009 (PyYAML) Ádám jóváhagyására vár |
| T11 | Notebook-generátor és L01 | Elkészült, CI zöld – Fruzsina végigjátszására vár |
| T12 | L02 és L03 | Elkészült, CI zöld – az L01 visszajelzése előtt, Ádám engedélyével; Fruzsina végigjátszására vár |
| T13 | Power BI–Parquet próba | Előkészítve (export, M-szkriptek, kontrollösszegek, útmutató) – a próbát Ádám vagy Fruzsina futtatja Windowson |
| T14 | Phase 0 lezárás | Kész (átnézés, README, Phase 1 terv); a Phase 0 a `docs/phase-0-review.md` nyitott pontjai után zárul |

---

## T01 – Repó és eszközlánc

- **Mit:** GitHub-repó, `pyproject.toml` három függőségi csoporttal, `uv.lock`, ruff, üres csomagstruktúra, GitHub Actions CI.
- **Miért:** reprodukálható környezet nélkül egyetlen szám sem visszakövethető.
- **Fájlok:** `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `.github/workflows/ci.yml`, `src/cri/`, `tests/unit/test_smoke.py`, `README.md`.
- **Teszt:** füstteszt (importálhatóság, a fő csomagok együttműködése); CI zöld.
- **Kész:** `uv sync`, `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` tiszta gépen hiba nélkül lefut; CI zöld.

## T02 – CLAUDE.md és ADR-ek

- **Mit:** a jóváhagyott `CLAUDE.md`; ADR 0001–0007 (DuckDB-mag, pandas 3, Parquet a Power BI-nak, nincs AI a számításban, uv, Markdown-leckék, adatkezelési alapszabályok); `docs/architecture.md`; ez a feladatlista.
- **Miért:** a Claude Code ezekből tudja, mit szabad és mit nem; a döntések visszakereshetők.
- **Fájlok:** `CLAUDE.md`, `docs/adr/*.md`, `docs/architecture.md`, `docs/phase-0-plan.md`, `tests/unit/test_docs.py`.
- **Teszt:** kézi átnézés (Ádám és Fruzsina); automatikus dokumentum-konzisztencia teszt (minden ADR szerepel az indexben, a hivatkozott fájlok léteznek).
- **Kész:** mindketten jóváhagyták, a fájlok a `main` ágon vannak.

## T03 – Adatbázis-séma (DDL)

- **Mit:** `raw` séma megkötések nélkül, forrásmezőkkel (`source_file`, `source_row`, `file_sha256`, `ingested_at`); `core` séma: `CREATE TABLE` a 11 táblára, elsődleges kulcsokkal, NOT NULL-okkal, CHECK-feltételekkel; `db.py`, ami üres adatbázist hoz létre.
- **Miért:** a séma a szerződés a szimulátor, a minőségellenőrző és később az ügyféladat között.
- **Fájlok:** `src/cri/schema/ddl/raw/*.sql`, `src/cri/schema/ddl/core/*.sql`, `src/cri/db.py`, `docs/data-model.md`, `tests/unit/test_db_schema.py`.
- **Teszt:** üres adatbázis létrehozása mindkét sémával; a `raw` réteg elfogad duplikált sort; a `core` réteg elutasít egy szándékosan rossz sort (pl. negatív listaár).
- **Kész:** minden tábla létrejön; a mezőszótár a `data-model.md`-ben teljes; a `fact_sell_in` tartalmazza: `document_type`, `reference_invoice_line_id`, `invoice_unit_price`.

## T04 – Adatszerződések Panderában

- **Mit:** táblánkénti DataFrameSchema; táblák közötti szabályok; magyar hibaüzenetek; hibalista Markdownban. Kötelezően (ADR 0007):
  - `gross_amount = invoice_unit_price × quantity_units` és `net_invoice_amount = gross_amount − on_invoice_discount` (0,005 tűréssel);
  - duplikáció felismerése: teljes duplikátum, illetve azonos üzleti kulcs eltérő értékkel;
  - pénznem: van-e érvényes árfolyam; eltérő pénznemek közvetlen összeadása hibát dob;
  - negatív mennyiség: szabályos jóváírás elfogadva, hibás negatív mennyiség jelezve;
  - idegen kulcsok, nem átfedő árlista- és COGS-időszakok.
- **Miért:** a DDL nem fog meg mindent, és az ügyféladatnál emberi nyelvű hibalista kell.
- **Fájlok:** `src/cri/schema/contracts.py`, `src/cri/quality/rules.py`, `src/cri/quality/report.py`, `src/cri/money.py`, `tests/unit/test_contracts.py`, `tests/unit/test_money.py`, `tests/property/test_contracts_properties.py`, `tests/samples.py`.
- **Teszt:** minden szabályhoz egy jó és egy hibás minta; külön teszt arra, hogy a szabályos jóváírás nem hiba.
- **Kész:** minden szabály tesztelve; a hibalista Markdownban olvasható.

## T05 – Aranyadatkészlet

- **Mit:** kézzel összeállított mini adatbázis (3 vevő – a CHF-es számlák külön vevőnél, hogy az EUR-os vevők számai keveredés nélkül ellenőrizhetők –, 3 SKU, 2 hónap, 1 áremelés, 1 akció, 1 off-invoice tétel, 1 szabályos jóváírás, 2 listaártól eltérő számlaár, 2 CHF-es számla két árfolyammal) és a várt eredmények CSV-ben.
- **Miért:** ez az egyetlen hely, ahol a várt szám nem kódból jön, ezért független ellenőrzés.
- **Fájlok:** `data/golden/*.csv`, `data/golden/expected/*.csv`, `data/golden/CALCULATIONS.md` (kézi számolás lépései).
- **Teszt:** átmegy a T04 szerződéseken; lefedi az előírt eseteket; egy független, a projekt kódját nem használó DuckDB-lekérdezés ugyanazokat a számokat adja (`tests/golden/test_golden_dataset.py`); a `CALCULATIONS.md` minden számát Fruzsina ellenőrzi.
- **Kész:** Fruzsina jóváhagyta (commit az ő nevével vagy jóváhagyás a PR-ben).

## T06 – Szimulátor: dimenziók

- **Mit:** naptár, 48 SKU, 8 vevő, árlista (áremeléssel a 60. héten), árfolyam (CHF), COGS; konfiguráció és seed egy fájlban.
- **Miért:** minden ténytábla ezekre hivatkozik.
- **Fájlok:** `src/cri/simulator/config.py`, `dims.py`, `tests/simulator/test_dims.py`.
- **Teszt:** átmegy a szerződéseken; azonos seed = azonos kimenet; Hypothesis: árlista-időszakok sosem fedik egymást.
- **Kész:** a szimulátor Parquet-fájlokat és DuckDB-t ír.

## T07 – Szimulátor: sell-in és keresleti modell

- **Mit:** heti keresletgenerálás: alapszint × szezon × árhatás (rugalmasság) × akciós hatás; ebből számlasorok. A számlaár szabályozottan eltér a listaártól (egyedi vevői árak, késve átvezetett áremelés).
- **Miért:** ez hordozza a beépített igazságok többségét.
- **Fájlok:** `src/cri/simulator/commercial.py`, `tests/simulator/test_sell_in.py`.
- **Teszt:** bruttó = mennyiség × számlázott egységár minden soron; a számlaár és a listaár eltérése a beállított szabály szerint alakul; akciós hetekben a várható érték a paraméter szerint emelkedik (statisztikai tűréssel, indokolva).
- **Kész:** 20–30 ezer sor, minden szerződés zöld.

## T08 – Szimulátor: akciók, off-invoice, sell-out, igazságok

- **Mit:** akciós naptár, éves feltételek (köztük a negatív fedezetű vevő), szabályos jóváírások, sell-out a láncok saját cikkszámával, `truths.json`.
- **Miért:** a mintaprojekt minden fejezetéhez kell.
- **Fájlok:** `commercial.py`, `sell_out.py`, `truths.py`, `tests/simulator/test_truths.py`.
- **Teszt:** a `truths.json` minden állítása egyszerű lekérdezéssel visszaellenőrizhető.
- **Kész:** az igazságok paramétereit Fruzsina szakmailag hihetőnek találta.

## T09 – Szimulátor: szándékos adathibák

- **Mit:** hibák beépítése egy külön „piszkos” kimenetbe, pontos listával: duplikált számlasor, hiányzó COGS, nem megfeleltethető láncikkszám, hibás negatív mennyiség számlán, hivatkozás nélküli jóváírás, hibás pénznem.
- **Miért:** az adatminőség-ellenőrzőt és az L03 leckét ezen mérjük.
- **Fájlok:** `src/cri/simulator/defects.py`, `tests/simulator/test_defects.py`.
- **Teszt:** a T04 szerződések pontosan a beoltott hibákat találják meg, se többet, se kevesebbet; a szabályos jóváírásokat nem jelzik.
- **Kész:** tiszta és piszkos változat is generálható, a találati arány 100%, téves riasztás 0.

## T10 – Leckeellenőrző

- **Mit:** `checker.py` (SQLGlot-szűrő, read-only futás, összevetés tűréssel, magyar visszajelzés, `progress.yaml`), CLI-parancs.
- **Miért:** ez teszi a tanulást automatikusan ellenőrizhetővé.
- **Fájlok:** `src/cri/learning/checker.py`, `src/cri/cli.py`, `tests/unit/test_checker.py`.
- **Teszt:** helyes, hibás, veszélyes (`DROP`) és szintaktikailag rossz válasz esetén is a várt üzenet.
- **Kész:** minden ág tesztelve.

## T11 – Notebook-generátor és L01

- **Mit:** `build_notebooks.py`; az L01 lecke teljes anyaga.
- **Miért:** az első lecke a teljes lánc próbája Fruzsinával.
- **Fájlok:** `src/cri/learning/build_notebooks.py`, `learning/lessons/L01_netto_arbevetel/*`, `learning/curriculum.yaml`.
- **Teszt:** a referenciamegoldás átmegy, a három tipikus hibás válasz elbukik.
- **Kész:** Fruzsina JupyterLabban segítség nélkül végigcsinálja, és visszajelzést ad.

## T12 – L02 és L03

- **Mit:** a két lecke az L01 visszajelzése alapján módosított sablonnal.
- **Fájlok:** `learning/lessons/L02_*`, `L03_*`, `data/golden/erp_export_dirty.xlsx`.
- **Miért, teszt, kész:** mint T11.

## T13 – Power BI–Parquet próba

- **Mit:** a dimenziók és a sell-in Parquetként egy SharePoint-mappába; egyszerű Power BI-riport; ütemezett frissítés a Power BI Service-ben gateway nélkül.
- **Miért:** az ADR 0003 legnagyobb ellenőrizetlen feltételezése.
- **Fájlok:** `docs/spikes/powerbi-parquet.md`, PBIP-projekt a `powerbi/spike/` mappában.
- **Teszt:** a Power BI összegei egyeznek a DuckDB-ben számolt kontrollösszegekkel.
- **Kész:** egy sikeres ütemezett frissítés, vagy dokumentált hiba és alternatíva (új ADR).

## T14 – Phase 0 lezárás

- **Mit:** végső átnézés, README frissítése, Phase 1 feladatlista (első Metric Library-elem: árlépcső).
- **Kész:** minden teszt zöld; egy új gépen a README alapján 30 perc alatt létrehozható a környezet és legenerálható az adat.
