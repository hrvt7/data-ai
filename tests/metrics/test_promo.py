"""Promotion evaluation (W12).

1. Golden: an independent pandas recomputation from the golden CSV files matches.
2. Identities: incremental contribution = promo contribution − baseline contribution.
3. Simulator: the median 20 % uplift equals the truth ``promo_uplift_20pct_median``;
   deeper discounts lift volume more; display fees are charged to display promotions.
4. Missing COGS stops the evaluation instead of producing a wrong result.
"""

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from cri import db
from cri.learning.datasets import dataset_path
from cri.metrics.promo import BASELINE_WINDOW_DAYS, promo_evaluation, promo_summary
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden"


def test_golden_matches_independent_recomputation(tmp_path: Path) -> None:
    """Recompute the golden promotion straight from the CSV files with pandas."""
    con = db.connect(dataset_path("golden", tmp_path), read_only=True)
    try:
        result = promo_evaluation(con).set_index("promo_id")
    finally:
        con.close()
    lines = pd.read_csv(GOLDEN / "fact_sell_in.csv", dtype=str, keep_default_na=False)
    promos = pd.read_csv(GOLDEN / "fact_promo.csv", dtype=str)
    cogs = pd.read_csv(GOLDEN / "fact_cogs.csv", dtype=str)
    invoices = lines[lines["document_type"] == "invoice"]
    for promo in promos.itertuples():
        line = invoices[invoices["promo_id"] == promo.promo_id].iloc[0]
        day = pd.Timestamp(line["invoice_date"])
        pair = invoices[
            (invoices["customer_id"] == promo.customer_id)
            & (invoices["sku_id"] == promo.sku_id)
            & (invoices["promo_id"] == "")
        ]
        near = pair[
            (pd.to_datetime(pair["invoice_date"]) - day).abs().dt.days <= BASELINE_WINDOW_DAYS
        ]
        units = Decimal(line["quantity_units"])
        net = Decimal(line["net_invoice_amount"])  # golden promo line is in EUR
        base_units = sum(Decimal(q) for q in near["quantity_units"]) / len(near)
        base_price = sum(Decimal(n) for n in near["net_invoice_amount"]) / sum(
            Decimal(q) for q in near["quantity_units"]
        )
        unit_cogs = Decimal(cogs.loc[cogs["sku_id"] == promo.sku_id, "cogs_per_unit_eur"].iloc[0])
        got = result.loc[promo.promo_id]
        assert got["baseline_orders"] == len(near)
        assert got["uplift"] == (units / base_units).quantize(Decimal("0.0001"))
        assert got["investment_eur"] == (units * (base_price - net / units)).quantize(
            Decimal("0.01")
        )
        incremental = net - units * unit_cogs - base_units * (base_price - unit_cogs)
        assert got["incremental_contribution_eur"] == incremental.quantize(Decimal("0.01"))
        assert got["paid_off"] == (incremental > 0)


@pytest.fixture(scope="module")
def alpenkorn(tmp_path_factory: pytest.TempPathFactory) -> tuple[list[dict], pd.DataFrame]:
    config = SimulatorConfig()
    sim = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(sim.tables, config, out, sim.truths)
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        return sim.truths, promo_evaluation(con)
    finally:
        con.close()


def test_identities(alpenkorn: tuple[list[dict], pd.DataFrame]) -> None:
    """Every evaluable promotion: incremental = promo − baseline contribution (to a cent)."""
    _, ev = alpenkorn
    ok = ev[ev["evaluable"]]
    assert len(ok) == len(ev) == 1000
    diff = ok["promo_contribution_eur"] - ok["baseline_contribution_eur"]
    assert ((diff - ok["incremental_contribution_eur"]).abs() <= Decimal("0.01")).all()
    assert (ok["paid_off"] == (ok["incremental_contribution_eur"] > 0)).all()


def test_median_uplift_equals_truth(alpenkorn: tuple[list[dict], pd.DataFrame]) -> None:
    """Same baseline definition as the simulator truth.

    Tolerance 0.0001: our uplifts are rounded to 4 places before taking the median,
    the truth takes the median of exact ratios and rounds to 6 places.
    """
    truths, ev = alpenkorn
    truth = next(t["value"] for t in truths if t["id"] == "promo_uplift_20pct_median")
    summary = promo_summary(ev).set_index(["mechanic", "depth_pct"])
    median = summary.loc[("pct_off", Decimal("0.2000")), "median_uplift"]
    assert abs(float(median) - truth) <= 0.0001


def test_deeper_discount_lifts_more(alpenkorn: tuple[list[dict], pd.DataFrame]) -> None:
    """In the demand model uplift grows with depth; the medians must follow."""
    _, ev = alpenkorn
    summary = promo_summary(ev)
    pct = summary[summary["mechanic"] == "pct_off"].sort_values("depth_pct")
    assert list(pct["median_uplift"]) == sorted(pct["median_uplift"])
    display = summary[summary["mechanic"] == "display"].iloc[0]
    assert display["fee_eur"] == Decimal("600.00") * display["promo_count"]


def test_missing_cogs_stops(tmp_path: Path) -> None:
    """Without COGS the contribution would be wrong: refuse."""
    path = dataset_path("golden", tmp_path)
    con = db.connect(path)
    try:
        con.execute("DELETE FROM core.fact_cogs WHERE sku_id = 'S03'")
        with pytest.raises(ValueError, match="önköltség nélkül"):
            promo_evaluation(con)
    finally:
        con.close()
