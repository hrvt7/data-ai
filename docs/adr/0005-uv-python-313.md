# ADR 0005 – uv és Python 3.13, rögzített függőségekkel

- **Állapot:** Elfogadva
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina

## Kontextus

Két ember, két különböző gép (macOS, illetve Windows), és egy CI-környezet. Ugyanazoknak a számoknak minden gépen ugyanúgy kell kijönniük, ezért a csomagverzióknak egyezniük kell. Fruzsina kezdő, ezért a beállításnak egyszerűnek kell lennie.

## Döntés

**uv** kezeli a Python-verziót (`.python-version`: 3.13), a virtuális környezetet és a függőségeket. A verziókat az `uv.lock` rögzíti; a CI `uv sync --locked`-dal telepít. Három csoport: fő függőségek (`core`), `learn` (JupyterLab), `dev` (pytest, hypothesis, ruff). Linter és formázó: ruff.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| pip + venv + pip-tools | Három eszköz, a Python-verziót nem kezeli. |
| Poetry | Lassabb, Python-verziót nem telepít. |
| conda | Nehezebb, a PyPI-csomagokkal keveredve nehezen reprodukálható. |

## Következmények

- Új függőség csak ADR-rel kerülhet be.
- Csomagfrissítés csak tudatosan (`uv lock --upgrade-package …`), külön commitban, teljes tesztfutással; a gyorsan változó csomagok (DuckDB, SQLGlot) miatt havonta legfeljebb egyszer.
