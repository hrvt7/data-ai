"""One simulator run: every table from one configuration and one random generator."""

from __future__ import annotations

import pandas as pd

from cri.simulator.commercial import SellIn, generate_sell_in
from cri.simulator.config import SimulatorConfig
from cri.simulator.dims import generate_dimensions

__all__ = ["Simulation", "simulate"]


class Simulation:
    """Tables of a run (``tables``, ready for :func:`cri.simulator.output.write_run`)
    and the sell-in ground truth (``sell_in``)."""

    def __init__(self, tables: dict[str, pd.DataFrame], sell_in: SellIn) -> None:
        self.tables = tables
        self.sell_in = sell_in


def simulate(config: SimulatorConfig, promos: pd.DataFrame | None = None) -> Simulation:
    """Generate dimensions and sell-in from a single generator (CLAUDE.md 4.2).

    ``promos`` (``fact_promo`` rows) is optional until the promotion calendar of T08.
    """
    rng = config.rng()
    tables = generate_dimensions(config, rng)
    sell_in = generate_sell_in(config, tables, rng, promos)
    if promos is not None:
        tables["fact_promo"] = promos
    tables["fact_sell_in"] = sell_in.lines
    return Simulation(tables, sell_in)
