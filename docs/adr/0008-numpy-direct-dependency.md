# ADR 0008 – numpy közvetlen függőségként a szimulátor véletlengenerátorához

- **Állapot:** Elfogadva (Ádám, 2026-12-01, a Phase 0 lezárásával)
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)

## Kontextus

A `CLAUDE.md` 4.2. pontja előírja, hogy a szimulátor minden véletlen eleme egyetlen `numpy.random.Generator`-ból jöjjön, fix seeddel. A numpy eddig csak a pandas függőségeként volt telepítve. Ha a kód közvetlenül importál egy csomagot, amelyet a `pyproject.toml` nem nevez meg, akkor egy pandas-frissítés csendben eltávolíthatja vagy lecserélheti alóla.

## Döntés

A numpy közvetlen függőség lesz (`numpy>=2.5.5`, a `core` csoportban). Új csomag nem kerül a környezetbe: az `uv.lock` csomaglistája nem változik, csak a numpy közvetlen függőségként jelenik meg benne.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| A numpy importálása deklarálás nélkül | A pandas átmeneti függőségére építene; egy frissítés csendben eltörheti. |
| A Python saját `random` modulja | Ütközik a `CLAUDE.md` 4.2. pontjával, és kevesebb eloszlást kínál. |

## Következmények

- Pozitív: a szimulátor véletlenforrása rögzített és dokumentált; azonos seed azonos kimenetet ad.
- Negatív / kockázat: nincs új kockázat, a csomag már eddig is telepítve volt.
- Mit kell ezért másképp csinálni a kódban vagy a folyamatban: véletlenszámot csak a szimulátor konfigurációjában létrehozott `Generator` adhat. Elvetés esetén a `pyproject.toml`-ból egy sort kell törölni.
