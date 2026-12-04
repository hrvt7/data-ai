"""The golden CSVs (``data/golden``) loaded into the raw layer of an in-memory database."""

from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd

from cri import db
from cri.load import insert_raw
from cri.schema.contracts import RAW_TABLES

GOLDEN = Path(__file__).resolve().parents[1] / "data" / "golden"


def golden_raw(edit: dict[str, pd.DataFrame] | None = None) -> duckdb.DuckDBPyConnection:
    """An in-memory database with the golden CSVs in the raw layer (optionally edited)."""
    con = db.create_database(None)
    for table in RAW_TABLES:
        frame = pd.read_csv(GOLDEN / f"{table}.csv", dtype=str, keep_default_na=False)
        if edit and table in edit:
            frame = edit[table]
        insert_raw(
            con,
            table,
            frame,
            source_file=f"{table}.csv",
            file_sha256="0" * 64,
            ingested_at=datetime(2026, 12, 4, tzinfo=UTC),
        )
    return con
