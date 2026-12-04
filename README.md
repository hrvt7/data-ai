# data-ai – Commercial & Revenue Intelligence

Belső elemzői munkakörnyezet FMCG-gyártók árazási, akciós és profitabilitási elemzéséhez (Revenue Growth Management).
A Python-csomag neve `cri`. A tervekben a projekt munkaneve „ai-ba-workstation”, ez ugyanaz a repó.

**Alapelv:** minden számot determinisztikus, tesztelt kód állít elő (Python + DuckDB). Az AI később csak tervez, értelmez és tanít, számolni nem számol.

> **Állapot:** a Phase 0 (T01–T14) és a Phase 1 (W01–W19: webes felület, API, Metric Library, prémium riport, AI-értelmezés, Commercial Pulse, Metabase) kész, szintetikus adaton. Most a **Phase 2** fut: „valódi adaton is működjön” – feladatlista: [docs/phase-2-plan.md](docs/phase-2-plan.md), indoklás: [docs/audit-2026-12-04.md](docs/audit-2026-12-04.md). A Power BI-próba (T13) továbbra is nyitott.

## Dokumentáció

| Dokumentum | Mire való |
| --- | --- |
| [CLAUDE.md](CLAUDE.md) | Szabályok a Claude Code számára: cél, architektúra, determinisztikus számítás, AI-korlátok, tesztelés, Learning Mode |
| [docs/phase-2-plan.md](docs/phase-2-plan.md) | **Az aktuális feladatlista** (Phase 2) |
| [docs/audit-2026-12-04.md](docs/audit-2026-12-04.md) | Audit és fejlesztési terv (2026-12-04) |
| [docs/phase-0-plan.md](docs/phase-0-plan.md) | A Phase 0 feladatlistája (T01–T14) és állapota |
| [docs/phase-0-review.md](docs/phase-0-review.md) | A Phase 0 lezáró átnézése: mi kész, nyitott pontok, kockázatok |
| [docs/phase-1-web-architecture.md](docs/phase-1-web-architecture.md) | A Phase 1 terve és állapota (W01–W19, lezárva) |
| [docs/phase-1-plan.md](docs/phase-1-plan.md) | A Phase 1 korábbi tervezete; a feladatleírások a Phase 2-ben élnek tovább |
| [docs/learning.md](docs/learning.md) | Learning Mode: a leckeellenőrző használata, adatkészletek, lecke felépítése |
| [docs/spikes/powerbi-parquet.md](docs/spikes/powerbi-parquet.md) | T13: Power BI–Parquet próba lépései, döntési szabály, eredménylap |
| [docs/simulator.md](docs/simulator.md) | Az Alpenkorn Foods szimulátor: futtatás, kimenet, paraméterek |
| [docs/architecture.md](docs/architecture.md) | Rétegek, adatfolyam, adatmodell röviden |
| [docs/data-model.md](docs/data-model.md) | Mezőszótár: minden tábla és mező jelentése |
| [docs/operations.md](docs/operations.md) | Üzemeltetés a Hetzner-szerveren, csak VPN-en (ADR 0022) |
| [docs/workspace.md](docs/workspace.md) | Munkaterület és feldolgozási pipeline (feltöltés → minőség → core) |
| [docs/metrics.md](docs/metrics.md) | A Metric Library módszertana: árlépcső, PVM, akcióértékelés, bevételszivárgás |
| [docs/report.md](docs/report.md) | Net Revenue Check PDF-riport: tartalom, parancsok, jóváhagyás |
| [docs/frontend-architecture.md](docs/frontend-architecture.md) | Webes felület: oldalak, adatforrás-adapter, Vercel, API-integráció terve |
| [docs/adr/](docs/adr/README.md) | Döntési feljegyzések (ADR 0001–0022) |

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
uv run cri report data/generated/seed-42/clean --client "Alpenkorn Foods" --out riport
                                                   # Net Revenue Check: prémium fekvő riport + részletes
                                                   # melléklet, német + magyar (tervezet); Chrome kell hozzá
