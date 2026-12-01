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
