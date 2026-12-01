"""Lesson datasets (T10): read-only DuckDB databases the lessons run against.

- ``golden``: the hand-checked golden dataset (``data/golden``, T05), with the
  simulator calendar so that it loads into the core schema.
- ``alpenkorn``: the full simulator run with the default configuration (seed 42).
- ``golden_dirty``: the golden dataset, but its invoice lines come from the dirty ERP
  export ``data/golden/erp_export_dirty.xlsx`` (duplicates, T12). Only the raw layer
  is loaded: defective data never enters core.

Each database is built once into a cache folder (``data/generated/lessons/``, not in
git) under a name that includes a hash of its inputs, so a changed input gives a new
database and an old one is never reused by mistake.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import duckdb
import pandas as pd

import cri
from cri.schema.contracts import RAW_TABLES
from cri.simulator.config import SimulatorConfig
from cri.simulator.dims import generate_dimensions
from cri.simulator.output import DATABASE_NAME, write_run

__all__ = ["DATASETS", "connect_readonly", "dataset_path", "project_root"]

DATASETS: tuple[str, ...] = ("golden", "alpenkorn", "golden_dirty")
DIRTY_EXPORT = "erp_export_dirty.xlsx"


def project_root() -> Path:
    """The repository root: ``CRI_PROJECT_ROOT`` or the nearest folder (upwards from
    the working directory) that has ``pyproject.toml`` and ``data/golden``."""
    if os.environ.get("CRI_PROJECT_ROOT"):
        return Path(os.environ["CRI_PROJECT_ROOT"])
    for folder in (Path.cwd(), *Path.cwd().parents):
        if (folder / "pyproject.toml").is_file() and (folder / "data" / "golden").is_dir():
            return folder
    raise FileNotFoundError(
        "Nem találom a projekt mappáját. Indítsd a parancsot a projekt mappájából, "
        "vagy állítsd be a CRI_PROJECT_ROOT környezeti változót."
    )


def _golden_tables(root: Path, dirty: bool = False) -> tuple[dict[str, pd.DataFrame], str]:
    golden = root / "data" / "golden"
    digest = hashlib.sha256()
    tables = {}
    for table in RAW_TABLES:
        path = golden / f"{table}.csv"
        digest.update(path.read_bytes())
        tables[table] = pd.read_csv(path, dtype=str, keep_default_na=False)
    if dirty:
        export = golden / DIRTY_EXPORT
        digest.update(export.read_bytes())
        tables["fact_sell_in"] = pd.read_excel(
            export, sheet_name="fact_sell_in", dtype=str, keep_default_na=False
        )
    tables["dim_calendar"] = generate_dimensions(SimulatorConfig())["dim_calendar"]
    return tables, digest.hexdigest()[:12]


def dataset_path(name: str, cache_dir: Path | None = None) -> Path:
    """Path of the dataset's DuckDB file; built on first use."""
    if name not in DATASETS:
        raise ValueError(f"Ismeretlen adatkészlet: {name}. Lehetséges: {', '.join(DATASETS)}")
    cache = cache_dir or project_root() / "data" / "generated" / "lessons"
    config = SimulatorConfig()
    if name in ("golden", "golden_dirty"):
        tables, digest = _golden_tables(project_root(), dirty=name == "golden_dirty")
    else:
        tables, digest = {}, hashlib.sha256(repr(config).encode()).hexdigest()[:12]
    folder = cache / f"{name}-{cri.__version__}-{digest}"
    database = folder / DATABASE_NAME
    if not database.is_file():
        truths = None
        if name == "alpenkorn":
            from cri.simulator.run import simulate  # heavy: only when building

            run = simulate(config)
            tables, truths = run.tables, run.truths
        temporary = cache / f".{folder.name}.tmp-{os.getpid()}"
        write_run(tables, config, temporary, truths, load_core=name != "golden_dirty")
        temporary.rename(folder)  # the folder appears complete or not at all
    return database


def connect_readonly(path: Path) -> duckdb.DuckDBPyConnection:
    """Read-only connection for lesson queries: no writes, no file access, core schema
    first on the search path, configuration locked."""
    con = duckdb.connect(str(path), read_only=True, config={"enable_external_access": "false"})
    con.execute("SET search_path = 'core'")
    con.execute("SET lock_configuration = true")
    return con
