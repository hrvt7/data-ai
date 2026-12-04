# Adatmodell – mezőszótár

> Forrás: `src/cri/schema/ddl/{raw,core}/*.sql`. Ez a dokumentum írja le, mit jelent egy mező; hogy milyen szabály érvényes rá, azt a DDL és a Pandera-szerződések (T04) kényszerítik ki.
> A `tests/unit/test_db_schema.py` ellenőrzi, hogy minden `core` oszlop szerepel ebben a fájlban.
> Kapcsolódó döntés: [ADR 0007](adr/0007-data-handling-rules.md).

## Két réteg

| Réteg | Séma | Tartalom | Megkötések |
| --- | --- | --- | --- |
| Nyers | `raw` | Az import pontos másolata, **minden üzleti mező szövegként** (`VARCHAR`), duplikációkkal együtt | Csak a forrásmezők kötelezők |
| Validált | `core` | Ellenőrzött csillagséma, típusos mezőkkel, EUR-ra váltott értékekkel | Elsődleges és idegen kulcsok, NOT NULL, CHECK |

**Miért szöveg a nyers rétegben?** Ha egy ERP-exportban egy dátum vagy szám hibás (pl. `"31.02.2026"`, `"1.234,50"`), a típusos oszlop az egész importot megállítaná. Szövegként minden sor bekerül, és a minőségellenőrző (T04) sorszámmal együtt jelenti a hibát.

**A nyers réteg forrásmezői** (minden `raw` táblában, kötelezők):

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `source_file` | VARCHAR | A beolvasott fájl neve |
| `source_row` | BIGINT | Sorszám a forrásfájlban (fejléc nélkül, 1-től) |
| `file_sha256` | VARCHAR | A forrásfájl SHA-256 lenyomata – ebből derül ki, ha ugyanazt a fájlt kétszer töltötték be |
| `ingested_at` | TIMESTAMP | A betöltés időpontja |

A `raw` táblák neve és üzleti oszlopai megegyeznek a `core` táblákéval; a `core`-ban számolt mezők (EUR-értékek, listaár, árfolyam) a nyers rétegben nincsenek. A `dim_calendar`-nak nincs nyers táblája, mert nem importáljuk, hanem generáljuk.

## Általános szabályok

- **Pénzösszeg** `DECIMAL(18,2)`, **egységár** `DECIMAL(18,4)`, **árfolyam** `DECIMAL(18,6)`. Lebegőpontos típus pénzre nincs.
- **Pénznem** mindig háromjegyű ISO-kód nagybetűvel (`EUR`, `CHF`). Ahol nem áll külön pénznemmező, ott a mező neve `_eur`-ra végződik.
- **Kódértékek** angolul, kisbetűvel (`invoice`, `credit_note`, `grocery`); a magyar és német megnevezés a táblázatokban.
- Egy soron belüli szabály a DDL-ben (CHECK) él, több sort érintő szabály a Pandera-szerződésben (T04).

---

## Dimenziók

### `dim_calendar` – naptár

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `date_key` | DATE, PK | Nap |
| `iso_year` | SMALLINT | ISO-év (az év eleji/végi heteknél eltérhet a naptári évtől) |
| `iso_week` | SMALLINT | ISO-hét, 1–53 |
| `week_start` | DATE | Az ISO-hét hétfője; a sell-out ehhez a naphoz kötődik |
| `month` | SMALLINT | Hónap, 1–12 |
| `quarter` | SMALLINT | Negyedév, 1–4 |
| `year` | SMALLINT | Naptári év |
| `is_public_holiday_at` | BOOLEAN | Ausztriai munkaszüneti nap |

