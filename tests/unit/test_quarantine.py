"""Quarantine of quality findings (ADR 0021): handling, cascades, core load, coverage."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from cri import db
from cri.load import insert_raw, load_core
from cri.quality.quarantine import (
    BLOCKING,
    BLOCKING_TABLES,
    QUARANTINE,
    REF_QUARANTINED,
    coverage,
    handling_of,
    plan_quarantine,
    write_load_log,
)
from cri.quality.report import Finding
from cri.schema.contracts import RAW_TABLES, validate_database
from cri.simulator.dims import build_calendar

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden"
SELL_IN = "fact_sell_in.csv"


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


def finding(table: str, row: int, rule_id: str = "REQUIRED") -> Finding:
    return Finding(table, row, rule_id, f"{table}.csv")


def excluded(plan) -> set[tuple[str, int, str]]:
    return {(r.table_name, r.source_row, r.rule_id) for r in plan.rows.itertuples()}


# ------------------------------------------------------------------------------ handling


@pytest.mark.parametrize("table", sorted(BLOCKING_TABLES))
def test_findings_in_master_and_reference_tables_block(table: str) -> None:
    assert handling_of(table, "REQUIRED") == BLOCKING
    assert handling_of(table, "DUP_FULL") == BLOCKING


@pytest.mark.parametrize("table", sorted(set(RAW_TABLES) - BLOCKING_TABLES))
def test_findings_on_transaction_rows_are_quarantined(table: str) -> None:
    assert handling_of(table, "REQUIRED") == QUARANTINE
    assert handling_of(table, "DUP_KEY") == QUARANTINE


def test_every_raw_table_has_a_handling() -> None:
    assert set(RAW_TABLES) >= BLOCKING_TABLES
    assert set(RAW_TABLES) - BLOCKING_TABLES == {
        "fact_promo",
        "fact_sell_in",
        "fact_off_invoice",
        "fact_sell_out",
    }


# ------------------------------------------------------------------------------ plan


def test_a_blocking_finding_blocks_and_quarantines_nothing() -> None:
    con = golden_raw()
    plan = plan_quarantine(con, [finding("dim_price_list", 1), finding("fact_sell_in", 2)])
    assert plan.is_blocked
    assert [f.table for f in plan.blocking] == ["dim_price_list"]


def test_credit_note_follows_its_quarantined_invoice_line() -> None:
    """Golden line 6 is a credit note on line 1: quarantining line 1 takes line 6 too,
    otherwise the credit note would be orphaned in core."""
    con = golden_raw()
    plan = plan_quarantine(con, [finding("fact_sell_in", 1, "SI_NO_COGS")])
    assert not plan.is_blocked
    assert excluded(plan) == {
        ("fact_sell_in", 1, "SI_NO_COGS"),
        ("fact_sell_in", 6, REF_QUARANTINED),
    }


def test_invoice_lines_follow_their_quarantined_promotion_and_their_credit_notes() -> None:
    """Promotion PR1 is on line 3. A credit note on line 3 must follow as well."""
    sell_in = pd.read_csv(GOLDEN / SELL_IN, dtype=str, keep_default_na=False)
    credit = sell_in.iloc[[5]].copy()  # line 6 as a template
    credit["invoice_line_id"] = "13"
    credit["reference_invoice_line_id"] = "3"
    credit["sku_id"] = "S03"
    con = golden_raw({"fact_sell_in": pd.concat([sell_in, credit], ignore_index=True)})
    plan = plan_quarantine(con, [finding("fact_promo", 1, "PROMO_DEPTH")])
    assert excluded(plan) == {
        ("fact_promo", 1, "PROMO_DEPTH"),
        ("fact_sell_in", 3, REF_QUARANTINED),
        ("fact_sell_in", 13, REF_QUARANTINED),
    }


def test_every_copy_of_a_duplicate_is_quarantined() -> None:
    """DUP_FULL is reported on both copies; both stay out (we never pick one)."""
    sell_in = pd.read_csv(GOLDEN / SELL_IN, dtype=str, keep_default_na=False)
    con = golden_raw({"fact_sell_in": pd.concat([sell_in, sell_in.iloc[[4]]], ignore_index=True)})
    findings = [f for f in validate_database(con).findings if f.table == "fact_sell_in"]
    assert {(f.source_row, f.rule_id) for f in findings} == {(5, "DUP_FULL"), (13, "DUP_FULL")}
    plan = plan_quarantine(con, findings)
    assert excluded(plan) == {("fact_sell_in", 5, "DUP_FULL"), ("fact_sell_in", 13, "DUP_FULL")}


# ------------------------------------------------------------------------------ core load


def test_core_load_leaves_out_exactly_the_logged_rows() -> None:
    con = golden_raw()
    plan = plan_quarantine(con, [finding("fact_sell_in", 1, "SI_NO_COGS")])
    con.execute("BEGIN TRANSACTION")
    assert write_load_log(con, plan) == 2
    load_core(con, build_calendar(datetime(2026, 1, 1).date(), datetime(2026, 12, 31).date()))
    con.execute("COMMIT")
    rows = con.execute("SELECT invoice_line_id FROM core.fact_sell_in ORDER BY 1").fetchall()
    ids = [r[0] for r in rows]
    assert ids == [2, 3, 4, 5, 7, 8, 9, 10, 11, 12]
    assert con.execute("SELECT count(*) FROM raw.fact_sell_in").fetchone()[0] == 12  # untouched
    log = con.execute(
        "SELECT table_name, source_file, source_row, action, rule_id FROM core.load_log "
        "ORDER BY source_row"
    ).fetchall()
    assert log == [
        ("fact_sell_in", "fact_sell_in.csv", 1, "quarantined", "SI_NO_COGS"),
        ("fact_sell_in", "fact_sell_in.csv", 6, "quarantined", REF_QUARANTINED),
    ]


def test_without_quarantine_the_core_load_is_unchanged() -> None:
    con = golden_raw()
    load_core(con, build_calendar(datetime(2026, 1, 1).date(), datetime(2026, 12, 31).date()))
    assert con.execute("SELECT count(*) FROM core.fact_sell_in").fetchone()[0] == 12
    assert con.execute("SELECT count(*) FROM core.load_log").fetchone()[0] == 0


# ------------------------------------------------------------------------------ coverage


def _net_eur_abs(con: duckdb.DuckDBPyConnection, lines: list[int] | None = None) -> Decimal:
    """Independent recomputation in pandas: |net| x monthly rate, summed."""
    sell_in = con.execute("SELECT * FROM raw.fact_sell_in").df()
    fx = con.execute("SELECT * FROM raw.dim_fx_rate").df()
    rates = {(r.currency, r.month[:7]): Decimal(r.eur_per_unit) for r in fx.itertuples()}
    total = Decimal(0)
    for r in sell_in.itertuples():
        if lines is None or int(r.invoice_line_id) in lines:
            rate = rates[(r.currency, r.invoice_date[:7])]
            total += abs(Decimal(r.net_invoice_amount) * rate)
    return total


def test_coverage_measures_excluded_value_and_rows() -> None:
    con = golden_raw()
    write_load_log(con, plan_quarantine(con, [finding("fact_sell_in", 1, "SI_NO_COGS")]))
    cov = coverage(con)
    whole, part = _net_eur_abs(con), _net_eur_abs(con, [1, 6])
    assert cov.invoice_lines == 12 and cov.excluded_lines == 2
    assert abs(cov.net_eur_abs - whole) <= Decimal("0.005")
    assert abs(cov.excluded_net_eur_abs - part) <= Decimal("0.005")
    assert cov.value_readable
    assert abs(cov.excluded_share - part / whole) <= Decimal("0.00005")
    assert cov.covered_share == 1 - cov.excluded_share
    assert cov.over_threshold  # 2 of 12 golden lines is far above 5%
    sell_in = next(t for t in cov.tables if t.table == "fact_sell_in")
    assert (sell_in.rows, sell_in.excluded) == (12, 2)
    assert cov.excluded_rows == 2


def test_unreadable_amount_falls_back_to_the_larger_row_share() -> None:
    """Line 2 has no readable net amount: its value is unknown, so the share may not
    look smaller than the share of rows."""
    sell_in = pd.read_csv(GOLDEN / SELL_IN, dtype=str, keep_default_na=False)
    sell_in.loc[1, "net_invoice_amount"] = "1.234,00"
    con = golden_raw({"fact_sell_in": sell_in})
    write_load_log(con, plan_quarantine(con, [finding("fact_sell_in", 2, "FMT_DECIMAL")]))
    cov = coverage(con)
    assert not cov.value_readable
    assert cov.excluded_net_eur_abs == 0
    assert cov.excluded_share == (Decimal(1) / Decimal(12)).quantize(Decimal("0.0001"))


def test_customers_above_the_warning_level_are_named() -> None:
    con = golden_raw()
    write_load_log(con, plan_quarantine(con, [finding("fact_sell_in", 7, "SI_NO_COGS")]))
    cov = coverage(con)  # line 7 is half of C03's invoice lines (C03 has lines 7 and 12)
    assert set(cov.customers_over_warning) == {"C03"}
    assert cov.customers_over_warning["C03"] > Decimal("0.10")


def test_clean_data_has_full_coverage() -> None:
    con = golden_raw()
    cov = coverage(con)
    assert cov.excluded_share == 0 and cov.covered_share == 1
    assert not cov.over_threshold and cov.customers_over_warning == {}
