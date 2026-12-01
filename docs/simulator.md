# Alpenkorn Foods szimulátor

Az Alpenkorn Foods egy kitalált osztrák gabonapehely-gyártó. A szimulátor az ő kereskedelmi adataikat állítja elő, hogy a rendszer minden lépését valódi ügyféladat nélkül fejleszthessük és tesztelhessük. Az adat minden része kitalált: a láncnevek „Retailer A–E”, az EAN-kódok a GS1 belső használatú tartományából jönnek (`200…`), ezért egyik sem létező termék.

Állapot: **T06–T09 kész** (dimenziók, számlasorok, akciók, jóváírások, számlán kívüli feltételek, sell-out, beépített igazságok, szándékos adathibák).

## Futtatás

Parancssorból:

```bash
uv run cri generate --seed 42 --with-defects     # data/generated/seed-42/clean és /dirty
uv run cri validate data/generated/seed-42/clean  # 0 hiba
uv run cri validate data/generated/seed-42/dirty --report hibalista.md
```

Ugyanez Pythonból:

```bash
uv run python -c "
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import write_run
from cri.simulator.run import simulate
config = SimulatorConfig(seed=42)
run = simulate(config, defects=True)
print(write_run(run.tables, config, 'data/generated/seed-42/clean', run.truths))
print(write_run(run.dirty.frames, config, 'data/generated/seed-42/dirty',
                load_core=False, defects=run.dirty.defects))
"
```

A célmappának üresnek kell lennie, vagy nem létezhet; a szimulátor semmit nem ír felül. A `data/generated/` mappa nincs gitben.

## Kimenet

| Fájl | Tartalom |
| --- | --- |
| `delivery/<tábla>.csv` | Szöveges fájlok, úgy, ahogy egy ügyfél ERP-rendszere küldené. Ezekből töltődik a nyers réteg. |
| `alpenkorn.duckdb` | `raw` séma: a CSV-k szövegként, forrásmezőkkel (`source_file`, `source_row`, `file_sha256`, `ingested_at`). `core` séma: típusos táblák. |
| `parquet/<tábla>.parquet` | A `core` táblák Parquetben, a Power BI-nak és az elemzéshez. |
| `truths.json` | A beépített igazságok: állítás, érték és az ellenőrző lekérdezés (T08). |
| `defects.json` | Csak a piszkos másolatban: a beoltott hibák és a várt jelzések (T09). |
| `manifest.json` | Seed, minden paraméter, kódverzió, sorszámok és minden fájl SHA-256 lenyomata. |

A szimulátor saját adata eleve hibamentes, ezért a `core` sémába egyszerű típuskonverzióval kerül. A számlán kívüli feltételek EUR-értéke az időszak utolsó hónapjának árfolyamával készül. A számlasorok ezen felül megkapják a számlázás napján érvényes listaárat és a számlázási hónap rögzített árfolyamával számolt EUR-értékeket (ADR 0007/A és C); ha egy sorhoz nincs listaár vagy árfolyam, a betöltés hibát dob, sort nem hagy el csendben. a `core` megkötései így második ellenőrzésként működnek. Ügyféladat soha nem így kerül a `core`-ba, hanem dokumentált betöltési szabályokkal (Phase 1).

**Ismételhetőség:** azonos konfiguráció és seed mellett minden CSV, minden Parquet-fájl és a `manifest.json` bájtra azonos. Ezt teszt ellenőrzi. A DuckDB-fájl belső szerkezete futásonként eltérhet, a tartalma nem. Az `ingested_at` időbélyeg ezért a konfigurációból jön (`generated_at`), nem az óra aktuális állásából.

## Dimenziók (T06)