### `dim_product` – termék (SKU)

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `sku_id` | VARCHAR, PK | Saját cikkszám |
| `ean` | VARCHAR | Vonalkód (nem kötelező) |
| `sku_name` | VARCHAR | Termék megnevezése |
| `brand` | VARCHAR | Márka |
| `category` | VARCHAR | Kategória (pl. müzli/granola, gabonaszelet, növényi ital) |
| `segment` | VARCHAR | Alkategória |
| `pack_size_g` | INTEGER | Kiszerelés grammban vagy milliliterben, > 0 |
| `pack_type` | VARCHAR | Csomagolás típusa (zacskó, doboz, multipack …) |
| `price_tier` | VARCHAR | Árszint: `value` (belépő), `core` (fő), `premium` |
| `launch_date` | DATE | Bevezetés dátuma |
| `delist_date` | DATE | Kivezetés dátuma, ha van; nem lehet a bevezetés előtt |

### `dim_customer` – vevő

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `customer_id` | VARCHAR, PK | Vevőkód |
| `customer_name` | VARCHAR | Név (a szimulációban kitalált: Retailer A–E) |
| `retailer_group` | VARCHAR | Lánc vagy vállalatcsoport |
| `channel` | VARCHAR | Csatorna – lásd lent |
| `country` | VARCHAR | Ország, kétbetűs ISO-kód (`AT`, `CH`) |
| `invoice_currency` | VARCHAR | Számlázási pénznem |

| `channel` kód | Magyarul | Németül |
| --- | --- | --- |
| `grocery` | élelmiszer-kiskereskedelem | Lebensmitteleinzelhandel (LEH) |
| `discount` | diszkont | Diskont |
| `drugstore` | drogéria | Drogeriemarkt |
| `wholesale` | nagykereskedelem | Großhandel |
| `export` | export | Export |

### `dim_price_list` – listaár

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `sku_id` | VARCHAR, PK része, FK | Termék |
| `valid_from` | DATE, PK része | Érvényesség kezdete |
| `valid_to` | DATE | Érvényesség vége; üres = visszavonásig |
| `list_price_eur` | DECIMAL(18,4) | Listaár EUR-ban, > 0 |

Egy terméknek egy napon csak egy érvényes listaára lehet (több soros szabály, T04).

### `dim_fx_rate` – rögzített havi árfolyam

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `currency` | VARCHAR, PK része | Pénznem |
| `month` | DATE, PK része | A hónap első napja |
| `eur_per_unit` | DECIMAL(18,6) | 1 egység pénznem értéke EUR-ban; EUR-nál mindig 1 |
| `fx_rate_source` | VARCHAR | Honnan származik az árfolyam (pl. „EKB havi átlag”, a szimulációban „simulated”) |

Átváltás: `összeg_eur = összeg × eur_per_unit` a számla hónapjának árfolyamával.

### `map_retailer_sku` – láncok cikkszámának megfeleltetése

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `customer_id` | VARCHAR, PK része, FK | Lánc |
| `retailer_sku_code` | VARCHAR, PK része | A lánc saját cikkszáma |
| `sku_id` | VARCHAR, FK | A mi cikkszámunk |

---

## Ténytáblák

