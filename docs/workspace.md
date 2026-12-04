# Munkaterület és feldolgozás (Phase 1, ADR 0011)

A webalkalmazás és a motor közös munkaterülete a `workspace/` mappa. Ügyféladat van benne, ezért soha nem kerül gitbe.

```
workspace/
├─ catalog.duckdb                       ügyfelek, feltöltések, fájlok, feldolgozási napló
└─ clients/<ügyfél>/uploads/<feltöltés>/
     ├─ files/                          a feltöltött fájlok, változatlanul
     ├─ cri.duckdb                      raw, core (és később gold) ebből a feltöltésből
     ├─ quality.json, quality.md        az adatminőségi hibák, soronként, okkal
     └─ manifest.json                   mi készült, milyen kódverzióval, run_id
```

## A CRI-sablon (feltöltési formátum)

Első körben csak a CRI-sablon tölthető fel:

- **CSV-fájlok**, táblánként egy, a tábla nevével (például `fact_sell_in.csv`); UTF-8 kódolás, vessző elválasztó, a fejlécben a mi oszlopneveink;
- vagy **egy Excel-munkafüzet** (`.xlsx`), táblánként egy munkalappal, amelynek neve a tábla neve.

Kötelező táblák: `dim_product`, `dim_customer`, `dim_price_list`, `dim_fx_rate`, `fact_cogs`, `fact_sell_in`. Nem kötelező: `map_retailer_sku`, `fact_promo`, `fact_off_invoice`, `fact_sell_out`; ha valamelyik hiányzik, üresnek számít. A mezők jelentése a [`data-model.md`](data-model.md)-ben található.

Az Excelben valódi dátumként vagy számként tárolt cellákat a rendszer sablonszövegre alakítja: a dátumot `ÉÉÉÉ-HH-NN` formára, a számot tizedesponttal, ezres elválasztó nélkül. Más átalakítás nincs.

## Feldolgozás

1. **Beolvasás** a sablon szerint. Hibás fájlnév, ismeretlen oszlop vagy hiányzó kötelező tábla esetén a feltöltés „hibás” állapotba kerül, érthető magyar üzenettel.
2. **Nyers réteg:** minden érték szövegként, forrásfájllal, forrássorral és fájllenyomattal.
3. **Adatminőség:** mind a 31 szabály lefut. A hibák kategóriánként (hiányzó érték, duplikáció, pénznem, hiányzó önköltség, hivatkozás, gyanús érték, időszak, formátum) és soronként, okkal együtt látszanak. **Semmi nem törlődik.**
4. **Validált réteg csak hibamentes adatból:** ha van minőségi hiba, a feltöltés megáll „adatminőségi hiba” állapotban, és elemzés nem fut rajta. Ha nincs hiba, az adat a `core` rétegbe kerül (listaár, EUR-értékek, naptár), és „feldolgozva, elemezhető” lesz.

Minden lépés bekerül a feldolgozási naplóba. Ügyfelenként egyszerre egy feldolgozás futhat.

## Ügyfélformátum (W14, ADR 0013)

Ha a fájlok nem a CRI-sablon szerint érkeznek, a feltöltéshez egy **hozzárendelés** tartozik: táblánként a forrás (CSV vagy Excel-munkalap), oszloponként a forrásoszlop vagy fix érték, a dátumformátum, a tizedesjel és a kódfordítás. Kód: `cri.workspace.mapping` (`inspect_files`, `suggest_mapping`, `validate_mapping`, `apply_mapping`).

- A hozzárendelés a feltöltés mappájába (`mapping.json`) és az ügyfélhez kerül; a következő szállításnál ez a javaslat.
- A pipeline, ha talál `mapping.json`-t, azzal olvassa be a fájlokat; a naplóban ott a tábla ← forrás párosítás.
- Nyers sor: `source_file` = `fájl` vagy `fájl#munkalap`, `source_row` = az eredeti adatsor sorszáma (az üres sorokat átugorva is az eredeti).
- Minta: `data/samples/ugyfelformatum/`.

## BI-táblák a Metabase-hez (ADR 0019)

Minden hibátlan feltöltés után a motor Parquet-táblákat ír a feltöltés `bi/` mappájába, és átmásolja őket a munkaterület `bi/current/` mappájába, amelyet a Metabase olvas. Ha ez nem sikerül, a feltöltés akkor is kész, a naplóban figyelmeztetés jelenik meg.

```bash
uv run cri bi-export                     # a legutóbbi hibátlan feltöltésből
uv run cri bi-export --upload up-00003   # egy megadott feltöltésből
tools/metabase/setup.sh                  # első alkalommal: Java, Metabase, driver, katalógus
tools/metabase/start.sh                  # indítás: http://localhost:3001
uv run --no-project python tools/metabase/configure.py   # első indítás után: admin, adatbázis, dashboard
```

A belépési adatok a `tools/metabase/.local/admin.txt` fájlban vannak (nincs gitben). A Metabase csak megjelenít: a kérdések a motor kiszámolt mezőit összegzik, új képletet nem tartalmaznak.

## Mit kérünk az ügyféltől: mindig a teljes, halmozott exportot

Egy feltöltés egy önálló adatkészlet: a feltöltések adatait a rendszer nem fésüli össze. A havi Commercial Pulse az adott hónapot az előző év azonos hónapjához méri, ezért egy feltöltésnek legalább 13 hónapot kell tartalmaznia. **Az ügyféltől minden hónapban a teljes időszak exportját kérjük (az új hónappal kiegészítve), nem csak az új hónapot.** Ha egy feltöltés 13 hónapnál rövidebb, a Pulse az előző hónaphoz hasonlít (ADR 0018). A feltöltések ügyfélen belüli összefésülése későbbi fejlesztés; addig ez a szabály érvényes.

## Melyik audit látszik

Az Ügyfelek oldalon megnyitott audit adatai látszanak minden oldalon (a böngésző `cri_upload` sütije jegyzi meg), a fejlécben mindig ott az ügyfél neve. Ha még nincs megnyitott audit, a legutóbb hibátlanul feldolgozott feltöltés látszik.
