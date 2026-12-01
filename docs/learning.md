# Learning Mode – a leckeellenőrző használata

A leckék célja, hogy Fruzsina a saját üzleti kérdésein keresztül tanulja meg az SQL-t és a Pythont. Minden választ egy gép ellenőriz, mindig ugyanúgy. Az ítéletet soha nem egy AI mondja ki: a válasz akkor helyes, ha az eredménye megegyezik az előre kiszámolt, kézzel ellenőrzött eredménnyel.

## Első lépések (Fruzsinának)

```bash
uv sync --group learn              # egyszer: JupyterLab telepítése
uv run cri learn build             # a leckékből notebookok: learning/notebooks/
uv run --group learn jupyter lab   # megnyílik a böngészőben
```

A JupyterLabban nyisd meg a `learning/notebooks/L01_netto_arbevetel.ipynb` fájlt, és cellánként haladj végig rajta (Shift+Enter). Az első cella betölti a segédfüggvényeket:

- `sql("SELECT ...")`: lefuttat egy lekérdezést, és táblázatként mutatja az eredményt;
- `hint("L01", 1)`: tipp (1 = irány, 2 = módszer, 3 = részlet);
- `check("L01", valasz)`: ellenőrzi a válaszodat.

A notebook generált fájl: ha átírod, a következő `cri learn build` felülírja. A saját jegyzeteidet tartsd külön notebookban.

## Leckék

| Lecke | Új fogalom | Üzleti kérdés | Állapot |
| --- | --- | --- | --- |
| L01 – Nettó árbevétel | `SUM` és `GROUP BY` | Mennyi a nettó számlázott árbevétel pénznemenként? | kész, végigjátszásra vár |
| L02 – Listaár és számlaár | `WHERE` és számolt oszlop | Mely számlasorokon számláztunk a listaár alatt, és mennyit veszítettünk? | kész, végigjátszásra vár |
| L03 – Duplikált számlasorok | `COUNT` és `HAVING` | Mely számlasorok szerepelnek többször az ügyfél ERP-exportjában? | kész, végigjátszásra vár |

A tanterv a `learning/curriculum.yaml`-ban van.

## Hogyan ellenőrizd a válaszodat?

**Parancssorból:** mentsd a lekérdezést egy fájlba (például `valasz.sql`), majd futtasd:

```bash
uv run cri learn check L01 valasz.sql
uv run cri learn hint L01 --level 1     # tipp: 1 = irány, 2 = módszer, 3 = részlet
```

**Notebookból:**

```python
from cri.learning.checker import check

check(
    "L01",
    """
SELECT currency, SUM(net_invoice_amount) AS net_invoice_amount
FROM fact_sell_in
GROUP BY currency
""",
)
```

## Mit ellenőriz a gép, és milyen sorrendben?

1. **Értelmezhető-e a lekérdezés.** Ha nem, a hibaüzenet megmondja, nagyjából hol a hiba (sor és karakter).
2. **Biztonság.** Csak egyetlen lekérdezés futhat (`SELECT`, `WITH … SELECT` vagy `UNION`). Adatot módosítani, törölni, fájlt olvasni vagy beállítást módosítani nem lehet; az ilyen utasítás el sem jut az adatbázisig. A leckék adatbázisa ráadásul csak olvasható.
3. **Futtatás.** Ha a lekérdezés futás közben hibát ad (például elírt oszlopnév), a gép megmutatja a DuckDB eredeti üzenetét is.
4. **Összevetés a várt eredménnyel:**
   - az oszlopnevek (sorrend és kis- vagy nagybetű nem számít; az `AS` kulcsszóval adhatsz nevet);
   - a sorok száma;
   - minden érték: a számok 0,005 tűréssel (fél cent), minden más szövegként. A sorok sorrendje csak akkor számít, ha a lecke ezt külön kéri.

Ha valami eltér, a gép megmondja, melyik sorban és melyik oszlopban, mennyivel; egyszerre legfeljebb három eltérést mutat.

## A haladás nyilvántartása

Sikeres válasz után a `learning/progress.yaml` frissül: lecke, első és utolsó sikeres nap, a sikeres próbálkozások száma és az utolsó helyes válasz. Hibás válasz nem kerül bele. A `--no-progress` kapcsolóval a frissítés kikapcsolható.

## Adatkészletek

A leckék három adatbázison futhatnak. Mindegyiket az első használatkor építi fel a rendszer a `data/generated/lessons/` mappába (ez nincs gitben):

| Név | Tartalom |
| --- | --- |
| `golden` | A kézzel ellenőrzött aranyadat (`data/golden/`, T05): 12 számlasor, minden szám kézzel visszaszámolható. |
| `alpenkorn` | A teljes szimulált időszak (seed 42): kb. 22 ezer számlasor, akciók, feltételek, sell-out. |
| `golden_dirty` | Az aranyadat, de a számlasorok a piszkos ERP-exportból (`data/golden/erp_export_dirty.xlsx`, két duplikációval). Csak a nyers réteg töltődik be: a táblákat `raw.` előtaggal kérdezd (pl. `raw.fact_sell_in`), a `core` üres. |

A lekérdezések alapból a `core` sémán futnak, ezért a táblanév elé nem kell sémát írni (`fact_sell_in`, nem `core.fact_sell_in`). A nyers réteghez a `raw.` előtag kell.

## Egy lecke felépítése

```
learning/lessons/LNN_rovid_nev/
├─ lesson.md        # üzleti probléma, magyarázat, kód, gyakorlófeladat
├─ example.sql      # a leckében bemutatott, futtatható példa
├─ exercise.yaml    # cím, adatkészlet, összevetési szabályok, tippek
├─ expected.csv     # a várt eredmény (kézzel ellenőrizve)
└─ solution.sql     # referenciamegoldás
```

Az `exercise.yaml` mintája:

```yaml
title: Nettó árbevétel pénznemenként
dataset: golden
compare:
  order_matters: false   # számít-e a sorok sorrendje
  tolerance: 0.005       # számok eltérési tűrése
hints:
  - Irány: pénznemenként kell összegezni.
  - Módszer: SUM és GROUP BY.
  - Részlet: GROUP BY currency, az oszlop neve AS net_invoice_amount.
```
