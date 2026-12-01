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
a plain type cast; the core constraints then act as a second check. Client data will
go through the documented ingest rules instead (Phase 1).

Every file except the DuckDB database is byte-identical for the same configuration.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd

import cri
from cri import db
from cri.schema.contracts import RAW_TABLES
from cri.simulator.config import SimulatorConfig

__all__ = ["DATABASE_NAME", "raw_columns", "to_raw_frames", "to_text", "write_run"]

DATABASE_NAME = "alpenkorn.duckdb"
LINEAGE = ("source_file", "source_row", "file_sha256", "ingested_at")


def _text(value: object) -> str:
    """Format one value the way an ERP export would: ISO dates, plain decimals."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def to_text(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert a generated table to text, column order unchanged."""
    return pd.DataFrame(
        {column: [_text(v) for v in frame[column]] for column in frame.columns},
        index=frame.index,
        dtype=object,
    )


def raw_columns() -> dict[str, list[str]]:
    """Business columns of every raw table, in DDL order (lineage columns excluded)."""
    con = db.create_database(None)
    try:
        return {
            table: [
                row[0]
                for row in con.execute(f"DESCRIBE raw.{table}").fetchall()
                if row[0] not in LINEAGE
            ]
            for table in RAW_TABLES
        }
    finally:
        con.close()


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


def _core_columns(con: duckdb.DuckDBPyConnection, table: str) -> list[tuple[str, str]]:
    return [(row[0], row[1]) for row in con.execute(f"DESCRIBE core.{table}").fetchall()]


# Enrichment of invoice lines on the way into core (ADR 0007/A and C): the list price
# valid on the invoice date and the fixed monthly rate of the invoice month. EUR values
# are rounded once, half away from zero: unit prices to 4, amounts to 2 decimals.
_SELL_IN_ENRICHMENT = """
WITH typed AS (
    SELECT {casts}
    FROM raw.fact_sell_in
)
SELECT
    s.*,
    p.list_price_eur,
    ROUND(s.invoice_unit_price * fx.eur_per_unit, 4) AS invoice_unit_price_eur,
    p.list_price_eur - ROUND(s.invoice_unit_price * fx.eur_per_unit, 4)
        AS list_price_variance_eur,
    ROUND(s.gross_amount * fx.eur_per_unit, 2) AS gross_amount_eur,
    ROUND(s.on_invoice_discount * fx.eur_per_unit, 2) AS on_invoice_discount_eur,
    ROUND(s.net_invoice_amount * fx.eur_per_unit, 2) AS net_invoice_amount_eur,
    fx.eur_per_unit AS fx_rate_used,
    fx.fx_rate_source
FROM typed AS s
JOIN core.dim_price_list AS p
    ON p.sku_id = s.sku_id
    AND s.invoice_date BETWEEN p.valid_from AND COALESCE(p.valid_to, DATE '9999-12-31')
JOIN core.dim_fx_rate AS fx
    ON fx.currency = s.currency
    AND fx.month = date_trunc('month', s.invoice_date)
ORDER BY s.invoice_line_id
"""


def _load_core_sell_in(con: duckdb.DuckDBPyConnection, columns: list[tuple[str, str]]) -> None:
    """Cast raw invoice lines and add list price and EUR values; every line must match."""
    raw_names = set(raw_columns()["fact_sell_in"])
    casts = ", ".join(
        f"CAST(NULLIF({name}, '') AS {dtype}) AS {name}"
        for name, dtype in columns
        if name in raw_names
    )
    names = ", ".join(name for name, _ in columns)
    sql = _SELL_IN_ENRICHMENT.format(casts=casts)
    # Invoices first: DuckDB checks the self-reference of a credit note against rows
    # that already exist, not against rows of the same statement.
    for document_type in ("invoice", "credit_note"):
        con.execute(
            f"INSERT INTO core.fact_sell_in ({names}) SELECT {names} FROM ({sql}) "
            "WHERE document_type = ?",
            [document_type],
        )
    raw_count = con.execute("SELECT count(*) FROM raw.fact_sell_in").fetchone()[0]
    core_count = con.execute("SELECT count(*) FROM core.fact_sell_in").fetchone()[0]
    if raw_count != core_count:  # a line without list price or rate: never drop silently
        raise ValueError(
            f"{raw_count - core_count} invoice lines have no list price or exchange rate"
        )


# Off-invoice terms on the way into core (ADR 0007/C): the fixed rate of the month in
# which the term's period ends (when the amount is settled), rounded to cents.
_OFF_INVOICE_ENRICHMENT = """
WITH typed AS (
    SELECT {casts}
    FROM raw.fact_off_invoice
)
SELECT
    o.*,
    ROUND(o.amount * fx.eur_per_unit, 2) AS amount_eur,
    fx.eur_per_unit AS fx_rate_used,
    fx.fx_rate_source
FROM typed AS o
JOIN core.dim_fx_rate AS fx
    ON fx.currency = o.currency
    AND fx.month = date_trunc('month', o.period_end)
ORDER BY o.off_invoice_id
"""


def _load_core_off_invoice(con: duckdb.DuckDBPyConnection, columns: list[tuple[str, str]]) -> None:
    """Cast raw off-invoice terms and add EUR values; every row must find its rate."""
    raw_names = set(raw_columns()["fact_off_invoice"])
    casts = ", ".join(
        f"CAST(NULLIF({name}, '') AS {dtype}) AS {name}"
        for name, dtype in columns
        if name in raw_names
    )
    names = ", ".join(name for name, _ in columns)
    sql = _OFF_INVOICE_ENRICHMENT.format(casts=casts)
    con.execute(f"INSERT INTO core.fact_off_invoice ({names}) SELECT {names} FROM ({sql})")
    raw_count = con.execute("SELECT count(*) FROM raw.fact_off_invoice").fetchone()[0]
    core_count = con.execute("SELECT count(*) FROM core.fact_off_invoice").fetchone()[0]
    if raw_count != core_count:
        raise ValueError(f"{raw_count - core_count} off-invoice terms have no exchange rate")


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
            raw = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
            raw["source_file"] = f"delivery/{table}.csv"
            raw["source_row"] = range(1, len(raw) + 1)
            raw["file_sha256"] = sha
            raw["ingested_at"] = ingested_at
            con.register("_raw_import", raw)
            con.execute(f"INSERT INTO raw.{table} BY NAME SELECT * FROM _raw_import")
            con.unregister("_raw_import")

        # Core: calendar directly (it has no raw table), the rest by a plain cast.
        for table in ("dim_calendar", *RAW_TABLES):
            if table not in tables or not load_core:
                continue
            columns = _core_columns(con, table)
            if table == "fact_sell_in":
                _load_core_sell_in(con, columns)
                continue
            if table == "fact_off_invoice":
                _load_core_off_invoice(con, columns)
                continue
            if table == "dim_calendar":
                source, source_name = to_text(tables[table]), "_calendar_text"
                con.register(source_name, source)
                order = "date_key"
            else:
                source_name, order = f"raw.{table}", "source_row"
            select = ", ".join(
                f"CAST(NULLIF({name}, '') AS {dtype}) AS {name}" for name, dtype in columns
            )
            con.execute(
                f"INSERT INTO core.{table} SELECT {select} FROM {source_name} ORDER BY {order}"
            )
            if table == "dim_calendar":
                con.unregister(source_name)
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
