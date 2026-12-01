"""CRI upload template (ADR 0011): accepted forms and clear Hungarian errors."""

from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from cri.load import raw_columns
from cri.workspace.template import (
    OPTIONAL_TABLES,
    REQUIRED_TABLES,
    TemplateError,
    read_template,
    write_template_workbook,
)

GOLDEN = Path(__file__).resolve().parents[2] / "data" / "golden"
CSVS = sorted(GOLDEN.glob("*.csv"))


def test_golden_csvs_are_a_valid_template() -> None:
    data = read_template(CSVS)
    assert set(data.frames) == set(REQUIRED_TABLES) | set(OPTIONAL_TABLES)
    assert data.row_counts()["fact_sell_in"] == 12
    assert data.sources["fact_sell_in"][0] == "fact_sell_in.csv"
    assert len(data.sources["fact_sell_in"][1]) == 64


def test_workbook_template_gives_the_same_text_as_the_csvs(tmp_path: Path) -> None:
    csv = read_template(CSVS)
    workbook = write_template_workbook(tmp_path / "cri.xlsx", csv.frames)
    xlsx = read_template([workbook])
    for table, frame in csv.frames.items():
        pd.testing.assert_frame_equal(
            xlsx.frames[table].reset_index(drop=True),
            frame.reset_index(drop=True),
            check_dtype=False,
        )
    assert xlsx.sources["fact_sell_in"][0] == "cri.xlsx#fact_sell_in"


def test_empty_template_has_every_sheet_with_header(tmp_path: Path) -> None:
    path = write_template_workbook(tmp_path / "ures.xlsx")
    book = load_workbook(path)
    for table, columns in raw_columns().items():
        assert [c.value for c in book[table][1]] == columns


def test_typed_excel_cells_are_written_as_template_text(tmp_path: Path) -> None:
    csv = read_template(CSVS)
    book = Workbook()
    book.remove(book.active)
    for table, frame in csv.frames.items():
        sheet = book.create_sheet(table)
        sheet.append(list(frame.columns))
        for row in frame.itertuples(index=False):
            values = []
            for column, value in zip(frame.columns, row, strict=True):
                if column == "invoice_date" and value:
                    values.append(datetime.fromisoformat(value))  # a real Excel date
                elif column in ("quantity_units",) and value:
                    values.append(int(value))
                elif column == "gross_amount" and value:
                    values.append(float(value))
                elif column == "launch_date" and value:
                    values.append(date.fromisoformat(value))
                else:
                    values.append(value)
            sheet.append(values)
    book.save(tmp_path / "typed.xlsx")
    data = read_template([tmp_path / "typed.xlsx"])
    sell_in = data.frames["fact_sell_in"]
    assert sell_in["invoice_date"].tolist() == csv.frames["fact_sell_in"]["invoice_date"].tolist()
    assert (
        sell_in["quantity_units"].tolist() == csv.frames["fact_sell_in"]["quantity_units"].tolist()
    )
    # 400.00 typed as a number has no trailing zeros, but stays the same decimal value
    assert [float(v) for v in sell_in["gross_amount"]] == [
        float(v) for v in csv.frames["fact_sell_in"]["gross_amount"]
    ]
    assert "00:00:00" not in "".join(data.frames["dim_product"]["launch_date"])


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda d: [d / "invoices.csv"], "ismeretlen tábla"),
        (lambda d: [d / "notes.txt"], "nem támogatott fájltípus"),
        (lambda d: [d / "fact_sell_in.csv"], "Hiányzó kötelező tábla"),
        (lambda d: [], "Nincs feltöltött fájl"),
    ],
)
def test_wrong_files_are_rejected_with_a_clear_message(tmp_path: Path, make, message: str) -> None:
    (tmp_path / "invoices.csv").write_text("a,b\n1,2\n", "utf-8")
    (tmp_path / "notes.txt").write_text("x", "utf-8")
    (tmp_path / "fact_sell_in.csv").write_bytes((GOLDEN / "fact_sell_in.csv").read_bytes())
    with pytest.raises(TemplateError, match=message):
        read_template(make(tmp_path))


def test_wrong_header_lists_missing_and_unknown_columns(tmp_path: Path) -> None:
    for path in CSVS:
        (tmp_path / path.name).write_bytes(path.read_bytes())
    text = (tmp_path / "fact_sell_in.csv").read_text("utf-8")
    (tmp_path / "fact_sell_in.csv").write_text(text.replace("quantity_units", "qty", 1), "utf-8")
    with pytest.raises(TemplateError) as error:
        read_template(sorted(tmp_path.glob("*.csv")))
    assert "hiányzó oszlop: quantity_units" in str(error.value)
    assert "ismeretlen oszlop: qty" in str(error.value)


def test_same_table_twice_and_bad_files(tmp_path: Path) -> None:
    for path in CSVS:
        (tmp_path / path.name).write_bytes(path.read_bytes())
    write_template_workbook(tmp_path / "also.xlsx", read_template(CSVS).frames)
    with pytest.raises(TemplateError, match="kétszer szerepel"):
        read_template(sorted(tmp_path.glob("*.*")))
    (tmp_path / "broken.xlsx").write_bytes(b"not a workbook")
    with pytest.raises(TemplateError, match="nem nyitható meg"):
        read_template([tmp_path / "broken.xlsx"])
    (tmp_path / "dim_product.csv").write_bytes("sku_id\n\xe9".encode("latin-1"))
    with pytest.raises(TemplateError, match="UTF-8"):
        read_template([tmp_path / "dim_product.csv"])


def test_optional_tables_may_be_missing(tmp_path: Path) -> None:
    for path in CSVS:
        if path.stem in REQUIRED_TABLES:
            (tmp_path / path.name).write_bytes(path.read_bytes())
    data = read_template(sorted(tmp_path.glob("*.csv")))
    for table in OPTIONAL_TABLES:
        assert data.frames[table].empty and table not in data.sources
