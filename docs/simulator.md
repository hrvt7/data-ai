# Alpenkorn Foods szimulátor

Az Alpenkorn Foods egy kitalált osztrák gabonapehely-gyártó. A szimulátor az ő kereskedelmi adataikat állítja elő, hogy a rendszer minden lépését valódi ügyféladat nélkül fejleszthessük és tesztelhessük. Az adat minden része kitalált: a láncnevek „Retailer A–E”, az EAN-kódok a GS1 belső használatú tartományából jönnek (`200…`), ezért egyik sem létező termék.

Állapot: **T06 – dimenziók és T07 – számlasorok kész.** Az akciós naptár, a jóváírások, a számlán kívüli kedvezmények és a sell-out (T08), valamint a szándékos adathibák (T09) még hiányoznak.

## Futtatás

A parancssori `cri generate` parancs a T10-ben készül el. Addig Pythonból lehet futtatni:

```bash
uv run python -c "
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import write_run
from cri.simulator.run import simulate
config = SimulatorConfig(seed=42)
print(write_run(simulate(config).tables, config, 'data/generated/seed-42'))
"
```

A célmappának üresnek kell lennie, vagy nem létezhet; a szimulátor semmit nem ír felül. A `data/generated/` mappa nincs gitben.

## Kimenet

| Fájl | Tartalom |
| --- | --- |
| `delivery/<tábla>.csv` | Szöveges fájlok, úgy, ahogy egy ügyfél ERP-rendszere küldené. Ezekből töltődik a nyers réteg. |
| `alpenkorn.duckdb` | `raw` séma: a CSV-k szövegként, forrásmezőkkel (`source_file`, `source_row`, `file_sha256`, `ingested_at`). `core` séma: típusos táblák. |
| `parquet/<tábla>.parquet` | A `core` táblák Parquetben, a Power BI-nak és az elemzéshez. |
| `manifest.json` | Seed, minden paraméter, kódverzió, sorszámok és minden fájl SHA-256 lenyomata. |

A szimulátor saját adata eleve hibamentes, ezért a `core` sémába egyszerű típuskonverzióval kerül. A számlasorok ezen felül megkapják a számlázás napján érvényes listaárat és a számlázási hónap rögzített árfolyamával számolt EUR-értékeket (ADR 0007/A és C); ha egy sorhoz nincs listaár vagy árfolyam, a betöltés hibát dob, sort nem hagy el csendben. a `core` megkötései így második ellenőrzésként működnek. Ügyféladat soha nem így kerül a `core`-ba, hanem dokumentált betöltési szabályokkal (Phase 1).

**Ismételhetőség:** azonos konfiguráció és seed mellett minden CSV, minden Parquet-fájl és a `manifest.json` bájtra azonos. Ezt teszt ellenőrzi. A DuckDB-fájl belső szerkezete futásonként eltérhet, a tartalma nem. Az `ingested_at` időbélyeg ezért a konfigurációból jön (`generated_at`), nem az óra aktuális állásából.

## Dimenziók (T06)

| Tábla | Sorok (seed 42) | Hogyan készül |
| --- | --- | --- |
| `dim_calendar` | 728 | 104 teljes ISO-hét, 2024-12-02 (hétfő) – 2026-11-29 (vasárnap). Az osztrák munkaszüneti napok közül a 13 országos ünnep van jelölve; a húsvéthoz kötött napok számítással jönnek. |
| `dim_product` | 48 | 4 kategória (granola, müzli, gabonaszelet, zabkása) × 4 szegmens × 3 kiszerelés. Árkategória: value / core / premium. 4 termék a 30. héten jelenik meg, 2 a 80. héttel kivezetésre kerül. |
| `dim_customer` | 8 | Retailer A–E (élelmiszerlánc, diszkont, drogéria), egy nagykereskedő és két exportvevő. A svájci vevő CHF-ben számláz, a többi EUR-ban. |
| `dim_price_list` | 96 | Gyári listaár EUR-ban: kategória-alapár × kiszerelés × árkategória, ±5% véletlen eltéréssel, egész centre kerekítve. A **60. hét hétfőjén (2026-01-19)** általános áremelés, termékenként 3–8%. |
| `fact_cogs` | 96 | Önköltség: az első listaár 45–62%-a, 2026-01-01-től termékenként 2–6%-os költségnövekedéssel. Minden napon a listaár alatt marad. |
| `dim_fx_rate` | 48 | Havi rögzített árfolyam: EUR = 1, a CHF havi véletlen bolyongással 1,05 EUR-ról indul. Forrásjelölése: `synthetic: simulator monthly rate (not ECB)`. |

