"""Shared fixtures for the workspace tests: golden files and simulator deliveries."""

from pathlib import Path

import pytest

from cri.simulator.config import SimulatorConfig
from cri.simulator.output import write_run
from cri.simulator.run import Simulation, simulate

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "data" / "golden"


def as_files(paths: list[Path]) -> list[tuple[str, bytes]]:
    return [(p.name, p.read_bytes()) for p in sorted(paths)]


@pytest.fixture(scope="session")
def golden_files() -> list[tuple[str, bytes]]:
    return as_files(list(GOLDEN.glob("*.csv")))


@pytest.fixture(scope="session")
def alpenkorn(tmp_path_factory: pytest.TempPathFactory) -> tuple[Simulation, Path]:
    """Seed 42 with defects, written as clean and dirty delivery CSVs."""
    config = SimulatorConfig()
    sim = simulate(config, defects=True)
    out = tmp_path_factory.mktemp("alpenkorn")
    write_run(sim.tables, config, out / "clean", sim.truths)
    write_run(sim.dirty.frames, config, out / "dirty", load_core=False, defects=sim.dirty.defects)
    return sim, out
