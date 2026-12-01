# CLAUDE.md – data-ai (Commercial & Revenue Intelligence)

> Phase 0. Állapot: a tartalom jóváhagyva 2026-12-01; a repóba kerülés a T02-ben, Ádám és Fruzsina végső átnézésével.
> Repó: `hrvt7/data-ai` (munkanév: ai-ba-workstation), Python-csomag: `cri`.
> Ezt a fájlt a Claude Code minden munkamenet elején beolvassa. Ha bármi ebben a fájlban ütközik egy kéréssel, állj meg és kérdezz.

---

## 1. A projekt célja

**Commercial & Revenue Intelligence** szolgáltatás közepes FMCG-gyártóknak (első piac: Ausztria, utána DACH és Magyarország).
Azt mutatjuk meg, hol szivárog el a bevétel és az árrés a listaártól a nettó-nettó árig, és havonta követjük, hogy az árazási és akciós döntések hoztak-e pénzt.

- **Szolgáltatások:** *Net Revenue Check* (egyszeri, 3 hetes diagnózis) → *Commercial Pulse* (havi követés, Core / Plus).
- **Szakmai felelős:** Fruzsina (RGM, Category Management). **Technikai felelős:** Ádám.
- **Ez a repó belső eszköz**, nem SaaS-termék. Ügyfél nem lép be a rendszerbe.
- A rendszer két feladata: (1) az elemzői munka determinisztikus, ellenőrizhető automatizálása, (2) Fruzsina fokozatos tanítása SQL-re és Pythonra (Learning Mode).

## 2. Architektúra

### Jelenlegi állapot: Phase 0

Phase 0-ban **csak** ez készülhet: Python-csomag (`src/cri`), DuckDB-séma, Pandera-szerződések, Alpenkorn Foods szimulátor, leckeellenőrző, leckék, tesztek. Hogy ezekből mi kész már, azt a `docs/phase-0-plan.md` feladatlistája mutatja (T01–T14).

**Még nem létezik, és nem is hozhatod létre kérés nélkül:** webes felület, FastAPI, Supabase, Claude API-hívás a termékkódban, PDF-riport, Metric Library-számítások (árlépcső, PVM, promo-értékelés).

### Adatfolyam (a teljes cél, rétegenként)

```
ügyfél Excel/CSV ─► ingest ─► raw séma ─► quality (Pandera) ─► core séma (csillagséma)
                                               │                       │
                                               ▼                       ▼
                                      hibalista (Markdown)   Metric Library (gold táblák, run_id)
                                                                       │
                                        ┌──────────────────────────────┼────────────────────┐
                                        ▼                              ▼                    ▼
                          Parquet → SharePoint → Power BI         PDF-riport     Learning Mode notebook
```

- **Minden üzleti logika Pythonban/SQL-ben (DuckDB) él.** A Power BI csak megjelenít; DAX-ba nem kerül üzleti logika.
- Projektenként egy `.duckdb` fájl. Két ügyfél adata soha nincs ugyanabban a fájlban.

### Mappatérkép

| Mappa | Tartalom |
|---|---|
| `src/cri/schema/ddl/` | `CREATE TABLE` táblánként (egy fájl = egy tábla) |
| `src/cri/schema/contracts.py` | Pandera-sémák és táblák közötti szabályok |
| `src/cri/quality/` | adatminőség-ellenőrzés és hibalista (Markdown) |
| `src/cri/simulator/` | Alpenkorn Foods adatgenerátor |
| `src/cri/learning/` | leckeellenőrző, notebook-generátor |
| `src/cri/db.py` | DuckDB-kapcsolat (read-only mód is) |
| `src/cri/cli.py` | `cri generate`, `cri validate`, `cri learn check` |
| `data/golden/` | kézzel számolt mini adatkészlet + várt eredmények (gitben) |
| `data/generated/` | szimulátor kimenete (NINCS gitben) |
| `learning/lessons/` | leckék (Markdown a forrás) |
| `tests/` | `unit/`, `golden/`, `property/`, `simulator/`, `lessons/` |
| `docs/` | magyar dokumentáció: `architecture.md`, `phase-0-plan.md`, `adr/` döntési feljegyzések |
| `.github/workflows/` | CI: ruff + pytest minden pushnál |

