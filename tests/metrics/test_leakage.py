"""Revenue leakage: late pass-through of list price increases (W13).

1. Simulator: the engine finds, from the data alone, exactly the planted delays and
   leakage amounts of ``truths.json`` (every EUR customer).
2. Cases on a minimal database: on time, late, never passed through, promotions and
   price decreases ignored, CHF lines converted with their own rate.
"""

from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from cri import db
from cri.metrics.leakage import late_pass_through, leakage_by_customer
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate


@pytest.fixture(scope="module")
def alpenkorn(tmp_path_factory: pytest.TempPathFactory):
    config = SimulatorConfig()
    sim = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(sim.tables, config, out, sim.truths)
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        return sim.truths, late_pass_through(con)
    finally:
        con.close()


def test_detects_planted_leakage_exactly(alpenkorn) -> None:
    """Delays and amounts equal the simulator truths for every customer with a truth."""
    truths, findings = alpenkorn
    summary = leakage_by_customer(findings).set_index("customer_id")
    truth = {t["id"]: t["value"] for t in truths}
    checked = 0
    for customer_id, row in summary.iterrows():
        first = truth.get(f"pass_through_first_new_price_{customer_id}")
        if first is None:
            continue  # the simulator states no truth for non-EUR customers
        checked += 1
        assert row["first_new_price_date"].isoformat() == str(first)
        expected = truth.get(f"late_pass_through_leakage_eur_{customer_id}", Decimal(0))
        assert abs(row["leakage_eur"] - Decimal(str(expected))) <= Decimal("0.005")
    assert checked == 7


def test_on_time_customers_have_no_late_lines(alpenkorn) -> None:
    """Customers that got the increase immediately show no late line."""
    _, findings = alpenkorn
    on_time = findings[findings["customer_id"] == "C01"]
    assert set(on_time["status"]) == {"on_time"}
    assert on_time["late_lines"].sum() == 0


def make_db(lines: list[tuple], prices: list[tuple]) -> duckdb.DuckDBPyConnection:
    """A minimal in-memory core layer with only the columns the detector reads."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute(
        "CREATE TABLE core.dim_price_list (sku_id VARCHAR, valid_from DATE, "
        "valid_to DATE, list_price_eur DECIMAL(18,4))"
    )
    con.execute(
        "CREATE TABLE core.fact_sell_in (invoice_line_id INTEGER, customer_id VARCHAR, "
        "sku_id VARCHAR, invoice_date DATE, document_type VARCHAR, promo_id VARCHAR, "
        "invoice_unit_price DECIMAL(18,4), currency VARCHAR, quantity_units INTEGER, "
        "fx_rate_used DECIMAL(18,6))"
    )
    con.executemany("INSERT INTO core.dim_price_list VALUES (?, ?, ?, ?)", prices)
    for n, (cust, day, price, units, *rest) in enumerate(lines, start=1):
        promo = rest[0] if rest else None
        currency, fx = (rest[1], rest[2]) if len(rest) > 1 else ("EUR", "1")
        con.execute(
            "INSERT INTO core.fact_sell_in VALUES (?, ?, 'A', ?, 'invoice', ?, ?, ?, ?, ?)",
            [n, cust, day, promo, price, currency, units, fx],
        )
    return con


PRICES = [("A", "2026-01-01", "2026-01-31", "2.00"), ("A", "2026-02-01", None, "2.20")]


def test_cases_on_minimal_data() -> None:
    con = make_db(
        [
            ("ON", "2026-01-20", "1.80", 10),
            ("ON", "2026-02-02", "1.98", 10),
            ("LATE", "2026-01-25", "2.00", 10),
            ("LATE", "2026-02-03", "2.00", 5),
            ("LATE", "2026-02-05", "1.60", 50, "P1"),  # promotion: ignored
            ("LATE", "2026-02-10", "2.00", 7),
            ("LATE", "2026-02-17", "2.20", 10),
            ("NEVER", "2026-01-26", "1.90", 10),
            ("NEVER", "2026-02-09", "1.90", 4),
            ("CHF", "2026-01-27", "2.00", 10, None, "CHF", "1.05"),
            ("CHF", "2026-02-04", "2.00", 10, None, "CHF", "1.05"),
            ("CHF", "2026-02-11", "2.10", 10, None, "CHF", "1.06"),
        ],
        PRICES,
    )
    f = late_pass_through(con).set_index("customer_id")
    assert f.loc["ON", "status"] == "on_time"
    assert f.loc["ON", "delay_days"] == 1
    late = f.loc["LATE"]
    assert (late["status"], late["late_lines"], late["late_units"]) == ("late", 2, 12)
    assert late["leakage_eur"] == (Decimal("0.20") * 12).quantize(Decimal("0.01"))
    assert late["delay_days"] == 16
    never = f.loc["NEVER"]
    assert never["status"] == "not_passed_through"
    assert never["leakage_eur"] is None  # new price unknown: not estimated
    assert never["late_lines"] == 1
    chf = f.loc["CHF"]
    assert chf["leakage_eur"] == (Decimal("0.10") * 10 * Decimal("1.05")).quantize(Decimal("0.01"))


def test_price_decrease_is_not_an_increase() -> None:
    con = make_db(
        [("X", "2026-01-20", "2.00", 10), ("X", "2026-02-03", "2.00", 10)],
        [("A", "2026-01-01", "2026-01-31", "2.00"), ("A", "2026-02-01", None, "1.90")],
    )
    assert late_pass_through(con).empty


def test_golden_price_increase(tmp_path: Path) -> None:
    """Golden S01 rises from 4.00 to 4.20 on 2026-04-01 (dim_price_list.csv).

    From fact_sell_in.csv: C01 is invoiced 4.20 on 04-06 and C02 4.00 (was 3.90) on
    04-07 – both received a higher price at their first order; C03 (CHF) is still
    invoiced 4.00 CHF on 04-14 – not passed through.
    """
    from cri.learning.datasets import dataset_path

    con = db.connect(dataset_path("golden", tmp_path), read_only=True)
    try:
        f = late_pass_through(con).set_index("customer_id")
    finally:
        con.close()
    assert f.loc["C01", "status"] == "on_time"
    assert f.loc["C02", "status"] == "on_time"
    assert f.loc["C03", "status"] == "not_passed_through"
    assert f.loc["C02", "old_price"] == Decimal("3.9000")
    assert f.loc["C01", "new_price"] == Decimal("4.2000")