uv run cri pulse data/generated/seed-42/clean --client "Alpenkorn Foods" --month 2026-11 --out riport
                                                   # Commercial Pulse havi riport
```

---

## Webes felület (`frontend/`)

Next.js alapú belső felület a Python-motor eredményeihez (áttekintés, vevők, termékek, elemzések, adatimport, adatminőség). Alapból szintetikus demóadattal fut; helyben a motor API-jához kötve valódi feltöltést dolgoz fel.

```bash
cd frontend && npm install && npm run dev   # demó: http://localhost:3000

# motorral (két terminál):
uv run --group api cri serve                # http://127.0.0.1:8000
echo "NEXT_PUBLIC_CRI_API_URL=http://127.0.0.1:8000" > frontend/.env.local
cd frontend && npm run dev
```

AI-értelmezéshez (ADR 0017) a repó gyökerében egy `.env` fájl kell (nincs gitben):

```bash
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env   # a cri serve ebből olvassa
```

Vercel: Root Directory = `frontend`. Részletek: [docs/frontend-architecture.md](docs/frontend-architecture.md).

## Függőségi csoportok

| Csoport | Csomagok | Kinek kell |
| --- | --- | --- |
| `core` (fő függőségek) | duckdb, pandas, pandera, sqlglot, plotly, openpyxl, numpy (ADR 0008), pyyaml (ADR 0009), reportlab (ADR 0014), playwright (ADR 0016), anthropic (ADR 0017) | mindenkinek |
| `learn` | jupyterlab | a leckékhez (Fruzsina) |
| `dev` | pytest, hypothesis, ruff, httpx (API-tesztek) | fejlesztéshez és a CI-hoz |
| `api` | fastapi, uvicorn, python-multipart (ADR 0010) | a motor HTTP-API-jához (`cri serve`) |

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
├─ pyproject.toml        # függőségek, ruff- és pytest-beállítás, a `cri` parancs
├─ uv.lock               # rögzített verziók
├─ .python-version       # 3.13
├─ CLAUDE.md             # szabályok a Claude Code számára
├─ src/cri/              # a Python-csomag
│  ├─ cli.py             # a `cri` parancssor (generate, validate, powerbi-export, learn)
│  ├─ db.py              # adatbázis létrehozása és megnyitása
│  ├─ schema/            # ddl/raw és ddl/core: táblánként egy SQL-fájl; Pandera-szerződések
│  ├─ quality/           # szabálykódok és Markdown-hibalista
│  ├─ money.py           # pénznemhelyes összegzés
│  ├─ simulator/         # Alpenkorn Foods szimulátor, igazságok, szándékos hibák
│  ├─ learning/          # leckeellenőrző, adatkészletek, notebook-generátor
│  └─ powerbi.py         # Power BI-próba exportja (T13)
├─ data/
│  ├─ golden/            # kézzel számolt mini adatkészlet, expected/, piszkos ERP-export
│  └─ generated/         # szimulátor kimenete, lecke-adatbázisok – nincs gitben
├─ learning/
│  ├─ lessons/           # leckék (Markdown a forrás)
│  ├─ curriculum.yaml    # tanterv
│  └─ notebooks/         # generált notebookok – nincs gitben
├─ powerbi/spike/        # a Power BI-próba PBIP-projektje (T13)
├─ docs/                 # dokumentáció, adr/, spikes/
└─ tests/                # unit, golden, property, simulator, lessons
```

## Nyelvi szabály

Dokumentáció, leckék és felhasználói üzenetek magyarul; kód, változó-, függvény-, tábla- és mezőnevek, valamint commit üzenetek angolul.

## CI

A `.github/workflows/ci.yml` minden pushnál és pull requestnél lefuttatja a ruff ellenőrzéseit és a teszteket a rögzített (`uv sync --locked`) környezetben.