| Tábla | Sorok (seed 42) | Hogyan készül |
| --- | --- | --- |
| `dim_calendar` | 728 | 104 teljes ISO-hét, 2024-12-02 (hétfő) – 2026-11-29 (vasárnap). Az osztrák munkaszüneti napok közül a 13 országos ünnep van jelölve; a húsvéthoz kötött napok számítással jönnek. |
| `dim_product` | 48 | 4 kategória (granola, müzli, gabonaszelet, zabkása) × 4 szegmens × 3 kiszerelés. Árkategória: value / core / premium. 4 termék a 30. héten jelenik meg, 2 a 80. héttel kivezetésre kerül. |
| `dim_customer` | 8 | Retailer A–E (élelmiszerlánc, diszkont, drogéria), egy nagykereskedő és két exportvevő. A svájci vevő CHF-ben számláz, a többi EUR-ban. |
| `dim_price_list` | 96 | Gyári listaár EUR-ban: kategória-alapár × kiszerelés × árkategória, ±5% véletlen eltéréssel, egész centre kerekítve. A **60. hét hétfőjén (2026-01-19)** általános áremelés, termékenként 3–8%. |
| `fact_cogs` | 96 | Önköltség: az első listaár 55–68%-a, 2026-01-01-től termékenként 2–6%-os költségnövekedéssel. Minden napon a listaár alatt marad. |
| `dim_fx_rate` | 48 | Havi rögzített árfolyam: EUR = 1, a CHF havi véletlen bolyongással 1,05 EUR-ról indul. Forrásjelölése: `synthetic: simulator monthly rate (not ECB)`. |

Az árlista és az önköltség időszakai termékenként hézag és átfedés nélkül fedik le a bevezetéstől a kivezetésig tartó időt. Ezt minden seedre egy Hypothesis-teszt ellenőrzi, és a T04 minőségellenőrzés is jelezné.

## Számlasorok (T07)

| Tábla | Sorok (seed 42) | Hogyan készül |
| --- | --- | --- |
| `fact_sell_in` | 21993 | Heti rendelés vevőnként és listázott termékenként, egész kartonokban; egy vevő egy napon egy számlát kap. Benne vannak a T08 jóváírásai és akciós sorai is. |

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

Egy kiállítás (display) akció árcsökkentés nélkül 30%-kal növeli a keresletet, és a sor megtartja a szokásos számlakedvezményt.

## Akciók, jóváírások, feltételek, sell-out (T08)

| Tábla | Sorok (seed 42) | Hogyan készül |
| --- | --- | --- |
| `fact_promo` | 1000 | Egyhetes akciók (hétfőtől vasárnapig) a kiskereskedelmi láncoknál; láncpárosonként legalább 6 hét szünettel, a termék életciklusán belül. Az akciós támogatás egységenként = mélység × listaár az akció első napján. |
| `fact_off_invoice` | 171 | Éves feltételek naptári évenként (az időszakra vágva): év végi bónusz, fizetési kedvezmény és marketingtámogatás a nettó számlázott érték (jóváírásokkal csökkentve) arányában; listázási díj minden év közben bevezetett termékre; 600 EUR kiállítási díj minden display akcióra. |
| `map_retailer_sku` | 157 | Minden lánc a saját hatjegyű cikkszámával kódolja a termékeinket (pl. „A482913”). |
| `fact_sell_out` | 15747 | Heti eladás láncpárosonként: a fogyasztói kereslet ugyanaz, mint ami a rendelést hajtja (Poisson), ezért hosszú távon a sell-out ≈ sell-in, hetente nem. Polcár = vevői ár × kiskereskedelmi árrés × 1,10 áfa, felfelé kerekítve ,x9 végződésre; árakciós héten a mélységgel csökken. |

**Jóváírások.** A számlasorok kb. 1%-ára később visszáru érkezik: egész kartonok, legfeljebb az eredeti mennyiség, az eredeti áron és kedvezménnyel, 7–28 nap múlva, munkanapon. Ha ez az időszak vége vagy a termék kivezetése utánra esne, nincs jóváírás.

**Akciós szokások** (`PROMO_PROFILES`):

| Vevő | Akció termékenként és évente | Mechanika |
| --- | --- | --- |
| Retailer A | 3,0 | 20% (60%), 25% (20%), display (20%) |
| Retailer B | 2,5 | 20% (70%), display (30%) |
| Retailer C | 4,0 | 30% (60%), 35% (40%) |
| Retailer D | 4,5 | 35% (70%), 40% (30%) |
| Retailer E | 3,0 | multibuy 3 = 2 (70%), 20% (30%) |

**Éves feltételek** (`TRADE_TERMS`, a nettó számlázott érték arányában):

| Vevő | Év végi bónusz | Fizetési kedvezmény | Marketingtámogatás | Listázási díj |
| --- | --- | --- | --- | --- |
| Retailer A | 3,0% | 2,0% | 1,0% | 2500 |
| Retailer B | 3,5% | 2,0% | 1,0% | 2000 |
| Retailer C | 6,0% | 3,0% | 2,0% | 3000 |
| Retailer D | 20,0% | 3,0% | 12,0% | 4000 |
| Retailer E | 4,0% | 2,0% | 1,5% | 1500 |
| Wholesaler W | 2,0% | 2,0% | – | – |
| Export Customer CH | – | 2,0% | – | – |
| Export Customer DE | 2,0% | 2,0% | – | – |