## 3. Technológiai szabályok

### Engedélyezett csomagok

- `core`: duckdb, pandas (3.x), pandera, sqlglot, plotly, openpyxl
- `learn`: jupyterlab
- `dev`: pytest, hypothesis, ruff
- Környezet: **uv** + `uv.lock`, Python 3.13.

**Új függőség csak ADR-rel** (`docs/adr/NNNN-*.md`), Ádám jóváhagyásával. Kifejezetten tilos kérés nélkül: pyarrow, polars, LangChain/LlamaIndex vagy bármilyen agent-framework, ORM-ek, webframeworkök, click/typer.

### Kódszabályok

- Nyelv: **kód, változónév, táblanév, mezőnév, commit üzenet angolul; dokumentáció, leckék, felhasználói üzenetek magyarul.**
- `snake_case` mindenhol; táblanév-előtagok: `dim_`, `fact_`, `map_`, `gold_`.
- pandas 3-szintaxis: ne használj láncolt értékadást (`df[a][b] = …`), `inplace=True`-t, elavult API-t. Ha bizonytalan vagy, nézd meg a hivatalos dokumentációt, ne emlékezetből írj.
- Az SQL legyen olvasható: kulcsszavak nagybetűvel, CTE a beágyazott lekérdezés helyett.
- Minden függvénynek legyen típusannotációja és rövid docstringje (angolul).
- `ruff check` és `ruff format` hiba nélkül fusson.

## 4. Determinisztikus számítás – kötelező

1. **Minden szám kódból jön.** Riportba, leckébe, tesztbe nem írsz be kézzel számot, ha kód elő tudja állítani. Egyetlen kivétel: az aranyadatkészlet várt eredményei (`data/golden/expected/`), amelyeket Fruzsina kézzel ellenőriz.
2. **Ismételhetőség:** a szimulátor minden véletlen eleme egyetlen `numpy.random.Generator`-ból jön, fix seeddel. Azonos seed = bájtra azonos kimenet; ezt teszt ellenőrzi.
3. **Pénz:** összeg `DECIMAL(18,2)`, egységár `DECIMAL(18,4)` a DuckDB-ben. Kerekítés csak a végeredménynél, egy helyen, dokumentált szabállyal. Float-tal nem hasonlítunk pénzt egyenlőségre: tűréssel (`abs(a-b) <= 0.005`).
4. **Pénznem mindig explicit:** minden összeg mellett `currency` mező vagy `_eur` utótag.
5. **Visszakövethetőség:** minden későbbi számítási futás `run_id`-t kap (bemeneti fájl hash, kódverzió, időbélyeg). Phase 0-ban ezt a szimulátor `manifest.json`-ja előkészíti.
6. **Nem találsz ki adatot.** Ha egy adat hiányzik, a kód hibát dob vagy egyértelműen jelöli, nem pótolja csendben.

### Kötelező adatkezelési szabályok (jóváhagyva 2026-12-01)

7. **Listaár ≠ számlázott ár.** A számlasor a tényleges `invoice_unit_price`-t hordozza; a `list_price` a `dim_price_list`-ből jön, a számlázás napján érvényes érték.
   - `gross_amount = invoice_unit_price × quantity_units`
   - `net_invoice_amount = gross_amount − on_invoice_discount`
   - A validált rétegben minden sor kap `list_price`-t és `list_price − invoice_unit_price` eltérést. **Soha ne számold a bruttót listaárból.**
