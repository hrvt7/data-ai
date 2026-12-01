"""Price–volume–mix bridge (W11).

1. Invariants (Hypothesis): components add up exactly to the total change; item rows
   add up to the components.
2. Pure cases: a pure price, volume or mix change lands entirely in that component.
3. Golden: the total change equals the hand-checked golden net revenue change.
4. Simulator: the general list-price increase shows up as a positive price effect.
"""

import csv
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cri import db
from cri.learning.datasets import dataset_path
from cri.metrics.pvm import COMPONENTS, pvm
from cri.metrics.waterfall import price_waterfall
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate

ROOT = Path(__file__).resolve().parents[2]
BASE, CURRENT = ("2026-01", "2026-01"), ("2026-02", "2026-02")


def frame(rows: list[tuple[str, str, str, int, str]]) -> pd.DataFrame:
    """Minimal waterfall rows: customer, sku, month, units, net invoice EUR."""
    return pd.DataFrame(
        [
            {"customer_id": c, "sku_id": s, "month": m, "units": u, "net_invoice_eur": Decimal(n)}
            for c, s, m, u, n in rows
        ]
    )


def change_of(data: pd.DataFrame) -> Decimal:
    cur = sum(data.loc[data["month"] == "2026-02", "net_invoice_eur"], Decimal(0))
    base = sum(data.loc[data["month"] == "2026-01", "net_invoice_eur"], Decimal(0))
    return cur - base


@settings(max_examples=150, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.sampled_from(["C1", "C2"]),
            st.sampled_from(["A", "B", "C", "D"]),
            st.sampled_from(["2026-01", "2026-02"]),
            st.integers(min_value=-20, max_value=400),
            st.decimals(min_value=-500, max_value=5000, places=2, allow_nan=False),
        ),
        min_size=1,
        max_size=30,
    )
)
def test_components_add_up_exactly(rows: list) -> None:
    """Whatever the data, the six components equal the total change to the cent."""
    data = frame([(c, s, m, u, str(n)) for c, s, m, u, n in rows])
    if set(data["month"]) != {"2026-01", "2026-02"}:
        with pytest.raises(ValueError):
            pvm(data, BASE, CURRENT)
        return
    result = pvm(data, BASE, CURRENT)
    assert set(result.components) == set(COMPONENTS)
    assert sum(result.components.values()) == result.change_eur
    assert result.change_eur == change_of(data).quantize(Decimal("0.01"))
    for name in COMPONENTS:
        unrounded = sum(result.items[f"{name}_eur"], Decimal(0))
        assert abs(unrounded - result.components[name]) <= Decimal("0.05")


def test_pure_price_change() -> None:
    """Same units, higher prices: everything is price."""
    data = frame(
        [
            ("C1", "A", "2026-01", 10, "100.00"),
            ("C1", "B", "2026-01", 30, "600.00"),
            ("C1", "A", "2026-02", 10, "110.00"),
            ("C1", "B", "2026-02", 30, "630.00"),
        ]
    )
    result = pvm(data, BASE, CURRENT)
    assert result.components["price"] == result.change_eur
    assert result.components["volume"] == result.components["mix"] == 0


def test_pure_volume_change() -> None:
    """Every item doubles at unchanged prices: everything is volume."""
    data = frame(
        [
            ("C1", "A", "2026-01", 10, "100.00"),
            ("C1", "B", "2026-01", 30, "600.00"),
            ("C1", "A", "2026-02", 20, "200.00"),
            ("C1", "B", "2026-02", 60, "1200.00"),
        ]
    )
    result = pvm(data, BASE, CURRENT)
    assert result.components["volume"] == result.change_eur
    assert result.components["price"] == result.components["mix"] == 0


def test_pure_mix_change() -> None:
    """Same total units, shifted to the dearer item at unchanged prices: everything is mix."""
    data = frame(
        [
            ("C1", "A", "2026-01", 30, "300.00"),
            ("C1", "B", "2026-01", 10, "200.00"),
            ("C1", "A", "2026-02", 10, "100.00"),
            ("C1", "B", "2026-02", 30, "600.00"),
        ]
    )
    result = pvm(data, BASE, CURRENT)
    assert result.change_eur > 0
    assert result.components["mix"] == result.change_eur
    assert result.components["price"] == result.components["volume"] == 0


