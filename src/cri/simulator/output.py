"""Write a simulator run to disk (T06): delivery CSVs, DuckDB and Parquet.

A run directory looks like this::

    <out_dir>/
    ├─ delivery/<table>.csv    text files as a client would send them (raw layer input)
    ├─ alpenkorn.duckdb        raw schema (text + lineage) and core schema (typed)
    ├─ parquet/<table>.parquet typed core tables, for Power BI and analysis
    ├─ truths.json             built-in truths with a checking query each (T08)
    ├─ defects.json            dirty copy only: injected defects and expected findings (T09)
    └─ manifest.json           seed, parameters, code version, file hashes, row counts

The raw layer is loaded exactly like an import (ADR 0007/B): text values with
``source_file``, ``source_row``, ``file_sha256`` and ``ingested_at``. The simulator's
own data is error-free by construction, so it is also loaded into the core schema by
a plain type cast (``cri.load``); the core constraints then act as a second check.
Client data goes through the same loader, but only when it has no quality finding
(ADR 0011).

Every file except the DuckDB database is byte-identical for the same configuration.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import pandas as pd

import cri
from cri import db
from cri.load import insert_raw, raw_columns, to_text
from cri.load import load_core as load_core_tables
from cri.load import text_value as _text
from cri.schema.contracts import RAW_TABLES
from cri.simulator.config import SimulatorConfig

__all__ = ["DATABASE_NAME", "raw_columns", "to_raw_frames", "to_text", "write_run"]

DATABASE_NAME = "alpenkorn.duckdb"


def to_raw_frames(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Text frames for every raw table, with source_file and source_row, for the contracts.

    Tables not generated (yet) are returned empty with the right columns.
    """
    frames = {}
    for table, columns in raw_columns().items():
        if table in tables:
            text = to_text(tables[table])[columns]
        else:
            text = pd.DataFrame({column: pd.Series(dtype=object) for column in columns})
        text = text.reset_index(drop=True)
        text["source_file"] = f"delivery/{table}.csv"
        text["source_row"] = range(1, len(text) + 1)
        frames[table] = text
    return frames


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _config_json(config: SimulatorConfig) -> dict[str, object]:
    return json.loads(json.dumps(dataclasses.asdict(config), default=_text))


def write_run(
    tables: dict[str, pd.DataFrame],
    config: SimulatorConfig,
    out_dir: str | Path,
    truths: list[dict[str, object]] | None = None,
    *,
    load_core: bool = True,
    defects: list[dict[str, object]] | None = None,
) -> Path:
    """Write delivery CSVs, the DuckDB database, Parquet files, ``truths.json`` (if
    given) and the manifest.

    For the dirty copy (T09) use ``load_core=False``: only the delivery files and the
    raw layer are written (defective data cannot enter core), plus ``defects.json``.
    ``out_dir`` must not exist or must be empty; nothing is overwritten. Returns the
    path of ``manifest.json``.
    """
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Output directory is not empty, refusing to overwrite: {out}")
    (out / "delivery").mkdir(parents=True, exist_ok=True)
    if load_core:
        (out / "parquet").mkdir()

    files: dict[str, str] = {}
    con = db.create_database(out / DATABASE_NAME)
    try:
        ingested_at = config.generated_at
        con.execute("BEGIN TRANSACTION")
        for table, columns in raw_columns().items():
            if table not in tables:
                continue
            csv_path = out / "delivery" / f"{table}.csv"
            to_text(tables[table])[columns].to_csv(csv_path, index=False, lineterminator="\n")
            sha = _sha256(csv_path)
            files[f"delivery/{table}.csv"] = sha
            # Read the file back as text, exactly as an import would see it.
            insert_raw(
                con,
                table,
                pd.read_csv(csv_path, dtype=str, keep_default_na=False),
                source_file=f"delivery/{table}.csv",
                file_sha256=sha,
                ingested_at=ingested_at,
            )
        if load_core:
            load_core_tables(
                con,
                tables.get("dim_calendar", pd.DataFrame()),
                tuple(t for t in RAW_TABLES if t in tables),
            )
        con.execute("COMMIT")

        for table in ("dim_calendar", *RAW_TABLES):
            if table not in tables or not load_core:
                continue
            parquet_path = out / "parquet" / f"{table}.parquet"
            con.execute(
                f"COPY (SELECT * FROM core.{table} ORDER BY ALL) "
                f"TO '{parquet_path.as_posix()}' (FORMAT parquet)"
            )
            files[f"parquet/{table}.parquet"] = _sha256(parquet_path)
        layer = "core" if load_core else "raw"
        row_counts = {
            table: con.execute(f"SELECT count(*) FROM {layer}.{table}").fetchone()[0]
            for table in ("dim_calendar", *RAW_TABLES)
            if table in tables and (load_core or table != "dim_calendar")
        }
    finally:
        con.close()

    if truths is not None:
        truths_path = out / "truths.json"
        truths_path.write_text(
            json.dumps({"seed": config.seed, "truths": truths}, indent=2, ensure_ascii=False)
            + "\n",
            "utf-8",
        )
        files["truths.json"] = _sha256(truths_path)

    if defects is not None:
        defects_path = out / "defects.json"
        defects_path.write_text(
            json.dumps({"seed": config.seed, "defects": defects}, indent=2, ensure_ascii=False)
            + "\n",
            "utf-8",
        )
        files["defects.json"] = _sha256(defects_path)

    manifest = {
        "generator": "cri.simulator",
        "code_version": cri.__version__,
        "seed": config.seed,
        "config": _config_json(config),
        "generated_at": _text(config.generated_at),
        "row_counts": row_counts,
        "files": dict(sorted(files.items())),
    }
    manifest_path = out / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n", "utf-8"
    )
    return manifest_path