8. **Nyers és validált réteg külön.** `raw` séma: az import pontos másolata, megkötések nélkül, duplikációkkal, forrásmezőkkel (`source_file`, `source_row`, `file_sha256`, `ingested_at`). `core` séma: validált, kulcsokkal. Duplikációt az adatbázis nem utasít el íráskor; a minőségellenőrző ismeri fel és jelenti (teljes duplikátum, illetve azonos üzleti kulcs eltérő értékkel). Ami a `core`-ba kerül, azt dokumentált, naplózott szabály dönti el.
9. **Pénznem.** Az eredeti összeg és pénznem mindig megmarad. A validált rétegben minden összeg mellé `*_eur` érték kerül a `dim_fx_rate` rögzített havi árfolyamával, `fx_rate_used` és `fx_rate_source` mezővel. **Eltérő pénznemű összegeket közvetlenül nem adsz össze**: a kód ilyenkor hibát dob, és teszt ellenőrzi. Minden riportban szerepel a pénznem és az átváltás módszere.
10. **Negatív mennyiség.** `document_type ∈ {invoice, credit_note}`. Szabályos jóváírás: `credit_note`, negatív mennyiség és összeg, létező `reference_invoice_line_id`, nem haladja meg az eredeti mennyiséget. Hiba: negatív mennyiség `invoice` soron, hivatkozás nélküli jóváírás, az eredetinél nagyobb visszáru. A teszteknek mindkét irányt ellenőrizniük kell: szabályos jóváírás ≠ hiba, hibás negatív mennyiség = hiba.

## 5. Az AI jogosultságai és korlátai

### Claude Code mint fejlesztő (most)

**Szabad:** kódot, tesztet, dokumentációt, leckét írni a feladatlista aktuális feladatához; teszteket futtatni; a meglévő kódot refaktorálni, ha a tesztek zöldek maradnak.

**Tilos:**
- Teszt várt értékét a kódhoz igazítani. Ha egy teszt elbukik, a kódot javítod, vagy jelzed, hogy a várt érték kérdéses – és megállsz.
- Az `data/golden/expected/` fájlokat módosítani Fruzsina jóváhagyása nélkül.
- Egyszerre több feladaton dolgozni, vagy a feladatlistán kívüli funkciót építeni.
- Új csomagot telepíteni, webes vagy API-réteget létrehozni, külső LLM-et hívni a kódból.
- Valódi személyes vagy ügyféladatot a repóba tenni. Láncnevek: Retailer A–E (kitalált).
- Titkot (API-kulcs, jelszó, SharePoint-URL tokennel) a repóba írni.
- Fruzsina korábbi munkáltatóinak adatát, anyagát vagy ügyfelét bármilyen formában használni.

### A termékbeli AI (később, Phase 1+)

A Claude szerepe: feladat értelmezése, elemzési terv, eszköz kiválasztása, eredmények értelmezése, tanítás. **Soha nem számol.** Csak előre definiált eszközöket hívhat (pl. `run_quality_checks`, `run_sql` – SQLGlot-validált, read-only –, `compute_metric`), és a szövegében szereplő minden számnak egy számított eredménytáblából kell jönnie (automatikus számellenőrzés). Ügyfélnek semmi nem megy ki Fruzsina jóváhagyása nélkül.

## 6. Tesztelési követelmények

- **Teszt nélkül nincs merge.** A CI (ruff + pytest) zöld kell legyen a `main` ágon.
- Tesztszintek:
  - `tests/unit/` – függvényszintű tesztek, minden Pandera-szabályhoz egy jó és egy hibás minta.
  - `tests/golden/` – a kód eredménye egyezik a kézzel számolt várt eredménnyel.
  - `tests/property/` – Hypothesis: invariánsok (pl. nettó = bruttó − kedvezmény; árlista-időszakok nem fedik egymást; komponensek összege = teljes változás).
  - `tests/simulator/` – a `truths.json` minden állítása lekérdezéssel visszaellenőrizhető; a beoltott hibákat a minőségellenőrző pontosan megtalálja; azonos seed = azonos kimenet.
  - `tests/lessons/` – minden lecke referenciamegoldása átmegy az ellenőrzőn, a tipikus hibás válaszok elbuknak.
- Statisztikai tesztnél (pl. akciós uplift) a tűrés legyen indokolva a teszt docstringjében.

### Mikor kész egy feladat (Definition of Done)

