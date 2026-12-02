# ADR 0014 – PDF-riport ReportLabbal, beágyazott IBM Plex betűkkel

- **Állapot:** Elfogadva (Ádám, 2026-12-02)
- **Dátum:** 2026-12-02
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)

## Kontextus

A *Net Revenue Check* (egyszeri, 3 hetes diagnózis) átadandó eredménye egy ügyfélnek szóló PDF-riport.
A CLAUDE.md eddig tiltotta a PDF-riportot kérés nélkül; Ádám 2026-12-02-én kérte („Pdf riport mehet”).
A riport az első piacon (Ausztria) németül megy az ügyfélnek, Fruzsina magyarul ellenőrzi.

Követelmények:

- minden szám a motorból jön (CLAUDE.md 4.1, ADR 0004); a riport csak formáz;
- ugyanabból az adatból bájtra azonos PDF (ellenőrizhetőség);
- a pénznem és az átváltás módja a riportban szerepel (CLAUDE.md 4.9);
- ügyfélnek semmi nem megy ki Fruzsina jóváhagyása nélkül (CLAUDE.md 5);
- Macen, Windowson és a CI-ben (Ubuntu) rendszerfüggőség nélkül fusson.

## Döntés

1. **Új függőség: `reportlab` (core).** Tiszta Python (BSD), a PDF-et és a diagramokat (vektoros) maga rajzolja. Függőségként behúzza a `pillow`-t.
2. **Betűk:** IBM Plex Sans (Regular, Medium, SemiBold) és IBM Plex Serif Medium, a csomagba ágyazva (`src/cri/report/fonts/`, SIL Open Font License, `OFL.txt`). A beépített PDF-betűk (Helvetica) nem ismerik az ő és ű betűt. A Plex számjegyei egyforma szélesek, így a táblázatok jobbra igazított számai egy oszlopban állnak.
3. **Felépítés:** `cri.report.model` számol (csak a meglévő metrikafüggvényeket hívja, `Decimal`-lal), `cri.report.texts` a német és magyar szöveget és a számformátumot adja, `cri.report.pdf` rajzol. A „Legfontosabb megállapítások” sablonszövegek kódból számolt értékekkel; AI nem ír bele.
4. **Determinizmus:** a ReportLab `invariant` módban fut (nincs időbélyeg és véletlen azonosító a PDF-ben); a riport dátuma bemenet. Teszt ellenőrzi, hogy két futás bájtra azonos.
5. **Jóváhagyás:** alapértelmezésben a riport minden oldalán „Entwurf – nicht freigegeben / Tervezet – nincs jóváhagyva” jelzés áll. A jelzés csak akkor tűnik el, ha a hívó megadja a jóváhagyó nevét (`--approved-by`, illetve `approved_by`); a név a fedőlapra kerül, a riport készítése a feltöltés naplójába.
6. **Kerekítés a riportban:** összegek egész euróra, arányok egy tizedesre, félig felfelé, egy helyen (`texts.money`, `texts.pct`). A számítás kerekítés nélküli `Decimal`-lal történik, ezért a táblázat soraiból összeadott érték egy-két euróval eltérhet a kiírt végösszegtől; ezt a riport módszertani oldala kimondja.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| WeasyPrint (HTML/CSS → PDF) | Macen Pango (brew), a CI-ben apt-csomagok kellenek; nehezebb telepítés Fruzsinának. |
| HTML-riport, PDF a böngésző nyomtatásával | Kézi lépés, nem ellenőrizhető bájtra, a tördelés böngészőfüggő. |
| fpdf2 | Kisebb csomag, de a táblázatok és a vektoros diagramok jóval több saját kódot igényelnének. |
| Plotly-ábrák képként (kaleido) | További nehéz függőség (Chromium); a ReportLab-ábra vektoros és determinisztikus. |

## Következmények

- Pozitív: egy paranccsal (`cri report`) és az API-ból (`/api/uploads/{id}/report`) is készül német és magyar PDF; a riport visszakövethető (run_id, kódverzió, adatidőszak a módszertani oldalon).
- Negatív / kockázat: a csomag ~0,85 MB betűfájllal nő. A ReportLab főverzió-váltása megváltoztathatja a PDF bájtjait; a determinizmus-teszt ezt jelezné.
- Teendő: a CLAUDE.md „Még nem létezik” listájáról a PDF-riport lekerül (Ádám frissíti, a #14-es PR mintájára).
