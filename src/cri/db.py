"""DuckDB helpers: create a project database with the raw and core schemas, open it.

One project (client x analysis) = one ``.duckdb`` file (ADR 0001). The schema is
defined by the SQL files in ``cri/schema/ddl/{raw,core}/``; files are executed in
name order, which follows the foreign-key dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

import duckdb

LAYERS: tuple[str, ...] = ("raw", "core")
_DDL_ROOT = files("cri.schema").joinpath("ddl")


@dataclass(frozen=True)
class DdlFile:
    """One CREATE TABLE statement shipped with the package."""

    layer: str
    table: str
    sql: str


def ddl_files() -> list[DdlFile]:
    """Return all DDL files, raw layer first, each layer in file-name order.

    File names are ``NN_<table>.sql``; ``NN`` only fixes the execution order.
    """
    result: list[DdlFile] = []
    for layer in LAYERS:
        layer_dir = _DDL_ROOT.joinpath(layer)
        sql_files = sorted(
            (f for f in layer_dir.iterdir() if f.name.endswith(".sql")), key=lambda f: f.name
        )
        for sql_file in sql_files:
            stem = sql_file.name.removesuffix(".sql")
            order, _, table = stem.partition("_")
            if not order.isdigit() or not table:
                raise ValueError(f"DDL file name must be NN_<table>.sql: {layer}/{sql_file.name}")
            result.append(DdlFile(layer=layer, table=table, sql=sql_file.read_text("utf-8")))
    return result


def create_database(path: str | Path | None) -> duckdb.DuckDBPyConnection:
    """Create a new project database with the raw and core schemas.

    ``path=None`` creates an in-memory database (tests, lessons). An existing file is
    never reused or overwritten: a FileExistsError is raised instead. If schema
    creation fails, the half-created file is removed.
    """
    target = Path(path) if path is not None else None
    if target is not None and target.exists():
        raise FileExistsError(f"Database already exists, refusing to overwrite: {target}")

    con = duckdb.connect(str(target) if target is not None else ":memory:")
    try:
        con.execute("BEGIN TRANSACTION")
        for layer in LAYERS:
            con.execute(f"CREATE SCHEMA {layer}")
        for ddl in ddl_files():
            con.execute(ddl.sql)
        con.execute("COMMIT")
    except Exception:
        con.close()
        if target is not None:
            target.unlink(missing_ok=True)
            Path(f"{target}.wal").unlink(missing_ok=True)
        raise
    return con


def connect(path: str | Path, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open an existing project database; ``read_only=True`` for analysis and lessons."""
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(f"Database not found: {target}")
    return duckdb.connect(str(target), read_only=read_only)
