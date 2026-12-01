# Alpenkorn Foods szimulátor

Az Alpenkorn Foods egy kitalált osztrák gabonapehely-gyártó. A szimulátor az ő kereskedelmi adataikat állítja elő, hogy a rendszer minden lépését valódi ügyféladat nélkül fejleszthessük és tesztelhessük. Az adat minden része kitalált: a láncnevek „Retailer A–E”, az EAN-kódok a GS1 belső használatú tartományából jönnek (`200…`), ezért egyik sem létező termék.

Állapot: **T06 – dimenziók kész.** A számlasorok (T07), az akciók, a számlán kívüli kedvezmények és a sell-out (T08), valamint a szándékos adathibák (T09) még hiányoznak.

## Futtatás

A parancssori `cri generate` parancs a T10-ben készül el. Addig Pythonból lehet futtatni:

```bash
uv run python -c "
from cri.simulator.config import SimulatorConfig
from cri.simulator.dims import generate_dimensions
from cri.simulator.output import write_run
config = SimulatorConfig(seed=42)
print(write_run(generate_dimensions(config), config, 'data/generated/seed-42'))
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

A szimulátor saját adata eleve hibamentes, ezért a `core` sémába egyszerű típuskonverzióval kerül; a `core` megkötései így második ellenőrzésként működnek. Ügyféladat soha nem így kerül a `core`-ba, hanem dokumentált betöltési szabályokkal (Phase 1).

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

## Paraméterek

Minden paraméter a `src/cri/simulator/config.py` `SimulatorConfig` osztályában van, a seeddel együtt. A termékkatalógus és a vevőlista rögzített bemenet. Véletlenszerű csak a bevezetési dátum, az ár eltérése, az áremelés mértéke, az önköltségarány, a költségnövekedés és a CHF-árfolyam. Minden véletlen érték egyetlen `numpy.random.Generator`-ból jön, rögzített sorrendben (ADR 0008).
