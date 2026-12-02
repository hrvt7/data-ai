"""Headline figures for the web app (UI audit step 2).

The web app shows one headline figure and one finding per screen. Every total it
shows comes from the engine (`headlines_view`), never from TypeScript arithmetic.
Checked on the Alpenkorn simulator: the totals agree with the detailed views they
summarise, and the pass-through total equals the planted simulator truths.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from cri import db
from cri.metrics.opportunity import opportunity_sizing
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate
from cri.views import headlines_view, pass_through_view, promotions_view

TOL = Decimal("0.005")


@pytest.fixture(scope="module")
def sim(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[dict]]:
    config = SimulatorConfig()
    run = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(run.tables, config, out, run.truths)
    return out / DATABASE_NAME, run.truths


@pytest.fixture(scope="module")
def views(sim: tuple[Path, list[dict]]) -> tuple[dict, dict, dict, object]:
    con = db.connect(sim[0], read_only=True)
    try:
        return (
            headlines_view(con),
            promotions_view(con),
            pass_through_view(con),
            opportunity_sizing(con),
        )
    finally:
        con.close()


def test_promo_headline_summarises_every_promotion(views) -> None:
    """Counts and totals equal the promotion list they summarise."""
    head, promo, _, _ = views
    rows = promo["promotions"]
    evaluable = [r for r in rows if r["evaluable"]]
    h = head["promo"]
    assert h["promo_count"] == len(rows)
    assert h["evaluable_count"] == len(evaluable)
    assert h["paid_off_count"] == sum(1 for r in evaluable if r["paid_off"])
    assert h["loss_count"] == h["evaluable_count"] - h["paid_off_count"]
    total = sum(Decimal(str(r["incremental_contribution_eur"])) for r in evaluable)
    loss = sum(
        Decimal(str(r["incremental_contribution_eur"])) for r in evaluable if not r["paid_off"]
    )
    assert abs(Decimal(str(h["incremental_contribution_eur"])) - total) <= TOL
    assert abs(Decimal(str(h["loss_eur"])) - loss) <= TOL
    assert h["loss_eur"] <= 0


def test_pass_through_headline_equals_planted_truths(sim, views) -> None:
    """Total late pass-through leakage = the simulator's planted leakage (all customers)."""
    _, truths = sim
    head, _, pt, _ = views
    planted = sum(
        Decimal(str(t["value"]))
        for t in truths
        if t["id"].startswith("late_pass_through_leakage_eur_")
    )
    h = head["pass_through"]
    assert abs(Decimal(str(h["leakage_eur"])) - planted) <= TOL
    assert h["customer_count"] == sum(1 for c in pt["by_customer"] if c["leakage_eur"] > 0)
    assert h["not_passed_through_count"] == sum(
        c["not_passed_through_count"] for c in pt["by_customer"]
    )


def test_opportunity_headline_is_the_sizing_summary(views) -> None:
    """The headline repeats opportunity sizing (ADR 0015) without recomputing it."""
    head, _, _, opp = views
    h = head["opportunity"]
    assert Decimal(str(h["total_annual_eur"])) == opp.total_annual_eur
    assert Decimal(str(h["low_annual_eur"])) == opp.low_annual_eur
    assert {k: Decimal(str(v)) for k, v in h["by_lever"].items()} == opp.by_lever
    assert h["months"] == opp.months
