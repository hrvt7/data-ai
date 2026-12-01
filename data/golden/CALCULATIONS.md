# Aranyadatkészlet – kézi számítások

> **Állapot: Fruzsina ellenőrzésére vár.** Amíg a lap alján lévő jóváhagyás nincs kitöltve, a várt eredmények nem számítanak véglegesnek.
> Szabály (CLAUDE.md): az `expected/` mappa fájljait Fruzsina jóváhagyása nélkül senki nem módosíthatja – a Claude Code sem.

## Mire való

Ez az egyetlen hely a repóban, ahol a helyes eredmény **nem kódból** jön, hanem kézzel számoltuk. Ehhez mérjük később a core-betöltést (listaár, EUR-átváltás), a Metric Library számításait és a leckék ellenőrzőjét. Ha a kód eredménye eltér ettől, vagy a kód hibás, vagy az itteni szám – ilyenkor megállunk és tisztázzuk, a várt értéket nem igazítjuk a kódhoz.

## Az adatkészlet

Kitalált gyártó (Alpenkorn Foods), 2026 március–április, 12 számlasor. A nyers fájlok a `data/golden/` mappában vannak, pontosan a nyers réteg formátumában (minden érték szöveg).

| Mit tartalmaz | Hol |
| --- | --- |
| Listaár-emelés: S01 4,00 → 4,20 EUR, 2026-04-01-től | `dim_price_list.csv` |
| Akció: C01, S03, 2026-03-09–15, 20% kedvezmény (3,00 → 2,40) | `fact_promo.csv`, 3. sor |
| Egyedi vevői ár a listaár alatt: C02, S01, 3,90 | 4. sor |
| Késve átvezetett áremelés: C02, S01 áprilisban még 4,00 | 10. sor |
| Szabályos jóváírás: 10 db az 1. sorból | 6. sor |
| CHF-es számlák, két különböző havi árfolyammal | 7. és 12. sor |
| Számlán kívüli tétel: listázási díj, C02, S02, március, 300 EUR | `fact_off_invoice.csv` |

A vevők: C01 Retailer A (élelmiszer-kiskereskedelem, EUR), C02 Retailer B (diszkont, EUR), C03 Export Customer CH (CHF). A termékek: S01 Granola 500 g, S02 Granola 250 g, S03 Zabszelet 6×30 g.

| Termék | Listaár március | Listaár április | Önköltség |
| --- | --- | --- | --- |
| S01 | 4,00 | 4,20 | 2,20 |
| S02 | 2,40 | 2,40 | 1,40 |
| S03 | 3,00 | 3,00 | 1,60 |

Árfolyam (1 CHF = ? EUR): március 1,04; április 1,05. EUR mindig 1.

## Számítási szabályok

1. `bruttó = számlázott egységár × mennyiség` – **nem** listaárból (ADR 0007/A).
2. `nettó = bruttó − számlán szereplő kedvezmény`.
3. EUR-érték = eredeti összeg × a számla hónapjának árfolyama; ugyanígy a számlázott egységár (ADR 0007/C).
4. `listaár-eltérés egységre = listaár (EUR) − számlázott egységár (EUR)`; pozitív = listaár alatt számláztunk.
5. `listaár-eltérés összesen = listaár-eltérés egységre × mennyiség`. Jóváírásnál a mennyiség negatív, így az eltérés is visszafordul.
6. `önköltség = mennyiség × a számla napján érvényes egységnyi önköltség`; jóváírásnál negatív (az áru visszajön).
7. `bruttó fedezet = nettó (EUR) − önköltség`.
8. A számlán kívüli tétel abba a hónapba kerül, amelyre szól (a listázási díj teljes egészében márciusra).
9. Az akció `funding_per_unit_eur` értéke (0,60) **ugyanaz a kedvezmény**, amely már a 2,40-es számlaárban megjelenik, ezért nem vonjuk le még egyszer.
10. Hónap = a számla keltének hónapja.

## Soronként

| Sor | Vevő | Termék | Menny. | Egységár | Bruttó | Kedv. | Nettó | Pénznem | Listaár EUR | Egységár EUR | Eltérés/egys. | Árfolyam | Nettó EUR | Önköltség |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | C01 | S01 | 100 | 4,0000 | 400,00 | 20,00 | 380,00 | EUR | 4,0000 | 4,0000 | 0,0000 | 1 | 380,00 | 220,00 |
| 2 | C01 | S03 | 200 | 3,0000 | 600,00 | 30,00 | 570,00 | EUR | 3,0000 | 3,0000 | 0,0000 | 1 | 570,00 | 320,00 |
| 3 | C01 | S03 | 300 | 2,4000 | 720,00 | 0,00 | 720,00 | EUR | 3,0000 | 2,4000 | 0,6000 | 1 | 720,00 | 480,00 |
| 4 | C02 | S01 | 150 | 3,9000 | 585,00 | 0,00 | 585,00 | EUR | 4,0000 | 3,9000 | 0,1000 | 1 | 585,00 | 330,00 |
| 5 | C02 | S02 | 400 | 2,4000 | 960,00 | 48,00 | 912,00 | EUR | 2,4000 | 2,4000 | 0,0000 | 1 | 912,00 | 560,00 |
| 6 | C01 | S01 | −10 | 4,0000 | −40,00 | −2,00 | −38,00 | EUR | 4,0000 | 4,0000 | 0,0000 | 1 | −38,00 | −22,00 |
| 7 | C03 | S01 | 50 | 4,0000 | 200,00 | 0,00 | 200,00 | CHF | 4,0000 | 4,1600 | −0,1600 | 1,04 | 208,00 | 110,00 |
| 8 | C01 | S01 | 120 | 4,2000 | 504,00 | 25,20 | 478,80 | EUR | 4,2000 | 4,2000 | 0,0000 | 1 | 478,80 | 264,00 |
| 9 | C01 | S03 | 180 | 3,0000 | 540,00 | 27,00 | 513,00 | EUR | 3,0000 | 3,0000 | 0,0000 | 1 | 513,00 | 288,00 |
| 10 | C02 | S01 | 160 | 4,0000 | 640,00 | 0,00 | 640,00 | EUR | 4,2000 | 4,0000 | 0,2000 | 1 | 640,00 | 352,00 |
| 11 | C02 | S02 | 380 | 2,4000 | 912,00 | 45,60 | 866,40 | EUR | 2,4000 | 2,4000 | 0,0000 | 1 | 866,40 | 532,00 |
| 12 | C03 | S01 | 60 | 4,0000 | 240,00 | 0,00 | 240,00 | CHF | 4,2000 | 4,2000 | 0,0000 | 1,05 | 252,00 | 132,00 |

