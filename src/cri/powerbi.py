"""Power BI spike export (T13): files to upload to SharePoint, Power Query scripts and
control totals, so the ADR 0003 assumption (Parquet in SharePoint, refreshed in the
Power BI Service without a gateway) can be tested on a real tenant.

For every spike table the export writes

- ``parquet/<table>.parquet`` - the core table (variant A: Parquet in SharePoint);
- ``csv/<table>.csv`` - the same table as UTF-8 CSV, ISO dates, dot decimals
  (variant B, the fallback if variant A fails);
- ``m/<table>_parquet.pq`` and ``m/<table>_csv.pq`` - Power Query (M) scripts with
  explicit column types, generated from the DuckDB schema;

plus ``control_totals.csv``: the numbers the Power BI report must show, computed in
DuckDB by the SQL in :data:`CONTROL_TOTALS`. Power BI only displays: no business
logic goes into DAX (ADR 0003).
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from cri import db

__all__ = ["CONTROL_TOTALS", "SPIKE_TABLES", "export_spike", "m_type", "totals_from_files"]

SPIKE_TABLES: tuple[str, ...] = ("dim_calendar", "dim_product", "dim_customer", "fact_sell_in")

# (check id, Hungarian description, SQL returning (key, value) rows). Values are
# rounded to 2 decimals for money and are plain counts otherwise.
CONTROL_TOTALS: tuple[tuple[str, str, str], ...] = (
    (
        "row_count",
        "Sorok száma táblánként",
        """
        SELECT 'dim_calendar', count(*) FROM core.dim_calendar
        UNION ALL SELECT 'dim_product', count(*) FROM core.dim_product
        UNION ALL SELECT 'dim_customer', count(*) FROM core.dim_customer
        UNION ALL SELECT 'fact_sell_in', count(*) FROM core.fact_sell_in
        """,
    ),
    (
        "total",
        "Végösszegek a számlasorokból (EUR, illetve darab)",
        """
        SELECT 'quantity_units', sum(quantity_units) FROM core.fact_sell_in
        UNION ALL SELECT 'gross_amount_eur', round(sum(gross_amount_eur), 2)
            FROM core.fact_sell_in
        UNION ALL SELECT 'net_invoice_amount_eur', round(sum(net_invoice_amount_eur), 2)
            FROM core.fact_sell_in
        """,
    ),
    (
        "net_eur_by_customer",
        "Nettó árbevétel EUR-ban vevőnként",
        """
        SELECT c.customer_name, round(sum(s.net_invoice_amount_eur), 2)
        FROM core.fact_sell_in AS s JOIN core.dim_customer AS c USING (customer_id)
        GROUP BY c.customer_name ORDER BY c.customer_name
        """,
    ),
    (
        "net_eur_by_year",
        "Nettó árbevétel EUR-ban naptári évenként (a naptártáblán át)",
        """
        SELECT CAST(d.year AS VARCHAR), round(sum(s.net_invoice_amount_eur), 2)
        FROM core.fact_sell_in AS s JOIN core.dim_calendar AS d ON d.date_key = s.invoice_date
        GROUP BY d.year ORDER BY d.year
        """,
    ),
    (
        "net_eur_by_category",
        "Nettó árbevétel EUR-ban termékkategóriánként",
        """
        SELECT p.category, round(sum(s.net_invoice_amount_eur), 2)
        FROM core.fact_sell_in AS s JOIN core.dim_product AS p USING (sku_id)
        GROUP BY p.category ORDER BY p.category
        """,
    ),
)


def m_type(duckdb_type: str) -> str:
    """Power Query type for a DuckDB column type.

    Money (``DECIMAL`` with at most 4 decimals) becomes ``Currency.Type`` (fixed
    decimal number, exact to 4 decimals); exchange rates (6 decimals) stay
    ``type number`` so that no digit is lost.
    """
    upper = duckdb_type.upper()
    if upper.startswith("DECIMAL"):
        scale = int(upper.rstrip(")").split(",")[1])
        return "Currency.Type" if scale <= 4 else "type number"
    return {
        "DATE": "type date",
        "BOOLEAN": "type logical",
        "TIMESTAMP": "type datetime",
        "VARCHAR": "type text",
        "SMALLINT": "Int64.Type",
        "INTEGER": "Int64.Type",
        "BIGINT": "Int64.Type",
        "DOUBLE": "type number",
    }[upper]


def _m_script(table: str, columns: list[tuple[str, str]], kind: str) -> str:
    types = ",\n        ".join(f'{{"{name}", {m_type(dtype)}}}' for name, dtype in columns)
    if kind == "parquet":
        read = "    Data = Parquet.Document(Binary.Buffer(File)),\n"
        typed_from = "Data"
    else:
        read = (
            '    Data = Csv.Document(File, [Delimiter = ",", Encoding = 65001, '
            "QuoteStyle = QuoteStyle.Csv]),\n"
            "    Promoted = Table.PromoteHeaders(Data, [PromoteAllScalars = true]),\n"
        )
        typed_from = "Promoted"
    return (
        f"// {table} - {kind} változat (T13). Generálta: cri powerbi-export.\n"
        "// Írd át a SiteUrl és a FolderName értékét a saját SharePoint-webhelyedre.\n"
        "let\n"
        '    SiteUrl = "https://CEGNEV.sharepoint.com/sites/WEBHELY",\n'
        '    FolderName = "cri-powerbi-spike",\n'
        "    Files = SharePoint.Files(SiteUrl, [ApiVersion = 15]),\n"
        "    File = Table.SelectRows(\n"
        "        Files,\n"
        f'        each [Name] = "{table}.{kind}"\n'
        '            and Text.Contains([Folder Path], "/" & FolderName & "/")\n'
        "    ){0}[Content],\n"
        f"{read}"
        "    Typed = Table.TransformColumnTypes(\n"
        f"        {typed_from},\n"
        "        {\n"
        f"        {types}\n"
        "        },\n"
        '        "en-US"\n'
        "    )\n"
        "in\n"
        "    Typed\n"
    )


def export_spike(run_dir: str | Path, out_dir: str | Path) -> Path:
    """Export the spike files from a simulator run (``cri generate``) or any project
    database with a loaded core schema. Returns the path of ``control_totals.csv``."""
    run = Path(run_dir)
    database = run / "alpenkorn.duckdb" if run.is_dir() else run
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Output directory is not empty, refusing to overwrite: {out}")
    for folder in ("parquet", "csv", "m"):
        (out / folder).mkdir(parents=True, exist_ok=True)

    con = db.connect(database, read_only=True)
    try:
        for table in SPIKE_TABLES:
            columns = [(r[0], r[1]) for r in con.execute(f"DESCRIBE core.{table}").fetchall()]
            if not columns or con.execute(f"SELECT count(*) FROM core.{table}").fetchone()[0] == 0:
                raise ValueError(f"core.{table} is empty: load the core layer first")
            source = f"(SELECT * FROM core.{table} ORDER BY ALL)"
            parquet = (out / "parquet" / f"{table}.parquet").as_posix()
            csv = (out / "csv" / f"{table}.csv").as_posix()
            con.execute(f"COPY {source} TO '{parquet}' (FORMAT parquet)")
            con.execute(f"COPY {source} TO '{csv}' (FORMAT csv, HEADER true, DELIMITER ',')")
            for kind in ("parquet", "csv"):
                (out / "m" / f"{table}_{kind}.pq").write_text(
                    _m_script(table, columns, kind), "utf-8"
                )
        lines = ["check,description,key,value"]
        for check_id, description, sql in CONTROL_TOTALS:
            for key, value in con.execute(sql).fetchall():
                lines.append(f'{check_id},"{description}","{key}",{value}')
    finally:
        con.close()
    totals = out / "control_totals.csv"
    totals.write_text("\n".join(lines) + "\n", "utf-8")
    return totals


def totals_from_files(folder: str | Path, kind: str) -> dict[tuple[str, str], str]:
    """Control totals recomputed from the exported files themselves (tests, and a
    check that nothing was lost on the way to Parquet or CSV)."""
    base = Path(folder) / kind
    con = duckdb.connect()
    try:
        con.execute("CREATE SCHEMA core")
        for table in SPIKE_TABLES:
            path = (base / f"{table}.{kind}").as_posix()
            reader = f"read_parquet('{path}')" if kind == "parquet" else f"read_csv('{path}')"
            con.execute(f"CREATE VIEW core.{table} AS SELECT * FROM {reader}")
        result = {}
        for check_id, _, sql in CONTROL_TOTALS:
            for key, value in con.execute(sql).fetchall():
                result[(check_id, str(key))] = str(value)
        return result
    finally:
        con.close()
