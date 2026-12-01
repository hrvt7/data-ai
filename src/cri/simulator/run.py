"""One simulator run: every table from one configuration and one random generator.

Draw order (fixed, CLAUDE.md 4.2): dimensions, assortment, promotion calendar,
order quantities, credit notes, retailer article codes, sell-out, defects (T09).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from cri.simulator.commercial import (
    PROMO_COLUMNS,
    SellIn,
    add_credit_notes,
    draw_assortment,
    generate_off_invoice,
    generate_promos,
    generate_sell_in,
)
from cri.simulator.config import SimulatorConfig
from cri.simulator.defects import DirtyRun, inject_defects
from cri.simulator.dims import generate_dimensions
from cri.simulator.sell_out import generate_sell_out, retailer_codes

__all__ = ["Simulation", "no_promos", "simulate"]


@dataclass
class Simulation:
    """Tables of a run (for :func:`cri.simulator.output.write_run`), the sell-in ground
    truth and the checkable statements of ``truths.json``."""

    tables: dict[str, pd.DataFrame]
    sell_in: SellIn
    truths: list[dict[str, object]] = field(default_factory=list)
    dirty: DirtyRun | None = None


def no_promos() -> pd.DataFrame:
    """An empty promotion calendar: a run without any promotion."""
    return pd.DataFrame(columns=list(PROMO_COLUMNS), dtype=object)


def simulate(
    config: SimulatorConfig, promos: pd.DataFrame | None = None, *, defects: bool = False
) -> Simulation:
    """Generate every table of a run from a single generator.

    ``promos=None`` draws the promotion calendar; pass a ``fact_promo`` frame (or
    :func:`no_promos`) to use a fixed one instead, e.g. in tests. ``defects=True`` also
    builds the dirty copy (T09); its draws come last, so the clean tables are the same.
    """
    from cri.simulator.truths import compute_truths  # truths reads the finished tables

    rng = config.rng()
    tables = generate_dimensions(config, rng)
    assortment = draw_assortment(config, tables, rng)
    if promos is None:
        promos = generate_promos(config, tables, assortment, rng)
    sell_in = generate_sell_in(config, tables, assortment, rng, promos)
    lines = add_credit_notes(config, tables, sell_in.lines, rng)
    mapping = retailer_codes(assortment, rng)
    tables["fact_promo"] = promos
    tables["fact_sell_in"] = lines
    tables["fact_off_invoice"] = generate_off_invoice(config, tables, lines, assortment, promos)
    tables["map_retailer_sku"] = mapping
    tables["fact_sell_out"] = generate_sell_out(config, sell_in.demand, mapping, promos, rng)
    simulation = Simulation(tables, sell_in)
    simulation.truths = compute_truths(config, simulation)
    if defects:
        simulation.dirty = inject_defects(config, tables, rng)
    return simulation
