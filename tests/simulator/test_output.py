"""Simulator output (T06): delivery CSVs, DuckDB raw and core layers, Parquet, manifest."""

import hashlib
import json
from pathlib import Path

import duckdb
import pytest

from cri import db
from cri.schema.contracts import validate_database
from cri.simulator.config import SimulatorConfig
from cri.simulator.dims import DIMENSION_TABLES, generate_dimensions
from cri.simulator.output import DATABASE_NAME, write_run


def _run(out: Path, seed: int = 42) -> dict:
    config = SimulatorConfig(seed=seed)
    manifest = write_run(generate_dimensions(config), config, out)
    return json.loads(manifest.read_text("utf-8"))


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict]:
    out = tmp_path_factory.mktemp("sim") / "run"
    return out, _run(out)


def test_writes_delivery_parquet_database_and_manifest(run: tuple[Path, dict]) -> None:
    out, manifest = run
    assert (out / DATABASE_NAME).is_file()
    for table in DIMENSION_TABLES:
        assert (out / "parquet" / f"{table}.parquet").is_file()
        if table != "dim_calendar":  # the calendar is ours, nobody delivers it
            assert (out / "delivery" / f"{table}.csv").is_file()
    assert not (out / "delivery" / "dim_calendar.csv").exists()
    assert set(manifest["row_counts"]) == set(DIMENSION_TABLES)
    assert manifest["seed"] == 42


def test_manifest_hashes_match_the_files(run: tuple[Path, dict]) -> None:
    out, manifest = run
    assert len(manifest["files"]) == 2 * len(DIMENSION_TABLES) - 1
    for relative, sha in manifest["files"].items():
        assert hashlib.sha256((out / relative).read_bytes()).hexdigest() == sha


def test_raw_layer_has_lineage_and_passes_contracts(run: tuple[Path, dict]) -> None:
    out, manifest = run
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        rows = con.execute(
            "SELECT DISTINCT source_file, file_sha256, ingested_at FROM raw.dim_product"
        ).fetchall()
        assert len(rows) == 1
        source_file, sha, ingested_at = rows[0]
        assert source_file == "delivery/dim_product.csv"
        assert sha == manifest["files"][source_file]
        assert ingested_at.isoformat() == manifest["generated_at"]
        source_rows = [
            r[0] for r in con.execute("SELECT source_row FROM raw.dim_product").fetchall()
        ]
        assert sorted(source_rows) == list(range(1, 49))
        report = validate_database(con)
        assert report.findings == [], report.to_markdown()
    finally:
        con.close()


def test_core_layer_matches_raw_and_parquet(run: tuple[Path, dict]) -> None:
    out, manifest = run
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        for table in DIMENSION_TABLES:
            core = con.execute(f"SELECT count(*) FROM core.{table}").fetchone()[0]
            assert core == manifest["row_counts"][table]
            parquet = (out / "parquet" / f"{table}.parquet").as_posix()
            assert con.execute(f"SELECT count(*) FROM '{parquet}'").fetchone()[0] == core
            if table != "dim_calendar":
                raw = con.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0]
                assert raw == core
        # Types survive the cast: money stays DECIMAL, dates stay DATE.
        types = dict(
            con.execute("DESCRIBE core.dim_price_list").fetchall()[i][:2] for i in range(4)
        )
        assert types["list_price_eur"] == "DECIMAL(18,4)"
        parquet = (out / "parquet" / "dim_price_list.parquet").as_posix()
        described = {
            r[0]: r[1] for r in con.execute(f"DESCRIBE SELECT * FROM '{parquet}'").fetchall()
        }
        assert described["list_price_eur"] == "DECIMAL(18,4)"
        assert described["valid_from"] == "DATE"
    finally:
        con.close()


def test_same_seed_gives_byte_identical_files(run: tuple[Path, dict], tmp_path: Path) -> None:
    _, manifest = run
    again = _run(tmp_path / "again")
    assert again == manifest  # includes the SHA-256 of every CSV and Parquet file


def test_different_seed_gives_different_files(run: tuple[Path, dict], tmp_path: Path) -> None:
    _, manifest = run
    other = _run(tmp_path / "other", seed=7)
    assert (
        other["files"]["delivery/dim_price_list.csv"]
        != manifest["files"]["delivery/dim_price_list.csv"]
    )
    # Fixed inputs do not depend on the seed.
    assert (
        other["files"]["delivery/dim_customer.csv"]
        == manifest["files"]["delivery/dim_customer.csv"]
    )


def test_refuses_to_overwrite(run: tuple[Path, dict]) -> None:
    out, _ = run
    with pytest.raises(FileExistsError):
        _run(out)


def test_empty_existing_directory_is_accepted(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    _run(tmp_path / "empty")
    con = duckdb.connect(str(tmp_path / "empty" / DATABASE_NAME), read_only=True)
    try:
        assert con.execute("SELECT count(*) FROM core.dim_customer").fetchone()[0] == 8
    finally:
        con.close()