Retailer D a szándékosan rossz üzlet: a leggazdagabb feltételcsomag és a legmélyebb akciók miatt az önköltség és a feltételek után negatív a fedezete. Ezt a `truths.json` is kimondja, és több seeddel is teszt ellenőrzi.

### Beépített igazságok (`truths.json`)

Minden állításnak van egy Pythonban számolt értéke és egy DuckDB-lekérdezése a `core` sémán; a kettőnek egyeznie kell (`tests/simulator/test_truths.py`). Seed 42-vel 35 állítás van:

- sorszámok: számlasorok, jóváírások, hibás jóváírások (0);
- az áremelés napja és átlagos mértéke;
- vevőnként az első új árú számla napja, és a késleltetett átvezetés bevételkiesése EUR-ban;
- az akciók és az akciós sorok száma, a 20%-os akció mért hatása (a környező ±4 hét átlagához képest, medián);
- vevőnként a fedezet az önköltség és a számlán kívüli feltételek után, és a negatív fedezetű vevő(k) listája;
- a sell-out és a sell-in darabszámának aránya láncoknál, és hogy minden láncos cikkszám megfeleltethető.

Az állítások szövege magyar, és minden szám benne a kódból jön.

## Szándékos adathibák (T09)

A `simulate(config, defects=True)` a tiszta futás mellé egy „piszkos” másolatot is készít. A tiszta adat ettől nem változik: a hibák véletlen húzásai a legvégén jönnek. A piszkos másolat ugyanazok a szöveges szállítási fájlok, hat beoltott hibafajtával. Csak a nyers rétegbe töltődik (`load_core=False`), mert hibás adat nem kerülhet a `core`-ba. Mellé kerül a `defects.json`: minden hibához pontosan megadja, melyik táblában, melyik forrássoron és melyik szabálynak kell jeleznie.

| Hibafajta | Mi romlik el | Amit a minőségellenőrzésnek jeleznie kell |
| --- | --- | --- |
| Duplikált számlasor | egy számlasor kétszer szerepel az exportban (a másolat a fájl végén) | `DUP_FULL` mindkét soron |
| Hiányzó COGS | egy termék második önköltség-időszaka 28 nappal később indul | `SI_NO_COGS` a termék minden, a résbe eső során |
| Nem megfeleltethető láncos cikkszám | egy sell-out sor ismeretlen cikkszámot hordoz | `FK` azon a soron |
| Hibás negatív mennyiség számlán | egy számlasor mennyisége és összegei előjelhibásak | `SI_INVOICE_NOT_POSITIVE` |
| Hivatkozás nélküli jóváírás | egy jóváírásról hiányzik az eredeti számlasor | `SI_CREDIT_NO_REFERENCE` |
| Hibás pénznem | egy EUR-os vevő számlasorán CHF áll | `SI_CURRENCY_MISMATCH` |

Hibafajtánként 3 sor romlik el (`defects_per_type`); a duplikációnál ez 6 jelzés (eredeti és másolat). A hibás sorok egymástól függetlenek: soha nem jóváírt számlasor, nem a COGS-rés terméke, és mindegyiket csak egy hiba éri.

**Eredmény:** a T04 minőségellenőrzés négy különböző seeddel is pontosan a `defects.json` jelzéseit adja: a találati arány 100%, a téves riasztás 0. A szabályos jóváírásokra nem jelez. Seed 42-vel ez 39 jelzés.

## Paraméterek

Minden paraméter a `src/cri/simulator/config.py` `SimulatorConfig` osztályában van, a seeddel együtt. A termékkatalógus és a vevőlista rögzített bemenet. Véletlenszerű a bevezetési dátum, az ár eltérése, az áremelés mértéke, az önköltségarány, a költségnövekedés, a CHF-árfolyam, a választék, a kereslet, az akciós naptár, a jóváírások, a láncos cikkszámok és a piszkos másolat hibáinak helye. Minden véletlen érték egyetlen `numpy.random.Generator`-ból jön, rögzített sorrendben (ADR 0008).