1. A feladatlistában megadott „Kész” feltételek teljesülnek.
2. Minden teszt zöld, ruff hiba nélkül.
3. Az érintett dokumentáció (magyarul) frissítve.
4. Kis, értelmes commitok, angol commit üzenettel.
5. Rövid összefoglaló Ádámnak: mi változott, hogyan teszteltük, mi maradt nyitva.

## 7. Learning Mode

Fruzsina tapasztalt üzleti elemző (RGM, Category Management, Power BI, QlikView), de **SQL-ben és Pythonban kezdő**. Az üzleti fogalmakat ismeri, a technikaiakat nem.

### Lecke szerkezete

```
learning/lessons/LNN_rovid_nev/
├─ lesson.md        # 1. Üzleti probléma  2. Technikai magyarázat  3. Kód  4. Gyakorlófeladat
├─ example.sql|py   # a leckében bemutatott, futtatható példa
├─ exercise.yaml    # feladat, adatkészlet, összevetési szabályok, lépcsőzetes tippek
├─ expected.csv     # előre ismert helyes eredmény (kézzel ellenőrizve)
└─ solution.sql|py  # referenciamegoldás
```

- A forrás mindig a Markdown; a notebookot a `cri learn build` generálja (nincs gitben).
- **Automatikus ellenőrzés:** `check("LNN", valasz)` vagy `cri learn check LNN fajl.sql`. Lépései: SQLGlot – csak egyetlen `SELECT`; read-only futás a lecke adatkészletén; összevetés az `expected.csv`-vel (oszlopnevek, sorszám, értékek 0,005 tűréssel); magyar visszajelzés; siker esetén `learning/progress.yaml` frissül.
- **Az ítélet mindig determinisztikus.** AI legfeljebb magyaráz, soha nem dönti el, hogy a válasz helyes-e.

### Magyarázási stílus (Beginner szint)

- Mindig az üzleti kérdésből indulj, és kösd Excel- vagy Power BI-analógiához (pl. `GROUP BY` = kimutatás sorcímkéje).
- Egy lecke = egy új fogalom. Soronként magyarázz.
- Ne használj magyarázat nélküli szakszót; az első előfordulásnál add meg a magyar és angol nevét.
- A tipp először irányt adjon, csak a harmadik szinten mutassa meg a megoldás részletét.
- Szintek: Beginner (részletes), Intermediate (rövid magyarázat, több önálló feladat), Advanced (csak feladat és ellenőrzés).

## 8. Munkamódszer

1. **Egyszerre egy feladat** a `docs/phase-0-plan.md` feladatlistájából (T01–T14), sorrendben.
2. Munka előtt: olvasd el a feladat „Mit / Miért / Fájlok / Teszt / Kész” pontjait. Ha bármelyik nem egyértelmű, kérdezz, mielőtt kódolsz.
3. Először a teszt (vagy legalább a teszt váza), utána a kód.
4. Ha egy döntés a `CLAUDE.md`-t vagy egy ADR-t érinti, ne dönts egyedül: írd le a lehetőségeket és állj meg.
5. Amit nem tudsz biztosan (csomag API-ja, verzióspecifikus viselkedés), azt a hivatalos dokumentációban ellenőrizd, és ezt jelezd.

## 9. Hasznos parancsok

Már működik (T01):

```bash
uv sync                               # környezet (core + dev)
uv sync --group learn                 # + JupyterLab
uv run pytest                         # összes teszt
uv run ruff check . && uv run ruff format --check .
uv run --group learn jupyter lab
```

Tervezett, még NEM létezik (a megadott feladatban készül el):

```bash
uv run cri generate --seed 42         # T06–T09: Alpenkorn adat generálása (data/generated/)
uv run cri validate data/generated    # T04: Pandera-ellenőrzés, hibalista Markdownban
uv run cri learn build                # T11: notebookok generálása
uv run cri learn check L01 valasz.sql # T10
```

## 10. Kapcsolódó dokumentumok

- `docs/phase-0-plan.md` – a Phase 0 feladatlistája (T01–T14) és „Kész” feltételei
- `docs/architecture.md` – rétegek, sémák, adatfolyam
- `docs/adr/` – döntési feljegyzések; új függőség vagy architekturális változás csak új ADR-rel
