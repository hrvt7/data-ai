"""BI export for self-service tools (Metabase, ADR 0019).

The engine computes; a BI tool only displays (ADR 0003). After every clean upload the
engine writes the analysis tables as Parquet files (readable by any DuckDB version and
by every BI tool) plus ``catalog.sql``: one view per table over its Parquet file, with
Hungarian descriptions. Metabase opens a small DuckDB catalog built from that SQL, so it
never touches an upload's own database and never locks the engine out.

Tables (``gold_*`` are engine results, the rest are dimensions):

- ``dim_customer``, ``dim_product`` - the validated dimensions;
- ``gold_price_waterfall`` - customer x SKU x month, list price to contribution, EUR;
- ``gold_promotions`` - every promotion with uplift, cost and incremental contribution;
- ``gold_late_pass_through`` - late or missing price-increase pass-through findings;
- ``gold_opportunity`` - recoverable contribution per lever and scope, per year.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd

from cri.metrics.leakage import late_pass_through
from cri.metrics.opportunity import opportunity_sizing
from cri.metrics.promo import promo_evaluation
from cri.metrics.waterfall import price_waterfall

__all__ = ["BI_TABLES", "CURRENT_DIR", "BiTable", "catalog_sql", "export_bi", "publish"]

CATALOG_NAME = "catalog.sql"
#: Workspace folder that always holds the latest clean upload's BI tables.
CURRENT_DIR = Path("bi") / "current"


@dataclass(frozen=True)
class BiTable:
    """One exported table: its name, Hungarian description and how to build it."""

    name: str
    description: str
    build: Callable[[duckdb.DuckDBPyConnection], pd.DataFrame | str]


def _opportunity(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Opportunity sizing items as rows (empty when the data has no estimate)."""
    try:
        summary = opportunity_sizing(con)
    except ValueError:
        return pd.DataFrame(columns=["lever", "scope", "period_eur", "annual_eur"])
    return pd.DataFrame(
        [
            {
                "lever": o.lever,
                "scope": o.scope,
                "period_eur": o.period_eur,
                "annual_eur": o.annual_eur,
            }
            for o in summary.items
        ],
        columns=["lever", "scope", "period_eur", "annual_eur"],
    )


def _promotions(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Promotion evaluation without nested columns (one row per promotion)."""
    frame = promo_evaluation(con)
    nested = [c for c in frame.columns if frame[c].map(lambda v: isinstance(v, (dict, list))).any()]
    return frame.drop(columns=nested)


BI_TABLES: tuple[BiTable, ...] = (
    BiTable(
        "dim_customer",
        "Vevők: név, kereskedelmi csoport, csatorna, ország.",
        lambda con: "SELECT * FROM core.dim_customer",
    ),
    BiTable(
        "dim_product",
        "Termékek (SKU): név, márka, kategória, kiszerelés.",
        lambda con: "SELECT * FROM core.dim_product",
    ),
    BiTable(
        "gold_price_waterfall",
        "Árlépcső vevő × termék × hónap bontásban, EUR: listaár, áreltérés, bruttó, "
        "számlakedvezmény, nettó, számlán kívüli feltétel, nettó-nettó, önköltség, fedezet.",
        price_waterfall,
    ),
    BiTable(
        "gold_promotions",
        "Akciók egyenként: mechanika, mélység, uplift, ráfordítás, többletfedezet, megtérült-e.",
        _promotions,
    ),
    BiTable(
        "gold_late_pass_through",
        "Késve vagy nem átvezetett áremelés: vevő, termék, késés napban, kiesett árbevétel (EUR).",
        lambda con: late_pass_through(con),
    ),
    BiTable(
        "gold_opportunity",
        "Visszanyerhető fedezet emelőnként és érintett körönként: az időszakban és évesítve (EUR).",
        _opportunity,
    ),
)


def _frame_sql(con: duckdb.DuckDBPyConnection, frame: pd.DataFrame, name: str) -> str:
    """Register a frame and return SQL selecting it; Decimal columns keep DECIMAL(18,4)."""
    frame = frame.copy()
    casts = []
    for column in frame.columns:
        values = frame[column].dropna()
        if len(values) and values.map(lambda v: isinstance(v, Decimal)).all():
            frame[column] = frame[column].map(lambda v: None if v is None or pd.isna(v) else str(v))
            casts.append(f'CAST("{column}" AS DECIMAL(18,4)) AS "{column}"')
        else:
            casts.append(f'"{column}"')
    con.register(f"_bi_{name}", frame)
    return f"SELECT {', '.join(casts) or '*'} FROM _bi_{name}"


def export_bi(con: duckdb.DuckDBPyConnection, out_dir: str | Path) -> list[Path]:
    """Write every BI table as Parquet into ``out_dir`` plus ``catalog.sql``.

    Each file is written under a temporary name and renamed, so a BI tool reading the
    folder never sees half a file. Returns the Parquet paths in table order.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for table in BI_TABLES:
        built = table.build(con)
        sql = built if isinstance(built, str) else _frame_sql(con, built, table.name)
        target = out / f"{table.name}.parquet"
        temporary = out / f".{table.name}.parquet.tmp"
        con.execute(f"COPY ({sql}) TO '{temporary.as_posix()}' (FORMAT parquet)")
        os.replace(temporary, target)
        paths.append(target)
    (out / CATALOG_NAME).write_text(catalog_sql(out), "utf-8")
    return paths


def catalog_sql(folder: str | Path) -> str:
    """SQL creating one view per BI table over its Parquet file, with descriptions."""
    folder = Path(folder).resolve()
    lines = []
    for table in BI_TABLES:
        path = (folder / f"{table.name}.parquet").as_posix().replace("'", "''")
        text = table.description.replace("'", "''")
        lines.append(
            f"CREATE OR REPLACE VIEW {table.name} AS SELECT * FROM read_parquet('{path}');"
        )
        lines.append(f"COMMENT ON VIEW {table.name} IS '{text}';")
    return "\n".join(lines) + "\n"


def publish(source: str | Path, target: str | Path) -> None:
    """Copy an upload's BI tables into the stable folder a BI tool reads, file by file
    with an atomic rename, and rewrite the catalog for the target folder."""
    source, target = Path(source), Path(target)
    target.mkdir(parents=True, exist_ok=True)
    for table in BI_TABLES:
        temporary = target / f".{table.name}.parquet.tmp"
        temporary.write_bytes((source / f"{table.name}.parquet").read_bytes())
        os.replace(temporary, target / f"{table.name}.parquet")
    (target / CATALOG_NAME).write_text(catalog_sql(target), "utf-8")
