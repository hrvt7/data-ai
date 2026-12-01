"""Price waterfall and customer profitability (W03).

1. Golden: every step equals the hand-calculated customer × month result (T05).
2. Invariants: the steps add up exactly on every row (Hypothesis for the allocation).
3. Simulator: the contribution margins equal the independently computed truths, and
   Retailer D is the negative-contribution customer.
"""

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cri import db
from cri.learning.datasets import dataset_path
from cri.metrics.waterfall import (
    MEASURES,
    customer_profitability,
    price_waterfall,
    split_amount,
    unallocated_off_invoice,
)
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = ROOT / "data" / "golden" / "expected" / "customer_month_summary.csv"


@pytest.fixture(scope="module")
def golden(tmp_path_factory: pytest.TempPathFactory) -> pd.DataFrame:
    con = db.connect(dataset_path("golden", tmp_path_factory.mktemp("c")), read_only=True)
    try:
        return price_waterfall(con)
    finally:
        con.close()


@pytest.fixture(scope="module")
def alpenkorn(tmp_path_factory: pytest.TempPathFactory):
    config = SimulatorConfig()
    sim = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(sim.tables, config, out, sim.truths)
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        return sim, price_waterfall(con), unallocated_off_invoice(con)
    finally:
        con.close()


def test_golden_customer_month_matches_the_hand_calculation(golden: pd.DataFrame) -> None:
    expected = pd.read_csv(EXPECTED, dtype=str).set_index(["customer_id", "month"])
    actual = customer_profitability(golden, ("customer_id", "month")).set_index(
        ["customer_id", "month"]
    )
    assert set(actual.index) == set(expected.index)
    pairs = {
        "net_invoice_amount_eur": actual["net_invoice_eur"],
        "list_price_variance_total_eur": actual["price_deviation_eur"],
        "cogs_eur": actual["cogs_eur"],
        "gross_margin_eur": actual["net_invoice_eur"] - actual["cogs_eur"],
        "off_invoice_eur": actual["off_invoice_eur"],
        "margin_after_off_invoice_eur": actual["contribution_eur"],
    }
    for column, values in pairs.items():
        for key in expected.index:
            assert values[key] == Decimal(expected.loc[key, column]), (column, key)


@pytest.mark.parametrize("which", ["golden", "alpenkorn"])
def test_steps_add_up_exactly_on_every_row(which: str, golden, alpenkorn) -> None:
    frame = golden if which == "golden" else alpenkorn[1]
    for r in frame.itertuples(index=False):
        assert r.list_revenue_eur - r.price_deviation_eur == r.gross_amount_eur
        assert r.gross_amount_eur - r.on_invoice_discount_eur == r.net_invoice_eur
        assert r.net_invoice_eur - r.off_invoice_eur == r.net_net_eur
        assert r.net_net_eur - r.cogs_eur == r.contribution_eur
        for m in MEASURES:
            if m.endswith("_eur"):
                value = getattr(r, m)
                assert value == value.quantize(Decimal("0.01"))


def test_all_off_invoice_is_allocated_to_the_cent(alpenkorn) -> None:
    sim, waterfall, unallocated = alpenkorn
    terms = sim.tables["fact_off_invoice"]
    assert unallocated.empty
    # All simulator terms are in EUR except the CHF customer's, which the truths cover.
    assert waterfall["off_invoice_eur"].sum() > 0
    per_customer = waterfall.groupby("customer_id")["off_invoice_eur"].sum()
    eur_terms = terms[terms["currency"] == "EUR"].groupby("customer_id")["amount"].sum()
    for customer, amount in eur_terms.items():
        assert per_customer[customer] == amount


def test_contribution_margins_equal_the_simulator_truths(alpenkorn) -> None:
    sim, waterfall, _ = alpenkorn
    truths = {t["id"]: t["value"] for t in sim.truths}
    profit = customer_profitability(waterfall).set_index("customer_id")
    for customer, row in profit.iterrows():
        assert (
            abs(float(row["contribution_margin"]) - truths[f"contribution_margin_{customer}"])
            <= 0.0001
        )
    negative = sorted(profit.index[profit["contribution_eur"] < 0])
    assert ",".join(negative) == truths["negative_contribution_customers"] == "C04"


def test_ratios(golden: pd.DataFrame) -> None:
    profit = customer_profitability(golden).set_index("customer_id")
    c01 = profit.loc["C01"]
    assert c01["net_price_per_unit_eur"] == (c01["net_invoice_eur"] / c01["units"]).quantize(
        Decimal("0.0001")
    )
    assert c01["discount_rate"] == (
        (c01["price_deviation_eur"] + c01["on_invoice_discount_eur"]) / c01["list_revenue_eur"]
    ).quantize(Decimal("0.0001"))


def test_missing_cogs_stops_the_calculation(tmp_path: Path) -> None:
    con = db.connect(dataset_path("golden", tmp_path), read_only=False)  # a private copy
    try:
        con.execute("DELETE FROM core.fact_cogs WHERE sku_id = 'S03'")
        with pytest.raises(ValueError, match="without COGS"):
            price_waterfall(con)
    finally:
        con.close()


@settings(max_examples=200, deadline=None)
@given(
    amount=st.decimals(min_value="0.01", max_value="1000000", places=2),
    weights=st.lists(
        st.decimals(min_value="0.01", max_value="100000", places=2), min_size=1, max_size=12
    ),
)
def test_split_amount_always_adds_up_to_the_cent(amount: Decimal, weights: list[Decimal]) -> None:
    shares = split_amount(amount, {(i,): w for i, w in enumerate(weights)})
    assert sum(shares.values()) == amount
    assert all(s == s.quantize(Decimal("0.01")) for s in shares.values())
    total = sum(weights)
    for i, w in enumerate(weights):
        assert abs(shares[(i,)] - amount * w / total) <= Decimal("0.01") * len(weights)


def test_split_amount_needs_a_positive_weight() -> None:
    with pytest.raises(ValueError):
        split_amount(Decimal("10"), {("a",): Decimal(0)})