Az árlista és az önköltség időszakai termékenként hézag és átfedés nélkül fedik le a bevezetéstől a kivezetésig tartó időt. Ezt minden seedre egy Hypothesis-teszt ellenőrzi, és a T04 minőségellenőrzés is jelezné.

## Számlasorok (T07)

| Tábla | Sorok (seed 42) | Hogyan készül |
| --- | --- | --- |
| `fact_sell_in` | 21767 | Heti rendelés vevőnként és listázott termékenként, egész kartonokban. Egy vevő egy napon egy számlát kap. |

**Keresleti modell.** Egy vevő × termék × hét várható mennyisége:
alapkereslet × vevőméret × kiszerelési tényező × párónkénti eltérés × szezon × (érvényes listaár / első listaár)^−1,8 × (1 + 5 × akciós mélység).
A tényleges mennyiség kartonban Poisson-eloszlású, így a várható darabszám pontosan a képlet értéke. A zabkása télen, a gabonaszelet ősszel fogy jobban. Egy 20%-os akció a várható mennyiséget megduplázza.

**Vevők és feltételek** (`CUSTOMER_TERMS`): választék (a termékek hány %-át listázza), rendelési nap, egyedi árkedvezmény, számlán szereplő kedvezmény és az áremelés késleltetett átvezetése:

| Vevő | Egyedi árkedvezmény | Számlán szereplő kedvezmény | Áremelés átvezetése |
| --- | --- | --- | --- |
| Retailer A | – | 3,0% | azonnal |
| Retailer B | – | 2,5% | 4 hét késéssel |
| Retailer C | 4% | – | 8 hét késéssel |
| Retailer D | 3% | – | 6 hét késéssel |
| Retailer E | – | 2,0% | azonnal |
| Wholesaler W | 5% | 4,0% | 2 hét késéssel |
| Export Customer CH | – | – | azonnal, CHF-ben |
| Export Customer DE | 2% | 2,0% | 3 hét késéssel |

**Számlaár-szabály** (a listaár soha nem a számla alapja, ADR 0007/A):

1. A vevőnél érvényes listaár: az áremelés a vevő késleltetésével lép életbe; addig a régi listaárat számlázzuk, holott a hivatalos listaár már az új. Ez az árszivárgás egyik beépített forrása.
2. Vevői ár = érvényes listaár × (1 − egyedi árkedvezmény), centre kerekítve.
3. A svájci vevő CHF-árat kap, amelyet az ár életbelépésének hónapjában érvényes árfolyammal rögzítünk. A CHF-ár ezután nem változik, az EUR-értéke viszont az árfolyammal mozog.
4. Akciós soron az ár a vevői ár × (1 − akciós mélység), a sor hivatkozik az akcióra, és nincs rajta további számlakedvezmény.
5. Bruttó = mennyiség × számlaár; számlakedvezmény = bruttó × kedvezmény%, centre kerekítve; nettó = bruttó − kedvezmény.

Az akciós naptár a T08-ban készül el; addig a `simulate()` akció nélkül fut. A tesztek egy próba-akciókészlettel ellenőrzik az akciós szabályokat.

## Paraméterek

Minden paraméter a `src/cri/simulator/config.py` `SimulatorConfig` osztályában van, a seeddel együtt. A termékkatalógus és a vevőlista rögzített bemenet. Véletlenszerű csak a bevezetési dátum, az ár eltérése, az áremelés mértéke, az önköltségarány, a költségnövekedés és a CHF-árfolyam. Minden véletlen érték egyetlen `numpy.random.Generator`-ból jön, rögzített sorrendben (ADR 0008).
