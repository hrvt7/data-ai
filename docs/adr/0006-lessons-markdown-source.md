# ADR 0006 – A leckék forrása Markdown, a notebook generált

- **Állapot:** Elfogadva
- **Dátum:** 2026-12-01
- **Döntéshozók:** Ádám, Fruzsina

## Kontextus

A Learning Mode leckéit Fruzsina JupyterLabban használja. A `.ipynb` fájlok JSON-ok, kimenetekkel együtt nehezen olvashatók gitben, és a változásaik nehezen nézhetők át. A leckéknek automatikusan ellenőrizhetőnek és tesztelhetőnek kell lenniük.

## Döntés

Egy lecke egy mappa: `lesson.md` (forrás), `example.sql|py`, `exercise.yaml`, `expected.csv`, `solution.sql|py`. **A notebookot egy saját szkript generálja** a Markdownból az `nbformat` csomaggal (a JupyterLab függősége, nem új csomag); a generált notebook nincs gitben. A helyes eredmény a kézzel ellenőrzött aranyadatból jön.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Notebook a forrás, gitben | Olvashatatlan diffek, a kimenetek bekerülnek. |
| Jupytext | Új függőség, ugyanazt a saját szkript is elvégzi. |

## Következmények

- A `tests/lessons/` tesztek a Markdownból és a mellékelt fájlokból dolgoznak, notebook nélkül.
- Fruzsina saját megoldásai a `progress.yaml`-ba kerülnek, nem a lecke mappájába.
