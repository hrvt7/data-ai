"""Loading data into a project database (ADR 0007/B, ADR 0011).

Shared by the simulator (``cri.simulator.output``) and the workspace pipeline
(``cri.workspace``):

- :func:`insert_raw` writes text exactly as received, with the lineage columns
  ``source_file``, ``source_row``, ``file_sha256`` and ``ingested_at``;
- :func:`load_core` casts the raw layer into the typed core schema and enriches invoice
  lines and off-invoice terms with list price and EUR values. It is only called for
  data without quality findings (ADR 0011); every row must find its list price and
  exchange rate, nothing is dropped silently. Rows listed in ``core.load_log``
  (quarantined, ADR 0021) are left out on purpose and are never counted as missing.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import duckdb
import pandas as pd

from cri import db
from cri.schema.contracts import RAW_TABLES

__all__ = [
    "LINEAGE",
    "insert_raw",
    "kept_rows",
    "load_core",
    "raw_columns",
    "text_value",
    "to_text",
]

LINEAGE = ("source_file", "source_row", "file_sha256", "ingested_at")


def text_value(value: object) -> str:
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
        {column: [text_value(v) for v in frame[column]] for column in frame.columns},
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


def insert_raw(
    con: duckdb.DuckDBPyConnection,
    table: str,
    text: pd.DataFrame,
    *,
    source_file: str,
    file_sha256: str,
    ingested_at: datetime,
    first_row: int = 1,
    source_rows: list[int] | None = None,
) -> int:
    """Append text rows to ``raw.<table>`` with lineage; returns the number of rows.

    ``text`` must have exactly the business columns of the raw table (any order).
    ``source_row`` counts data rows from ``first_row`` (1 = first row after the header),
    unless ``source_rows`` gives the original row number of every row (mapped imports,
    where blank rows of the client file were skipped).
    """
    expected = raw_columns()[table]
    if sorted(text.columns) != sorted(expected):
        raise ValueError(f"raw.{table}: columns {sorted(text.columns)} != {sorted(expected)}")
    raw = text[expected].copy()
    raw["source_file"] = source_file
    if source_rows is not None:
        if len(source_rows) != len(raw):
            raise ValueError(f"raw.{table}: {len(source_rows)} row numbers for {len(raw)} rows")
        raw["source_row"] = list(source_rows)
    else:
        raw["source_row"] = range(first_row, first_row + len(raw))
    raw["file_sha256"] = file_sha256
    raw["ingested_at"] = ingested_at
    con.register("_raw_import", raw)
    try:
        con.execute(f"INSERT INTO raw.{table} BY NAME SELECT * FROM _raw_import")
    finally:
        con.unregister("_raw_import")
    return len(raw)


def kept_rows(table: str) -> str:
    """SQL source of the raw rows of ``table`` that are not quarantined (ADR 0021)."""
    return (
        f"(SELECT r.* FROM raw.{table} AS r WHERE NOT EXISTS ("
        "SELECT 1 FROM core.load_log AS l "
        f"WHERE l.table_name = '{table}' AND l.source_file = r.source_file "
        "AND l.source_row = r.source_row))"
    )


def _core_columns(con: duckdb.DuckDBPyConnection, table: str) -> list[tuple[str, str]]:
    return [(row[0], row[1]) for row in con.execute(f"DESCRIBE core.{table}").fetchall()]


# Enrichment of invoice lines on the way into core (ADR 0007/A and C): the list price
# valid on the invoice date and the fixed monthly rate of the invoice month. EUR values
# are rounded once, half away from zero: unit prices to 4, amounts to 2 decimals.
_SELL_IN_ENRICHMENT = """
WITH typed AS (
    SELECT {casts}
    FROM {source} AS r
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
    sql = _SELL_IN_ENRICHMENT.format(casts=casts, source=kept_rows("fact_sell_in"))
    # Invoices first: DuckDB checks the self-reference of a credit note against rows
    # that already exist, not against rows of the same statement.
    for document_type in ("invoice", "credit_note"):
        con.execute(
            f"INSERT INTO core.fact_sell_in ({names}) SELECT {names} FROM ({sql}) "
            "WHERE document_type = ?",
            [document_type],
        )
    raw_count = con.execute(f"SELECT count(*) FROM {kept_rows('fact_sell_in')}").fetchone()[0]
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
    FROM {source} AS r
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
    sql = _OFF_INVOICE_ENRICHMENT.format(casts=casts, source=kept_rows("fact_off_invoice"))
    con.execute(f"INSERT INTO core.fact_off_invoice ({names}) SELECT {names} FROM ({sql})")
    raw_count = con.execute(f"SELECT count(*) FROM {kept_rows('fact_off_invoice')}").fetchone()[0]
    core_count = con.execute("SELECT count(*) FROM core.fact_off_invoice").fetchone()[0]
    if raw_count != core_count:
        raise ValueError(f"{raw_count - core_count} off-invoice terms have no exchange rate")


def load_core(
    con: duckdb.DuckDBPyConnection,
    calendar: pd.DataFrame,
    tables: tuple[str, ...] = RAW_TABLES,
) -> None:
    """Load ``calendar`` (generated, any value types) and the given raw tables into core.

    Call inside a transaction; on any constraint or enrichment error nothing is loaded.
    """
    for table in ("dim_calendar", *RAW_TABLES):
        if table != "dim_calendar" and table not in tables:
            continue
        columns = _core_columns(con, table)
        if table == "fact_sell_in":
            _load_core_sell_in(con, columns)
            continue
        if table == "fact_off_invoice":
            _load_core_off_invoice(con, columns)
            continue
        if table == "dim_calendar":
            source_name, order = "_calendar_text", "date_key"
            con.register(source_name, to_text(calendar))
        else:
            source_name, order = f"{kept_rows(table)} AS r", "source_row"
        select = ", ".join(
            f"CAST(NULLIF({name}, '') AS {dtype}) AS {name}" for name, dtype in columns
        )
        try:
            con.execute(
                f"INSERT INTO core.{table} SELECT {select} FROM {source_name} ORDER BY {order}"
            )
        finally:
            if table == "dim_calendar":
                con.unregister(source_name)
