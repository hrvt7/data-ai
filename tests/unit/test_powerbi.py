"""Power BI spike export (T13): files, Power Query scripts and control totals."""

from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from cri import db
from cri.cli import main
from cri.learning.datasets import dataset_path
from cri.powerbi import SPIKE_TABLES, export_spike, m_type, totals_from_files

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def golden_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return dataset_path("golden", tmp_path_factory.mktemp("cache"))


@pytest.fixture(scope="module")
def export(golden_db: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("spike") / "out"
    export_spike(golden_db, out)
    return out


def read_totals(folder: Path) -> dict[tuple[str, str], Decimal]:
    totals = pd.read_csv(folder / "control_totals.csv", dtype=str)
    return {(r.check, r.key): Decimal(r.value) for r in totals.itertuples()}


def test_export_writes_parquet_csv_and_m_for_every_table(export: Path) -> None:
    for table in SPIKE_TABLES:
        assert (export / "parquet" / f"{table}.parquet").is_file()
        assert (export / "csv" / f"{table}.csv").is_file()
        for kind in ("parquet", "csv"):
            assert (export / "m" / f"{table}_{kind}.pq").is_file()


def test_net_total_matches_the_hand_checked_golden_result(export: Path) -> None:
    """The control total equals the sum of the hand-checked EUR values (T05)."""
    golden = pd.read_csv(ROOT / "data/golden/expected/sell_in_enrichment.csv", dtype=str)
    expected = sum((Decimal(v) for v in golden["net_invoice_amount_eur"]), Decimal(0))
    assert read_totals(export)[("total", "net_invoice_amount_eur")] == expected
    assert read_totals(export)[("row_count", "fact_sell_in")] == len(golden)


@pytest.mark.parametrize("kind", ["parquet", "csv"])
def test_files_reproduce_the_control_totals(export: Path, kind: str) -> None:
    """Nothing is lost on the way to Parquet or CSV: totals recomputed from the files
    equal the totals computed in the database (to the cent)."""
    expected = read_totals(export)
    actual = totals_from_files(export, kind)
    assert set(actual) == set(expected)
    for key, value in expected.items():
        assert abs(Decimal(actual[key]) - value) <= Decimal("0.005"), key


def test_parquet_keeps_exact_types(export: Path) -> None:
    con = duckdb.connect()
    try:
        path = (export / "parquet" / "fact_sell_in.parquet").as_posix()
        rows = con.execute(f"DESCRIBE SELECT * FROM '{path}'").fetchall()
        types = {r[0]: r[1] for r in rows}
    finally:
        con.close()
    assert types["net_invoice_amount_eur"] == "DECIMAL(18,2)"
    assert types["invoice_unit_price_eur"] == "DECIMAL(18,4)"
    assert types["invoice_date"] == "DATE"


@pytest.mark.parametrize(
    ("duckdb_type", "expected"),
    [
        ("DECIMAL(18,2)", "Currency.Type"),
        ("DECIMAL(18,4)", "Currency.Type"),
        ("DECIMAL(18,6)", "type number"),
        ("DATE", "type date"),
        ("BOOLEAN", "type logical"),
        ("INTEGER", "Int64.Type"),
        ("BIGINT", "Int64.Type"),
        ("SMALLINT", "Int64.Type"),
        ("VARCHAR", "type text"),
    ],
)
def test_m_types(duckdb_type: str, expected: str) -> None:
    assert m_type(duckdb_type) == expected


@pytest.mark.parametrize("table", SPIKE_TABLES)
@pytest.mark.parametrize("kind", ["parquet", "csv"])
def test_m_scripts_type_every_column_once(
    export: Path, golden_db: Path, table: str, kind: str
) -> None:
    script = (export / "m" / f"{table}_{kind}.pq").read_text("utf-8")
    con = db.connect(golden_db, read_only=True)
    try:
        columns = [r[0] for r in con.execute(f"DESCRIBE core.{table}").fetchall()]
    finally:
        con.close()
    for column in columns:
        assert script.count(f'{{"{column}", ') == 1, column
    assert f'[Name] = "{table}.{kind}"' in script
    assert ("Parquet.Document(Binary.Buffer(File))" in script) == (kind == "parquet")
    assert ("Csv.Document" in script) == (kind == "csv")
    for opening, closing in ("()", "[]", "{}"):
        assert script.count(opening) == script.count(closing)
    assert "Web.Contents" not in script  # dynamic web sources cannot refresh in the Service


def test_refuses_to_overwrite_and_needs_core(export: Path, tmp_path: Path) -> None:
    with pytest.raises(FileExistsError):
        export_spike(export, export)
    empty = tmp_path / "empty.duckdb"
    db.create_database(empty).close()
    with pytest.raises(ValueError, match="empty"):
        export_spike(empty, tmp_path / "out")


def test_cli_powerbi_export(
    golden_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["powerbi-export", str(golden_db), "--out", str(tmp_path / "pbi")]) == 0
    assert "control_totals.csv" in capsys.readouterr().out
