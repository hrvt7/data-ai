# ADR 0009 – PyYAML a lecke- és haladásfájlokhoz

- **Állapot:** Elfogadva (Ádám, 2026-12-01, a Phase 0 lezárásával)
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat)

## Kontextus

A `CLAUDE.md` 7. pontja szerint minden leckéhez `exercise.yaml` tartozik (feladat, adatkészlet, összevetési szabályok, tippek), az eredményeket pedig a `learning/progress.yaml` gyűjti. A leckeellenőrzőnek (T10) ezeket olvasnia és írnia kell. A PyYAML eddig csak a JupyterLab függőségeként, a `learn` csoportban volt jelen, ezért a CI-ben és a `core` telepítésben nem volt elérhető.

## Döntés

A PyYAML közvetlen függőség lesz (`pyyaml>=6.0.4`, a `core` csoportban). Csak `yaml.safe_load` és `yaml.safe_dump` használható. Új csomag nem kerül a környezetbe: az `uv.lock` csomaglistája nem változik, csak a PyYAML közvetlen függőségként jelenik meg benne.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| TOML (`tomllib`, beépített) | Nem kell hozzá új csomag, de eltér a `CLAUDE.md`-ben rögzített fájlnevektől, és írni nem tud. |
| Saját, egyszerűsített YAML-olvasó | Törékeny, és a tippek többsoros szövegét nem kezelné jól. |
| JSON | Kezdőnek nehezebben olvasható és szerkeszthető. |

## Következmények

- Pozitív: a lecke- és haladásfájlok a `CLAUDE.md` szerint YAML-ban maradnak, olvashatóak és kézzel szerkeszthetők.
- Negatív / kockázat: nincs új kockázat; `safe_load` mellett YAML-ból nem futhat kód.
- Mit kell ezért másképp csinálni a kódban vagy a folyamatban: elvetés esetén a `pyproject.toml`-ból egy sort kell törölni, és a lecke- és haladásfájlokat más formátumra kell átállítani.
