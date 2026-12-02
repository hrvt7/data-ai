"""Opportunity sizing (W16, ADR 0015).

1. Rules on hand-made frames, with values computed by hand in the docstrings.
2. Simulator: Retailer D (planted rich condition package, truth
   ``negative_contribution_customers``) has by far the largest off-invoice excess; the
   pass-through lever equals the planted leakage, scaled to a year.
3. Totals: levers add up, cautious = half, annual = period × 12 / months.
"""

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from cri import db
from cri.metrics import opportunity as opp
from cri.metrics.opportunity import LEVERS, REALIZATION_LOW, opportunity_sizing
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate


def wf(rows: list[tuple[str, str, str]]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"customer_id": c, "net_invoice_eur": Decimal(n), "off_invoice_eur": Decimal(o)}
            for c, n, o in rows
        ]
    )


def test_off_invoice_excess_against_channel_peers() -> None:
    """X: 300 off on 1000 net; peers Y+Z: (50+150)/(1000+1000) = 10 %.
    Excess = 300 − 0.10 × 1000 = 200. Y and Z are below their own benchmarks.
    S is alone in its channel: no estimate."""
    frame = wf(
        [("X", "1000", "300"), ("Y", "1000", "50"), ("Z", "1000", "150"), ("S", "500", "200")]
    )
    found, skipped = opp._off_invoice(frame, {"X": "d", "Y": "d", "Z": "d", "S": "w"})
    assert [(s, a) for s, a, _ in found] == [("X", Decimal("200"))]
    assert found[0][2]["benchmark_rate"] == Decimal("0.1000")
    assert found[0][2]["peers"] == ["Y", "Z"]
    assert skipped == [{"lever": "off_invoice_excess", "scope": "S", "reason": "no_channel_peer"}]


def test_small_gaps_are_not_excess() -> None:
    """A: 6.9 % vs peer 6.2 %: 0.7 pp, below the 1 pp materiality – not reported."""
    frame = wf([("A", "1000", "69"), ("B", "1000", "62")])
    found, _ = opp._off_invoice(frame, {"A": "g", "B": "g"})
    assert found == []


def test_only_loss_making_promotion_types() -> None:
    """pct_off 30 %: −10 + 4 = −6 → opportunity 6; pct_off 20 %: +5 → none;
    not evaluable promotions do not count."""
    ev = pd.DataFrame(
        [
            {"mechanic": "pct_off", "depth_pct": 0.3, "evaluable": True, "paid_off": False,
             "incremental_contribution_eur": Decimal("-10")},
            {"mechanic": "pct_off", "depth_pct": 0.3, "evaluable": True, "paid_off": True,
             "incremental_contribution_eur": Decimal("4")},
            {"mechanic": "pct_off", "depth_pct": 0.3, "evaluable": False, "paid_off": False,
             "incremental_contribution_eur": Decimal("-100")},
            {"mechanic": "pct_off", "depth_pct": 0.2, "evaluable": True, "paid_off": True,
             "incremental_contribution_eur": Decimal("5")},
        ]
    )  # fmt: skip
    found = opp._promotions(ev)
    assert [(s, a) for s, a, _ in found] == [("pct_off:0.3", Decimal("6"))]
    assert found[0][2]["paid_off_count"] == 1


@pytest.fixture(scope="module")
def summary(tmp_path_factory: pytest.TempPathFactory):
    config = SimulatorConfig()
    sim = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(sim.tables, config, out, sim.truths)
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        return sim.truths, opportunity_sizing(con)
    finally:
        con.close()


def test_retailer_d_has_the_largest_off_invoice_excess(summary) -> None:
    truths, s = summary
    assert "Retailer D" in next(
        t["claim"] for t in truths if t["id"] == "negative_contribution_customers"
    )
    off = [i for i in s.items if i.lever == "off_invoice_excess"]
    assert off[0].scope == "C04"
    assert off[0].annual_eur > 10 * sum((i.annual_eur for i in off[1:]), Decimal(0))


def test_pass_through_lever_equals_planted_leakage(summary) -> None:
    truths, s = summary
    planted = sum(
        (
            Decimal(str(t["value"]))
            for t in truths
            if t["id"].startswith("late_pass_through_leakage")
        ),
        Decimal(0),
    )
    period = sum((i.period_eur for i in s.items if i.lever == "late_pass_through"), Decimal(0))
    assert abs(period - planted) <= Decimal("0.005") * 7


def test_totals_and_annualisation(summary) -> None:
    _, s = summary
    assert s.months == 24
    assert s.annual_factor == Decimal("0.5")
    assert set(s.by_lever) == set(LEVERS)
    assert sum(s.by_lever.values(), Decimal(0)) == s.total_annual_eur
    assert s.low_annual_eur == (s.total_annual_eur * REALIZATION_LOW).quantize(Decimal("0.01"))
    for item in s.items:
        assert item.annual_eur > 0
        assert abs(item.annual_eur - item.period_eur * s.annual_factor) <= Decimal("0.01")
    assert s.share_of_contribution == (s.total_annual_eur / s.contribution_annual_eur).quantize(
        Decimal("0.0001")
    )


def test_empty_core_layer_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(opp, "price_waterfall", lambda con: pd.DataFrame())
    with pytest.raises(ValueError, match="nothing to size"):
        opportunity_sizing(None)