### `fact_sell_in` – számlasor

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `invoice_line_id` | BIGINT, PK | Számlasor azonosítója |
| `invoice_id` | VARCHAR | Számlaszám (több sor tartozhat hozzá) |
| `document_type` | VARCHAR | `invoice` (számla) vagy `credit_note` (jóváírás) |
| `reference_invoice_line_id` | BIGINT, FK | Jóváírásnál az eredeti számlasor; számlánál üres |
| `invoice_date` | DATE, FK | Számla kelte |
| `customer_id` | VARCHAR, FK | Vevő |
| `sku_id` | VARCHAR, FK | Termék |
| `quantity_units` | INTEGER | Mennyiség; számlán > 0, jóváírásnál < 0 |
| `invoice_unit_price` | DECIMAL(18,4) | **Tényleges számlázott egységár** a számla pénznemében, > 0 |
| `gross_amount` | DECIMAL(18,2) | `invoice_unit_price × quantity_units` (0,005 tűréssel) |
| `on_invoice_discount` | DECIMAL(18,2) | Számlán szereplő kedvezmény; előjele a bruttóéval egyezik, abszolút értéke nem nagyobb |
| `net_invoice_amount` | DECIMAL(18,2) | `gross_amount − on_invoice_discount` |
| `currency` | VARCHAR | A számla pénzneme |
| `promo_id` | VARCHAR, FK | Akció, ha a sor akcióhoz tartozik |
| `list_price_eur` | DECIMAL(18,4) | A számla napján érvényes listaár (betöltéskor kerül ide) |
| `invoice_unit_price_eur` | DECIMAL(18,4) | A számlázott egységár EUR-ban |
| `list_price_variance_eur` | DECIMAL(18,4) | `list_price_eur − invoice_unit_price_eur`; pozitív = listaár alatt számláztunk |
| `gross_amount_eur` | DECIMAL(18,2) | Bruttó EUR-ban |
| `on_invoice_discount_eur` | DECIMAL(18,2) | Kedvezmény EUR-ban |
| `net_invoice_amount_eur` | DECIMAL(18,2) | Nettó EUR-ban |
| `fx_rate_used` | DECIMAL(18,6) | Az alkalmazott árfolyam; EUR-nál 1 |
| `fx_rate_source` | VARCHAR | Az árfolyam forrása |

**Jóváírás (ADR 0007/D).** Szabályos: `credit_note`, negatív mennyiség, létező eredeti sorra hivatkozik. Hiba: negatív mennyiség számlán, hivatkozás nélküli jóváírás. Hogy a jóváírás nem haladja meg az eredeti mennyiséget, az több soros szabály (T04).

### `fact_off_invoice` – számlán kívüli feltételek

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `off_invoice_id` | VARCHAR, PK | Azonosító |
| `customer_id` | VARCHAR, FK | Vevő |
| `term_type` | VARCHAR | Feltétel típusa – lásd lent |
| `period_start` | DATE | Az időszak kezdete |
| `period_end` | DATE | Az időszak vége |
| `amount` | DECIMAL(18,2) | Összeg az eredeti pénznemben; a gyártónak költség, ezért ≥ 0 |
| `currency` | VARCHAR | Pénznem |
| `amount_eur` | DECIMAL(18,2) | Összeg EUR-ban |
| `fx_rate_used` | DECIMAL(18,6) | Alkalmazott árfolyam |
| `fx_rate_source` | VARCHAR | Az árfolyam forrása |
| `allocation_basis` | VARCHAR | Hogyan osztjuk szét: `net_invoice` (nettó számlaérték arányában), `units` (mennyiség arányában), `sku_specific` (egy termékre) |
| `sku_id` | VARCHAR, FK | Termék; `sku_specific` esetén kötelező |

| `term_type` kód | Magyarul | Németül |
| --- | --- | --- |
| `annual_bonus` | éves bónusz | Jahresbonus |
| `listing_fee` | listázási díj | Listungsgebühr |
| `marketing_support` | marketingtámogatás | Werbekostenzuschuss (WKZ) |
| `payment_discount` | fizetési (skontó) kedvezmény | Skonto |

### `fact_promo` – akció

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `promo_id` | VARCHAR, PK | Akció azonosító |
| `customer_id` | VARCHAR, FK | Lánc |
| `sku_id` | VARCHAR, FK | Termék |
| `start_date` | DATE | Kezdet |
| `end_date` | DATE | Vég (nem korábbi a kezdetnél) |
| `mechanic` | VARCHAR | `pct_off` (százalékos kedvezmény), `multibuy` (pl. 2+1), `display` (kihelyezés árcsökkentés nélkül) |
| `depth_pct` | DECIMAL(5,4) | Kedvezmény mélysége 0 és 0,6 között (0,25 = 25%) |
| `funding_per_unit_eur` | DECIMAL(18,4) | A gyártó által finanszírozott összeg egységenként |

