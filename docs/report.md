# Net Revenue Check – PDF-riport

Két riport készül, mindkettő németül és magyarul:

- **Prémium fekvő riport** (ADR 0016, `cri.report.premium`): a vezetőségnek szóló fő anyag, 16:9-es oldalakkal. Tartalma: borító; vezetői összefoglaló a visszanyerhető összeggel (W16) és a beavatkozási pontokkal; árlépcső; vevői mátrix; árszóródás a legnagyobb árbevételű terméknél; akciógörbe; áremelés-átvezetés; árbevétel-híd; akcióterv javasolt felelőssel és határidővel; vevői adatlap a legalacsonyabb fedezetű vevőről; módszertan. Minden oldal címe akciócím: rögzített szabály a motor számaiból. HTML-ből készül, Chromiummal (Chrome vagy Edge is jó) nyomtatva.
- **Részletes melléklet** (ADR 0014, az alábbi fejezetek): álló riport a teljes táblákkal.

A 3 hetes *Net Revenue Check* diagnózis zárójelentése. A riport a Python-motor számait formázza, saját számítása nincs (ADR 0004, ADR 0014). Németül megy az ügyfélnek, magyarul Fruzsina ellenőrzi; a két változat tartalma azonos.

## Tartalom

| # | Fejezet | Forrás a motorban |
| --- | --- | --- |
| – | Fedőlap: ügyfél, időszak, adatállomány, dátum, tartalomjegyzék, tervezet/jóváhagyás | – |
| 01 | Összefoglaló: négy fő szám és a legfontosabb megállapítások | az alábbiak |
| 02 | Árlépcső (ábra és táblázat) | `cri.metrics.waterfall.price_waterfall` |
| 03 | Vevői profitabilitás (táblázat és fedezetihányad-ábra) | `customer_profitability` |
| 04 | Árbevétel-híd: ár, volumen, mix, a legnagyobb változások | `cri.metrics.pvm.pvm`, az első elérhető összevetés (alapesetben utolsó 12 hónap az előző 12-höz) |
| 05 | Akcióértékelés mechanika és mélység szerint | `cri.metrics.promo` |
| 06 | Listaár-emelések átvezetése vevőnként | `cri.metrics.leakage` |
| 07 | Adatok és módszertan: adatalap, pénznem és árfolyamforrás, kerekítés, futásazonosító | – |

A **megállapítások** szabályok: mindegyik egy kulcs és a kiszámolt értékek (`cri.report.model.Finding`), a mondatot a `cri.report.texts` sablonja írja meg. AI nem fogalmaz és nem értékel bele. Szabályok: különbség a listaártól a nettó-nettóig; a legalacsonyabb (vagy negatív) fedezeti hányadú vevő; késve átvezetett áremelések; megtérült akciók; az árbevétel-híd legnagyobb tényezője.

## Kerekítés

A számítás kerekítés nélküli `Decimal`. A riport az összegeket egész euróra, az arányokat egy tizedesre kerekíti (félig felfelé), egy helyen (`texts.money`, `texts.pct`). Emiatt a táblázat sorainak összege néhány euróval eltérhet a kiírt végösszegtől; ezt a módszertani oldal is kimondja.

## Jóváhagyás

Jóváhagyó neve nélkül a riport **tervezet**: a fedőlapon és minden oldal fejlécén piros „ENTWURF – nicht freigegeben / TERVEZET – nincs jóváhagyva” jelzés áll. Ügyfélnek csak Fruzsina jóváhagyása után mehet ki; ekkor a nevét kell megadni, és a fejléc „Freigegeben von … / Jóváhagyta: …” lesz. Az API minden riportkészítést beír a feltöltés naplójába.

## Használat

Parancssor (futási mappa vagy `.duckdb` fájl betöltött core réteggel; `--kind premium|detail|all`, alapból mindkettő):

```bash
uv run cri report data/generated/seed-42/clean --client "Alpenkorn Foods" --out riport
uv run cri report workspace/clients/cl-00001/uploads/up-00002/cri.duckdb \
    --client "Ügyfél Kft." --lang de --label "2026 Q3" --approved-by "Fruzsina"
```

API (csak `ready` állapotú feltöltésből, ADR 0011):

```
GET /api/uploads/{upload_id}/report?lang=de|hu&kind=premium|detail[&approved_by=Név]   → application/pdf
```

Webes felület: **Riportok** oldal. Motorral a kész feltöltések közül lehet választani; demó módban a szintetikus Alpenkorn-riport tölthető le (`frontend/public/demo/`, a `cri frontend-demo` készíti; teszt ellenőrzi, hogy a kicsomagolt tartalma azonos egy friss riportéval, mert a tömörített bájtok gépenként eltérhetnek).

## Ellenőrzés

`tests/report/`: a riport végösszegei egyeznek az aranyadatkészlet kézzel ellenőrzött eredményeivel; minden lépcső a motor mértéke; a PVM-híd zárul; a megállapítások a motor értékeit hordozzák; üres core réteg hibát ad; a német és magyar számformátum; a PDF két futásból bájtra azonos; a tervezetjelzés csak jóváhagyóval tűnik el.