Részletek a nem triviális soroknál:

- **3. sor (akció):** listaár 3,00, 20% kedvezmény → 3,00 × 0,8 = 2,40. 300 × 2,40 = 720,00. Eltérés 3,00 − 2,40 = 0,60/db.
- **4. sor (egyedi ár):** 150 × 3,90 = 585,00. Eltérés 4,00 − 3,90 = 0,10/db.
- **6. sor (jóváírás):** az 1. sor 10 darabja, ugyanazon az áron és 5%-os kedvezménnyel: −10 × 4,00 = −40,00; kedvezmény −40,00 × 5% = −2,00; nettó −40,00 − (−2,00) = −38,00. Önköltség −10 × 2,20 = −22,00.
- **7. sor (CHF, március):** 50 × 4,00 CHF = 200,00 CHF. × 1,04 = 208,00 EUR. Egységár EUR-ban 4,00 × 1,04 = 4,16 – ez **a listaár (4,00) fölött** van: eltérés −0,16.
- **10. sor (késve átvezetett áremelés):** április 7-én már 4,20 a listaár, de 4,00-ért számláztunk: 160 × 4,00 = 640,00, eltérés 0,20/db.
- **12. sor (CHF, április):** 60 × 4,00 = 240,00 CHF × 1,05 = 252,00 EUR. 4,00 × 1,05 = 4,20 = a listaár, eltérés 0.

## Vevő × hónap összesítés (`expected/customer_month_summary.csv`)

| Vevő | Hónap | Sorok | Nettó EUR | Listaár-eltérés összesen | Önköltség | Bruttó fedezet | Számlán kívüli | Fedezet a számlán kívüli után |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C01 | 2026-03 | 1, 2, 3, 6 | 380 + 570 + 720 − 38 = **1 632,00** | 0,60 × 300 = **180,00** | 220 + 320 + 480 − 22 = **998,00** | **634,00** | 0 | **634,00** |
| C01 | 2026-04 | 8, 9 | 478,80 + 513,00 = **991,80** | **0,00** | 264 + 288 = **552,00** | **439,80** | 0 | **439,80** |
| C02 | 2026-03 | 4, 5 | 585 + 912 = **1 497,00** | 0,10 × 150 = **15,00** | 330 + 560 = **890,00** | **607,00** | 300,00 | **307,00** |
| C02 | 2026-04 | 10, 11 | 640 + 866,40 = **1 506,40** | 0,20 × 160 = **32,00** | 352 + 532 = **884,00** | **622,40** | 0 | **622,40** |
| C03 | 2026-03 | 7 | **208,00** | −0,16 × 50 = **−8,00** | **110,00** | **98,00** | 0 | **98,00** |
| C03 | 2026-04 | 12 | **252,00** | **0,00** | **132,00** | **120,00** | 0 | **120,00** |

Ellenőrző összeg: nettó EUR összesen 1 632 + 991,80 + 1 497 + 1 506,40 + 208 + 252 = **6 087,20**.

## Összeg eredeti pénznemben (`expected/net_by_original_currency.csv`)

Eltérő pénznemet nem adunk össze (ADR 0007/C):

- EUR: 1 632 + 991,80 + 1 497 + 1 506,40 = **5 627,20 EUR**
- CHF: 200 + 240 = **440,00 CHF**

Egyeztetés: 5 627,20 + 208 + 252 = 6 087,20 EUR – egyezik a fenti összesítéssel.

## Jóváírási egyenleg (`expected/credit_balance_by_line.csv`)

Az 1. sor: számlázva 100 db, jóváírva 10 db (6. sor), marad 90 db. A jóváírás nem haladja meg az eredetit, ezért szabályos.

## Jóváhagyás

A fenti számokat kézzel (számológéppel vagy Excelben, a kódtól függetlenül) ellenőriztem, és egyeznek az `expected/` mappa négy fájljával.

- [ ] `sell_in_enrichment.csv`
- [ ] `customer_month_summary.csv`
- [ ] `net_by_original_currency.csv`
- [ ] `credit_balance_by_line.csv`

Ellenőrizte: ______________________ Dátum: ______________
