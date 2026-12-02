"""BI export for Metabase (ADR 0019).

The BI tool only displays: the exported tables must equal the engine's results, and
the catalog must open in a fresh DuckDB without touching the upload's database.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from cri import db
from cri.bi import BI_TABLES, export_bi, publish
from cri.metrics.promo import promo_evaluation
from cri.metrics.waterfall import price_waterfall
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate

TOL = Decimal("0.005")


@pytest.fixture(scope="module")
def exported(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    config = SimulatorConfig()
    run = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(run.tables, config, out, run.truths)
    database = out / DATABASE_NAME
    bi = tmp_path_factory.mktemp("bi")
    con = db.connect(database, read_only=True)
    try:
        export_bi(con, bi)
    finally:
        con.close()
    return database, bi


def test_every_table_is_written_and_no_temporary_file_is_left(exported) -> None:
    _, bi = exported
    for table in BI_TABLES:
        assert (bi / f"{table.name}.parquet").is_file()
    assert not list(bi.glob(".*.tmp"))
    assert (bi / "catalog.sql").is_file()


def test_catalog_opens_in_a_fresh_database(exported) -> None:
    """The catalog's views read the Parquet files; descriptions are attached."""
    _, bi = exported
    con = duckdb.connect()
    con.execute((bi / "catalog.sql").read_text("utf-8"))
    names = {
        r[0]
        for r in con.execute("SELECT view_name FROM duckdb_views() WHERE NOT internal").fetchall()
    }
    assert names == {t.name for t in BI_TABLES}
    comment = con.execute(
        "SELECT comment FROM duckdb_views() WHERE view_name = 'gold_price_waterfall'"
    ).fetchone()[0]
    assert comment.startswith("Árlépcső")


def test_waterfall_and_promotions_equal_the_engine(exported) -> None:
    """Same rows and same totals as the engine's own results (money stays DECIMAL)."""
    database, bi = exported
    engine = db.connect(database, read_only=True)
    try:
        waterfall = price_waterfall(engine)
        promotions = promo_evaluation(engine)
    finally:
        engine.close()
    con = duckdb.connect()
    con.execute((bi / "catalog.sql").read_text("utf-8"))
    rows, contribution = con.execute(
        "SELECT count(*), sum(contribution_eur) FROM gold_price_waterfall"
    ).fetchone()
    assert rows == len(waterfall)
    assert abs(contribution - sum(waterfall["contribution_eur"], Decimal(0))) <= TOL
    kind = con.execute(
        "SELECT data_type FROM information_schema.columns "
        "WHERE table_name = 'gold_price_waterfall' AND column_name = 'contribution_eur'"
    ).fetchone()[0]
    assert kind.startswith("DECIMAL")
    assert con.execute("SELECT count(*) FROM gold_promotions").fetchone()[0] == len(promotions)


def test_publish_points_the_catalog_at_the_stable_folder(exported, tmp_path: Path) -> None:
    """The stable folder gets the same tables; its catalog reads its own files only."""
    _, bi = exported
    target = tmp_path / "bi" / "current"
    publish(bi, target)
    for table in BI_TABLES:
        assert (target / f"{table.name}.parquet").read_bytes() == (
            bi / f"{table.name}.parquet"
        ).read_bytes()
    catalog = (target / "catalog.sql").read_text("utf-8")
    assert str(target.resolve()) in catalog and str(bi.resolve()) not in catalog
    assert not list(target.glob(".*.tmp"))
