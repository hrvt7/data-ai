"""Golden dataset (T05): hand-calculated expected results.

The expected values in ``data/golden/expected/`` are calculated by hand (see
``data/golden/CALCULATIONS.md``) and approved by Fruzsina. These tests check that

1. the golden raw files pass every data contract (T04) without a finding;
2. the dataset covers every scenario the plan requires;
3. the expected files are well-formed;
4. an independent, deliberately plain DuckDB SQL cross-check reproduces the
   hand-calculated numbers.

If (4) fails, either the hand calculation or the SQL is wrong. **Never change an
expected file to make this test pass**; stop and clarify with Fruzsina (CLAUDE.md).
The SQL here does not use any project code, so it cannot share a bug with it.
"""

from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from cri.schema.contracts import RAW_TABLES, validate_frames

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "data" / "golden"
EXPECTED = GOLDEN / "expected"
STOP_MESSAGE = (
    "A kézi számítás és a független SQL eltér. NE módosítsd a várt értéket; "
    "tisztázd Fruzsinával, melyik a helyes."
)


def golden_frames() -> dict[str, pd.DataFrame]:
    """Golden raw files as text frames with source_file / source_row, like an import."""
    frames = {}
    for table in RAW_TABLES:
        df = pd.read_csv(GOLDEN / f"{table}.csv", dtype=str, keep_default_na=False)
        df["source_file"] = f"{table}.csv"
        df["source_row"] = range(1, len(df) + 1)
        frames[table] = df
    return frames


def expected(name: str) -> pd.DataFrame:
    return pd.read_csv(EXPECTED / name, dtype=str, keep_default_na=False)


def _fmt(value: object, places: int) -> str:
    return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP))


# ----------------------------------------------------------------------------- 1. contracts


def test_golden_raw_files_pass_all_contracts() -> None:
    report = validate_frames(golden_frames())
    assert report.findings == [], report.to_markdown()


# ----------------------------------------------------------------------------- 2. coverage


def test_golden_covers_required_scenarios() -> None:
    f = golden_frames()
    si, price = f["fact_sell_in"], f["dim_price_list"]

    assert (price["sku_id"] == "S01").sum() == 2, "list price increase for S01"
    assert (si["promo_id"] != "").sum() >= 1, "at least one promotion line"
    credit = si[si["document_type"] == "credit_note"]
    assert len(credit) >= 1 and (credit["reference_invoice_line_id"] != "").all()
    assert (si["currency"] == "CHF").sum() >= 2, "CHF invoices in two months"
    assert len(f["fact_off_invoice"]) >= 1, "an off-invoice term"
    assert si["invoice_date"].str[:7].nunique() == 2, "two periods"
    assert f["fact_cogs"]["sku_id"].nunique() == f["dim_product"]["sku_id"].nunique()


# ----------------------------------------------------------------------------- 3. format

EXPECTED_COLUMNS = {
    "sell_in_enrichment.csv": [
        "invoice_line_id",
        "list_price_eur",
        "invoice_unit_price_eur",
        "list_price_variance_eur",
        "gross_amount_eur",
        "on_invoice_discount_eur",
        "net_invoice_amount_eur",
        "fx_rate_used",
    ],
    "customer_month_summary.csv": [
        "customer_id",
        "month",
        "net_invoice_amount_eur",
        "list_price_variance_total_eur",
        "cogs_eur",
        "gross_margin_eur",
        "off_invoice_eur",
        "margin_after_off_invoice_eur",
    ],
    "net_by_original_currency.csv": ["currency", "net_invoice_amount"],
    "credit_balance_by_line.csv": [
        "invoice_line_id",
        "invoiced_units",
        "credited_units",
        "remaining_units",
    ],
}


@pytest.mark.parametrize(("name", "columns"), EXPECTED_COLUMNS.items())
def test_expected_files_are_well_formed(name: str, columns: list[str]) -> None:
    df = expected(name)
    assert list(df.columns) == columns
    assert len(df) > 0
    assert not (df == "").any().any(), f"{name}: empty cells"


def test_expected_files_are_listed_in_calculations() -> None:
    text = (GOLDEN / "CALCULATIONS.md").read_text(encoding="utf-8")
    for name in EXPECTED_COLUMNS:
        assert name in text, f"CALCULATIONS.md does not mention {name}"
    assert sorted(p.name for p in EXPECTED.glob("*.csv")) == sorted(EXPECTED_COLUMNS)


# ----------------------------------------------------------------------------- 4. SQL cross-check