def test_new_lost_and_not_bridged_items() -> None:
    """New and delisted items and items with only returns are separate, never hidden."""
    data = frame(
        [
            ("C1", "A", "2026-01", 10, "100.00"),
            ("C1", "A", "2026-02", 10, "100.00"),
            ("C1", "OLD", "2026-01", 5, "80.00"),
            ("C1", "NEW", "2026-02", 4, "60.00"),
            ("C1", "RET", "2026-01", 3, "30.00"),
            ("C1", "RET", "2026-02", -2, "-20.00"),
        ]
    )
    c = pvm(data, BASE, CURRENT).components
    assert c["lost"] == Decimal("-80.00")
    assert c["new"] == Decimal("60.00")
    assert c["not_bridged"] == Decimal("-50.00")
    assert c["price"] == c["volume"] == c["mix"] == 0


def test_item_grain_option() -> None:
    """At SKU grain, a shift between customers of one SKU is not mix."""
    data = frame(
        [
            ("C1", "A", "2026-01", 10, "100.00"),
            ("C2", "A", "2026-01", 10, "120.00"),
            ("C1", "A", "2026-02", 20, "200.00"),
            ("C2", "A", "2026-02", 0, "0.00"),
        ]
    )
    by_sku = pvm(data, BASE, CURRENT, by=("sku_id",)).components
    assert by_sku["mix"] == 0
    assert by_sku["price"] < 0  # the average price of SKU A fell
    by_customer = pvm(data, BASE, CURRENT).components
    assert by_customer["not_bridged"] == Decimal("-120.00")  # C2 had zero units


def test_invalid_periods() -> None:
    """Overlapping, reversed or empty periods are refused, not reported as zero."""
    data = frame([("C1", "A", "2026-01", 1, "1.00"), ("C1", "A", "2026-02", 1, "1.00")])
    with pytest.raises(ValueError, match="fedheti"):
        pvm(data, ("2026-01", "2026-02"), ("2026-02", "2026-03"))
    with pytest.raises(ValueError, match="Hibás időszak"):
        pvm(data, ("2026-01", "2026-01"), ("2026-03", "2026-02"))
    with pytest.raises(ValueError, match="nincs értékesítés"):
        pvm(data, ("2025-01", "2025-01"), CURRENT)


def test_golden_total_change(tmp_path: Path) -> None:
    """April vs March on the golden data: the change equals the hand-checked net revenue."""
    con = db.connect(dataset_path("golden", tmp_path), read_only=True)
    try:
        waterfall = price_waterfall(con)
    finally:
        con.close()
    path = ROOT / "data" / "golden" / "expected" / "customer_month_summary.csv"
    with path.open(encoding="utf-8") as f:
        expected = list(csv.DictReader(f))
    net = {
        m: sum(Decimal(r["net_invoice_amount_eur"]) for r in expected if r["month"] == m)
        for m in ("2026-03", "2026-04")
    }
    result = pvm(waterfall, ("2026-03", "2026-03"), ("2026-04", "2026-04"))
    assert result.base_revenue_eur == net["2026-03"]
    assert result.current_revenue_eur == net["2026-04"]
    assert sum(result.components.values()) == net["2026-04"] - net["2026-03"]


@pytest.fixture(scope="module")
def alpenkorn_waterfall(tmp_path_factory: pytest.TempPathFactory) -> pd.DataFrame:
    config = SimulatorConfig()
    sim = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(sim.tables, config, out, sim.truths)
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        return price_waterfall(con)
    finally:
        con.close()


def test_price_increase_shows_as_price_effect(alpenkorn_waterfall: pd.DataFrame) -> None:
    """Feb–Nov 2026 vs Feb–Nov 2025: the price effect is positive and near the increase.

    Tolerance: the simulator raised list prices by 3–8% per SKU (5.3% on average,
    truth ``price_increase_avg_pct``) from 2026-01-19. Net prices also move with
    customer-specific discounts, promotions and delayed pass-through (up to 8 weeks),
    so the price effect relative to the base revenue of continuing items is expected
    between 2% and 8%, not exactly 5.3%.
    """
    result = pvm(alpenkorn_waterfall, ("2025-02", "2025-11"), ("2026-02", "2026-11"))
    items = result.items
    continuing = items[(items["base_units"] > 0) & (items["current_units"] > 0)]
    share = result.components["price"] / sum(continuing["base_revenue_eur"], Decimal(0))
    assert Decimal("0.02") <= share <= Decimal("0.08")
    assert sum(result.components.values()) == result.change_eur
