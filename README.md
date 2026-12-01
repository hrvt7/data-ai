# data-ai – Commercial & Revenue Intelligence

Belső elemzői munkakörnyezet FMCG-gyártók árazási, akciós és profitabilitási elemzéséhez (Revenue Growth Management).
A Python-csomag neve `cri`. A tervekben a projekt munkaneve „ai-ba-workstation”, ez ugyanaz a repó.

**Alapelv:** minden számot determinisztikus, tesztelt kód állít elő (Python + DuckDB). Az AI később csak tervez, értelmez és tanít, számolni nem számol.

> **Állapot:** Phase 0. Kész: T01 (repó és eszközlánc), T02 (CLAUDE.md és döntési feljegyzések), T03 (adatbázis-séma), T04 (adatminőség-ellenőrzés), T05 (aranyadatkészlet – Fruzsina ellenőrzésére vár), T06–T08 (szimulátor: dimenziók, számlasorok, akciók, feltételek, sell-out, beépített igazságok – a T08 paramétereit Fruzsina még átnézi), T09 (szándékos adathibák), T10 (leckeellenőrző és `cri` parancssor), T11–T12 (notebook-generátor, L01–L03 leckék – Fruzsina végigjátszására várnak). A Power BI-próba (T13) előkészítve, futtatásra vár; a lezárás a T14 feladatokban jönnek, egyenként.

## Dokumentáció

| Dokumentum | Mire való |
| --- | --- |
| [CLAUDE.md](CLAUDE.md) | Szabályok a Claude Code számára: cél, architektúra, determinisztikus számítás, AI-korlátok, tesztelés, Learning Mode |
| [docs/phase-0-plan.md](docs/phase-0-plan.md) | A Phase 0 feladatlistája (T01–T14) és állapota |
| [docs/learning.md](docs/learning.md) | Learning Mode: a leckeellenőrző használata, adatkészletek, lecke felépítése |
| [docs/spikes/powerbi-parquet.md](docs/spikes/powerbi-parquet.md) | T13: Power BI–Parquet próba lépései, döntési szabály, eredménylap |
| [docs/simulator.md](docs/simulator.md) | Az Alpenkorn Foods szimulátor: futtatás, kimenet, paraméterek |
| [docs/architecture.md](docs/architecture.md) | Rétegek, adatfolyam, adatmodell röviden |
| [docs/data-model.md](docs/data-model.md) | Mezőszótár: minden tábla és mező jelentése |
| [docs/adr/](docs/adr/README.md) | Döntési feljegyzések (ADR 0001–0009) |

---

## Környezet beállítása

### 1. Az uv telepítése (egyszer)

Az `uv` kezeli a Python-verziót, a virtuális környezetet és a csomagokat. Mást nem kell telepíteni.

- **macOS / Linux:**
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
- **Windows (PowerShell):**
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

Ellenőrzés: `uv --version`. Részletek: <https://docs.astral.sh/uv/getting-started/installation/>

### 2. A repó letöltése

```bash
git clone https://github.com/hrvt7/data-ai.git
cd data-ai
```

Ha nem szeretnél parancssori gitet használni, a GitHub Desktop is megfelel: *File → Clone repository → hrvt7/data-ai*.

### 3. A csomagok telepítése

```bash
uv sync
```

Ez automatikusan letölti a Python 3.13-at (ha még nincs a gépen), létrehozza a `.venv` mappát, és pontosan az `uv.lock`-ban rögzített verziókat telepíti. Alapból a `core` és a `dev` csoport kerül fel.

**Tanuláshoz (JupyterLab) is:**

```bash
uv sync --group learn
uv run jupyter lab
```

### 4. Ellenőrzés

```bash
uv run pytest                  # tesztek
uv run ruff check .            # kódellenőrzés (lint)
uv run ruff format --check .   # formázás ellenőrzése
```

Ha mind a három hiba nélkül lefut, a környezet rendben van.

### 5. Adat és leckék

```bash
uv run cri generate --seed 42 --with-defects       # Alpenkorn Foods adat: data/generated/seed-42/
uv run cri validate data/generated/seed-42/dirty   # adatminőségi hibalista
uv run cri learn check L01 valasz.sql              # lecke ellenőrzése
uv run cri learn hint L01 --level 1                # tipp
uv run cri learn build                             # notebookok: learning/notebooks/
uv run cri powerbi-export data/generated/seed-42/clean   # Power BI-próba fájljai (T13)
```

---

## Függőségi csoportok

| Csoport | Csomagok | Kinek kell |
| --- | --- | --- |
| `core` (fő függőségek) | duckdb, pandas, pandera, sqlglot, plotly, openpyxl, numpy (ADR 0008), pyyaml (ADR 0009) | mindenkinek |
| `learn` | jupyterlab | a leckékhez (Fruzsina) |
| `dev` | pytest, hypothesis, ruff | fejlesztéshez és a CI-hoz |

A pontos verziókat az `uv.lock` rögzíti. Új csomag csak döntési feljegyzéssel (ADR, `docs/adr/`) kerülhet be.

Csomag frissítése (csak tudatosan, tesztek után):

```bash
uv lock --upgrade-package <csomagnév>
uv run pytest
```

---

## Mappaszerkezet

```
data-ai/
├─ pyproject.toml        # függőségek, ruff- és pytest-beállítás
├─ uv.lock               # rögzített verziók
├─ .python-version       # 3.13
├─ src/cri/              # a Python-csomag
│  ├─ db.py              # adatbázis létrehozása és megnyitása
│  ├─ schema/            # ddl/raw és ddl/core: táblánként egy SQL-fájl (T03); Pandera (T04)
│  ├─ quality/           # szabálykódok és Markdown-hibalista (T04)
│  ├─ money.py           # pénznemhelyes összegzés (T04)
│  ├─ simulator/         # Alpenkorn Foods szimulátor (T06–T09)
│  └─ learning/          # leckeellenőrző, notebook-generátor (T10–T11)
├─ data/
│  ├─ golden/            # kézzel számolt mini adatkészlet, CALCULATIONS.md, expected/ (T05)
│  └─ generated/         # szimulátor kimenete – nincs gitben
├─ learning/lessons/     # leckék (T11–T12)
├─ CLAUDE.md            # szabályok a Claude Code számára
├─ docs/                # architecture.md, phase-0-plan.md, adr/
└─ tests/                # unit, golden, property, simulator, lessons
```

## Nyelvi szabály

Dokumentáció, leckék és felhasználói üzenetek magyarul; kód, változó-, függvény-, tábla- és mezőnevek, valamint commit üzenetek angolul.

## CI

A `.github/workflows/ci.yml` minden pushnál és pull requestnél lefuttatja a ruff ellenőrzéseit és a teszteket a rögzített (`uv sync --locked`) környezetben.
