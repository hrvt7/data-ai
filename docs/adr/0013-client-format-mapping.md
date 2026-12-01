# ADR 0013 – Ügyfélformátum hozzárendelése a CRI-sablonhoz

- **Állapot:** Javasolt (Ádám és Fruzsina jóváhagyására vár)
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina (jóváhagyás), Claude Code (javaslat)

## Kontextus

A Phase 1 csak a CRI-sablont fogadta (ADR 0011). A valódi ERP-exportok saját oszlopnevekkel, dátum- és számformátummal, kódokkal érkeznek, így minden szállítás kézi átalakítást kívánt. A `CLAUDE.md` 8. pontja szerint a nyers réteg az import pontos másolata.

## Döntés

1. **Hozzárendelés (mapping):** táblánként egy forrás (CSV-fájl vagy Excel-munkalap), oszloponként egy forrásoszlop vagy fix érték, a dátumformátum, a tizedesjel és a kódfordítás (például `RE` → `invoice`). Ügyfelenként mentjük, a következő szállításnál ez a javaslat.
2. **Mit tehet:** oszlopot nevez át, dátumot `YYYY-MM-DD`-re, számot pontos tizedesjelre egységesít, a megadott kódokat fordítja. **Mit nem tehet:** értéket nem számol, nem pótol, nem töröl. Hozzá nem rendelt oszlop üres marad (a minőségellenőrzés jelzi); a nem értelmezhető érték változatlanul megy tovább (a minőségellenőrzés az eredeti szöveggel jelzi).
3. **Visszakövethetőség:** az eredeti fájlok változatlanul tárolódnak (sha256-tal); a hozzárendelés a feltöltés mellé kerül (`mapping.json`); minden nyers sor az eredeti fájl (`fájl` vagy `fájl#munkalap`) nevét és az eredeti sorszámát kapja. A nyers réteg tehát „a hozzárendeléssel egységesített import”, az eredetivel soronként összekötve – ez a `CLAUDE.md` 8. pontjának pontosítása.
4. **Javaslat:** determinisztikus (normalizált fejlécnevek és rögzített magyar–német–angol szinonimalista), AI nélkül. Embernek kell megerősítenie a felületen.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Ügyfelenként kézzel írt átalakító szkript | Fejlesztő kell minden új ügyfélhez; Fruzsina nem tudja karbantartani. |
| AI-alapú oszlopfelismerés | Nem determinisztikus; ellentmond az ADR 0004-nek. A szinonimalista bővíthető. |
| Az eredeti szöveg a nyers rétegben, átalakítás csak a `core`-ba töltéskor | A minőségellenőrzés a nyers rétegen fut a sablon mezőnevein; a hibalista így a sablon mezőit és az eredeti sort is mutatja, ami Fruzsinának érthetőbb. |

## Következmények

- Pozitív: egy ügyfél formátumát egyszer kell beállítani; a teszt bizonyítja, hogy az eredmény azonos a sablonformátuméval.
- Negatív / kockázat: egy hibás hozzárendelés (rossz oszlop) szintaktikailag helyes, de rossz adatot adhat; ezért a felület mintaértékeket mutat, és a hozzárendelés minden feltöltésnél látható és naplózott.
- Teendő: a `CLAUDE.md` 8. pontjába egy mondat: „mapping esetén a nyers réteg a hozzárendeléssel egységesített import (ADR 0013)”.
