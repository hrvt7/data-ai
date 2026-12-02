# ADR 0016 – Prémium fekvő riport HTML-ből, Chromiummal nyomtatva

- **Állapot:** Elfogadva (Ádám, 2026-12-02)
- **Dátum:** 2026-12-02
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)
- **Kiegészíti:** ADR 0014 (a ReportLab-riport részletes mellékletként megmarad)

## Kontextus

A Net Revenue Check többezer eurós diagnózis. Az ADR 0014 szerinti álló riport pontos, de belső jelentés jellegű. Ádám prémium, vezetőségnek szóló anyagot kért, a jóváhagyott látványterv alapján: fekvő 16:9-es oldalak, akciócímek, RGM-ábrák (árszóródás, vevői mátrix, akciógörbe), akcióterv, vevői adatlap.

## Döntés

1. **A prémium riport HTML-ből készül** (`cri.report.premium`). A HTML a bemenetek tiszta függvénye: nincs benne óra és véletlen elem. A betűk (Newsreader, Instrument Sans, SIL OFL) adat-URI-ként vannak beágyazva, így a HTML önálló.
2. **Nyomtatás Playwrighttal** (új core függőség: `playwright`). Sorrend: a Playwright saját Chromiuma, utána egy telepített Google Chrome, végül Microsoft Edge. Egy Chrome-os Macen vagy Windowson így nem kell külön letöltés. Ha egyik sincs, magyar hibaüzenet jelzi a teendőt; az API ilyenkor 503-at ad.
3. **Ellenőrzés:** a tesztek a HTML-t vizsgálják (determinizmus, a motor számai az akciócímekben, státuszjelzések). A PDF-et Chromiummal renderelik; a CI telepíti a böngészőt. A demó-PDF mellett az a HTML-ujjlenyomat (SHA-256) is a repóban van, amelyből nyomtattuk, mert a Chrome bájtjai böngészőverziónként eltérnek.
4. **Két riport:** a prémium fekvő riport a fő átadandó; a ReportLabos álló riport „részletes melléklet” a teljes táblákkal (`kind=detail`).
5. **Akciócímek:** rögzített szabályokkal, a motor számaiból készülnek. Az AI-értelmezés (ADR 0017) később ajánlhat helyettük mást, Fruzsina jóváhagyásával.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Csak ReportLab | A prémium tipográfia és az összetett ábrák sokkal több saját kódot igényelnének. |
| WeasyPrint | Rendszerkönyvtárak (Pango) kellenek; a CSS-támogatás szűkebb (változó betűk, grid). |
| Plotly-képek (kaleido) | Szintén Chromiumot indít, és az ábrák nem illeszkednének az oldal tipográfiájához. |

## Következmények

- Pozitív: vezetőségi szintű, kivetíthető riport; a látványterv bármikor módosítható CSS-ben.
- Negatív: a PDF-hez böngésző kell; a Chrome PDF-bájtjai gépenként eltérnek (a teszt ezért a HTML-t vizsgálja). A `playwright` csomag kb. 40 MB.
- Teendő: Fruzsina gépén Chrome vagy Edge legyen telepítve (Windowson az Edge alapból megvan).
