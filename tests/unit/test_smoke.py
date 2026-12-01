"""Smoke tests: the toolchain is installed and the core libraries work together.

These tests do not check business logic. They only prove that a fresh
`uv sync` produces a working environment (T01 acceptance criterion).
"""

import importlib
from importlib.metadata import version

import pytest

CORE_PACKAGES = ["duckdb", "pandas", "pandera", "sqlglot", "plotly", "openpyxl"]


@pytest.mark.parametrize("module_name", CORE_PACKAGES)
def test_core_package_importable(module_name: str) -> None:
    importlib.import_module(module_name)


def test_cri_package_importable() -> None:
    import cri

    assert cri.__version__ == version("cri")


def test_python_version() -> None:
    import sys

    assert sys.version_info[:2] == (3, 13)


def test_pandas_major_version_is_3() -> None:
    # Lessons and code are written for pandas 3 (see Phase 0 decisions).
    import pandas as pd

    assert int(pd.__version__.split(".")[0]) == 3


def test_duckdb_reads_pandas_dataframe() -> None:
    import duckdb
    import pandas as pd

    sales = pd.DataFrame({"customer_id": ["C01", "C01", "C02"], "net": [10.0, 5.0, 7.0]})
    con = duckdb.connect()
    con.register("sales", sales)
    rows = con.execute(
        "SELECT customer_id, SUM(net) AS total FROM sales GROUP BY customer_id ORDER BY customer_id"
    ).fetchall()
    assert rows == [("C01", 15.0), ("C02", 7.0)]


def test_duckdb_parquet_roundtrip(tmp_path) -> None:
    import duckdb

    target = tmp_path / "t.parquet"
    con = duckdb.connect()
    con.execute(f"COPY (SELECT 1 AS x, 'EUR' AS currency) TO '{target}' (FORMAT parquet)")
    assert con.execute(f"SELECT x, currency FROM '{target}'").fetchall() == [(1, "EUR")]


def test_pandera_rejects_invalid_row() -> None:
    import pandas as pd
    import pandera.pandas as pa

    schema = pa.DataFrameSchema({"quantity_units": pa.Column(int, pa.Check.ge(0))})
    schema.validate(pd.DataFrame({"quantity_units": [1, 2]}))
    with pytest.raises(pa.errors.SchemaError):
        schema.validate(pd.DataFrame({"quantity_units": [-1]}))


def test_sqlglot_parses_duckdb_select() -> None:
    import sqlglot
    from sqlglot import exp

    tree = sqlglot.parse_one("SELECT a FROM t", read="duckdb")
    assert isinstance(tree, exp.Select)


def test_plotly_builds_figure() -> None:
    import plotly.graph_objects as go

    fig = go.Figure(go.Bar(x=["C01", "C02"], y=[15, 7]))
    assert len(fig.data) == 1


def test_openpyxl_roundtrip_via_pandas(tmp_path) -> None:
    import pandas as pd

    path = tmp_path / "export.xlsx"
    pd.DataFrame({"sku_id": ["S01"], "qty": [3]}).to_excel(path, index=False)
    assert pd.read_excel(path).to_dict("records") == [{"sku_id": "S01", "qty": 3}]