@pytest.fixture(scope="module")
def con() -> duckdb.DuckDBPyConnection:
    """Golden CSVs loaded with plain DuckDB casts; no project code involved."""
    c = duckdb.connect()
    for table in RAW_TABLES:
        c.execute(
            f"CREATE TABLE {table} AS SELECT * FROM read_csv(?, all_varchar = true, header = true)",
            [str(GOLDEN / f"{table}.csv")],
        )
    c.execute("""
        CREATE VIEW si AS
        SELECT CAST(invoice_line_id AS BIGINT) AS id,
               document_type,
               TRY_CAST(reference_invoice_line_id AS BIGINT) AS ref,
               CAST(invoice_date AS DATE) AS d,
               customer_id, sku_id,
               CAST(quantity_units AS INTEGER) AS q,
               CAST(invoice_unit_price AS DECIMAL(18, 4)) AS p,
               CAST(gross_amount AS DECIMAL(18, 2)) AS g,
               CAST(on_invoice_discount AS DECIMAL(18, 2)) AS disc,
               CAST(net_invoice_amount AS DECIMAL(18, 2)) AS n,
               currency
        FROM fact_sell_in;

        CREATE VIEW si_enriched AS
        SELECT si.*,
               CAST(pl.list_price_eur AS DECIMAL(18, 4)) AS list_eur,
               CAST(fx.eur_per_unit AS DECIMAL(18, 6)) AS rate,
               CAST(c.cogs_per_unit_eur AS DECIMAL(18, 4)) AS cogs_unit
        FROM si
        JOIN dim_price_list AS pl
          ON pl.sku_id = si.sku_id
         AND si.d >= CAST(pl.valid_from AS DATE)
         AND (pl.valid_to IS NULL OR si.d <= CAST(pl.valid_to AS DATE))
        JOIN dim_fx_rate AS fx
          ON fx.currency = si.currency AND CAST(fx.month AS DATE) = date_trunc('month', si.d)
        JOIN fact_cogs AS c
          ON c.sku_id = si.sku_id
         AND si.d >= CAST(c.valid_from AS DATE)
         AND (c.valid_to IS NULL OR si.d <= CAST(c.valid_to AS DATE));
    """)
    yield c
    c.close()


def _compare(actual_rows: list[tuple[str, ...]], name: str) -> None:
    exp = [tuple(row) for row in expected(name).itertuples(index=False)]
    assert actual_rows == exp, f"{STOP_MESSAGE}\nSQL: {actual_rows}\nVárt: {exp}"


def test_sql_cross_check_sell_in_enrichment(con: duckdb.DuckDBPyConnection) -> None:
    rows = con.execute("""
        SELECT id, list_eur, p * rate AS p_eur, g * rate, disc * rate, n * rate, rate
        FROM si_enriched ORDER BY id
    """).fetchall()
    actual = [
        (
            str(i),
            _fmt(lst, 4),
            _fmt(p_eur, 4),
            _fmt(Decimal(_fmt(lst, 4)) - Decimal(_fmt(p_eur, 4)), 4),
            _fmt(g, 2),
            _fmt(disc, 2),
            _fmt(n, 2),
            _fmt(rate, 6),
        )
        for i, lst, p_eur, g, disc, n, rate in rows
    ]
    assert len(actual) == 12, "every line must find a list price, rate and COGS"
    _compare(actual, "sell_in_enrichment.csv")


def test_sql_cross_check_customer_month_summary(con: duckdb.DuckDBPyConnection) -> None:
    rows = con.execute("""
        WITH lines AS (
            SELECT customer_id,
                   strftime(d, '%Y-%m') AS month,
                   round(n * rate, 2) AS net_eur,
                   (list_eur - round(p * rate, 4)) * q AS variance_total,
                   q * cogs_unit AS cogs
            FROM si_enriched
        ),
        off_inv AS (
            SELECT customer_id,
                   strftime(CAST(period_start AS DATE), '%Y-%m') AS month,
                   SUM(CAST(amount AS DECIMAL(18, 2))) AS off_eur
            FROM fact_off_invoice
            WHERE currency = 'EUR'
              AND strftime(CAST(period_start AS DATE), '%Y-%m')
                  = strftime(CAST(period_end AS DATE), '%Y-%m')
            GROUP BY ALL
        )
        SELECT l.customer_id, l.month,
               SUM(l.net_eur), SUM(l.variance_total), SUM(l.cogs),
               SUM(l.net_eur) - SUM(l.cogs),
               COALESCE(MAX(o.off_eur), 0),
               SUM(l.net_eur) - SUM(l.cogs) - COALESCE(MAX(o.off_eur), 0)
        FROM lines AS l
        LEFT JOIN off_inv AS o USING (customer_id, month)
        GROUP BY l.customer_id, l.month
        ORDER BY l.customer_id, l.month
    """).fetchall()
    actual = [(c, m, *(_fmt(v, 2) for v in values)) for c, m, *values in rows]
    _compare(actual, "customer_month_summary.csv")


def test_sql_cross_check_net_by_original_currency(con: duckdb.DuckDBPyConnection) -> None:
    rows = con.execute(
        "SELECT currency, SUM(n) FROM si GROUP BY currency ORDER BY currency"
    ).fetchall()
    _compare([(c, _fmt(v, 2)) for c, v in rows], "net_by_original_currency.csv")


def test_sql_cross_check_credit_balance(con: duckdb.DuckDBPyConnection) -> None:
    rows = con.execute("""
        SELECT o.id, o.q, -SUM(c.q), o.q + SUM(c.q)
        FROM si AS c JOIN si AS o ON o.id = c.ref
        WHERE c.document_type = 'credit_note'
        GROUP BY o.id, o.q ORDER BY o.id
    """).fetchall()
    _compare([tuple(str(v) for v in row) for row in rows], "credit_balance_by_line.csv")