### `fact_sell_out` – lánc eladási adat

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `customer_id` | VARCHAR, PK része | Lánc |
| `retailer_sku_code` | VARCHAR, PK része | A lánc saját cikkszáma (megfeleltetés: `map_retailer_sku`) |
| `week_start` | DATE, PK része, FK | A hét hétfője |
| `units_sold` | INTEGER | Eladott darab, ≥ 0 |
| `sales_value_eur` | DECIMAL(18,2) | Eladási érték EUR-ban |
| `avg_shelf_price_eur` | DECIMAL(18,4) | Átlagos polci ár; ha nem volt eladás, üres |
| `promo_flag` | BOOLEAN | Akciós hét volt-e |

### `fact_cogs` – önköltség

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `sku_id` | VARCHAR, PK része, FK | Termék |
| `valid_from` | DATE, PK része | Érvényesség kezdete |
| `valid_to` | DATE | Érvényesség vége; üres = visszavonásig |
| `cogs_per_unit_eur` | DECIMAL(18,4) | Önköltség egységenként EUR-ban, > 0 |

## Betöltési napló

### `load_log` – a validált rétegből kimaradt sorok (ADR 0021)

A nyers réteg sosem változik; ez a tábla mondja meg, melyik nyers sor maradt ki a `core`-ból, és miért. Soronként és okonként egy bejegyzés. Hibátlan feltöltésnél üres.

| Mező | Típus | Jelentés |
| --- | --- | --- |
| `table_name` | VARCHAR | A nyers tábla neve (pl. `fact_sell_in`) |
| `source_file` | VARCHAR | A forrásfájl (Excelnél `fájl#munkalap`), mint a nyers rétegben |
| `source_row` | BIGINT | A sor száma a forrásfájlban |
| `action` | VARCHAR | Mi történt a sorral; ma csak `quarantined` |
| `rule_id` | VARCHAR | A minőségi szabály kódja, vagy `REF_QUARANTINED`, ha a sor egy karanténba került sorra hivatkozik (jóváírás az eredeti számlasorra, számlasor az akcióra) |
| `reason_hu` | VARCHAR | Az ok magyarul, ahogy a hibalistában is szerepel |

---

## Több soros szabályok (T04, Pandera)

Megvalósítás: `src/cri/schema/contracts.py`, szabálykódok és magyar üzenetek: `src/cri/quality/rules.py`. A minőségellenőrző a **nyers réteg szöveges adatán** fut, két lépésben:

1. **Szigorú beolvasás** a DDL-ben megadott típusra: dátum csak `ÉÉÉÉ-HH-NN`, szám csak tizedesponttal és ezres elválasztó nélkül (`1234.50`), logikai érték csak `true`/`false`, pénznem és ország nagybetűs kóddal. A be nem olvasható értéket egyszer jelzi (`FMT_*`), a további szabályok azt a cellát hiányzónak tekintik – így egy hibás cella egy hibát ad, nem lavinát.
2. **Szabályok** soronként, sorok között és táblák között. Egy szabály csak akkor fut, ha az előfeltétele teljesül: ismeretlen terméknél nem keresünk listaárat, hibás pénznemkódnál nem keresünk árfolyamot.

A bruttó és nettó összegek ellenőrzése 0,005-ös tűréssel történik (fél cent), a lebegőpontos számábrázolás miatt 10⁻⁶ ráhagyással.

Ezeket a DDL nem tudja kikényszeríteni, ezért a minőségellenőrző feladata:

- duplikáció a nyers rétegben: teljes duplikátum, illetve azonos üzleti kulcs eltérő értékkel;
- jóváírás nem haladja meg az eredeti számlasor mennyiségét (több jóváírás együtt sem);
- listaár- és COGS-időszakok nem fedik egymást, és minden számlanapra van érvényes listaár;
- minden számlához van árfolyam a számla pénznemére és hónapjára, és a számla pénzneme egyezik a vevő számlázási pénznemével;
- eltérő pénznemű összegek közvetlenül nem adhatók össze: ezt a `cri.money` modul `total` függvénye hibával megakadályozza.
