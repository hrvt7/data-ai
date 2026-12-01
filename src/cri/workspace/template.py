"""The CRI upload template (ADR 0011): how a client's data must look in phase 1.

Two forms are accepted:

- **CSV files**, one per table, named ``<table>.csv`` (UTF-8, with or without BOM,
  comma-separated, header row with our column names);
- **an Excel workbook** (``.xlsx``) with one sheet per table, named ``<table>``, header
  row with our column names.

Values are kept as text (ADR 0007/B). An Excel cell that holds a real date or number
has no text of its own, so it is written the way the CSV template expects: a date as
``YYYY-MM-DD`` (a date-time as ISO 8601), a number in plain decimal notation, a
logical value as ``true``/``false``. Nothing else is changed.

Tables required for processing: products, customers, price list, exchange rates,
COGS and invoice lines. Retailer article codes, promotions, off-invoice terms and
sell-out are optional; a missing optional table is treated as empty.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook

from cri.load import raw_columns
from cri.schema.contracts import RAW_TABLES

__all__ = [
    "OPTIONAL_TABLES",
    "REQUIRED_TABLES",
    "TemplateData",
    "TemplateError",
    "read_template",
    "write_template_workbook",
]

REQUIRED_TABLES: tuple[str, ...] = (
    "dim_product",
    "dim_customer",
    "dim_price_list",
    "dim_fx_rate",
    "fact_cogs",
    "fact_sell_in",
)
OPTIONAL_TABLES: tuple[str, ...] = tuple(t for t in RAW_TABLES if t not in REQUIRED_TABLES)


class TemplateError(ValueError):
    """The upload does not follow the template; the message is Hungarian, for the user."""


@dataclass
class TemplateData:
    """Text frames per table and, for each, the source it came from."""

    frames: dict[str, pd.DataFrame] = field(default_factory=dict)
    sources: dict[str, tuple[str, str]] = field(default_factory=dict)  # table -> (file, sha256)
    #: Original row number of every frame row (1 = first data row), when known.
    rows: dict[str, list[int]] = field(default_factory=dict)

    def row_counts(self) -> dict[str, int]:
        return {table: len(frame) for table, frame in self.frames.items()}


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        if value.hour == value.minute == value.second == value.microsecond == 0:
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = format(Decimal(repr(value)), "f")
        return text[:-2] if text.endswith(".0") else text
    return str(value)


def _check_columns(table: str, columns: list[str], where: str) -> None:
    expected = raw_columns()[table]
    missing = [c for c in expected if c not in columns]
    extra = [c for c in columns if c not in expected]
    if missing or extra:
        parts = []
        if missing:
            parts.append("hiányzó oszlop: " + ", ".join(missing))
        if extra:
            parts.append("ismeretlen oszlop: " + ", ".join(extra))
        raise TemplateError(f"{where}: a fejléc nem a CRI-sablon szerinti ({'; '.join(parts)}).")


def _read_csv(path: Path, sha: str, data: TemplateData) -> None:
    table = path.stem
    if table not in RAW_TABLES:
        raise TemplateError(
            f"{path.name}: ismeretlen tábla. A CSV-fájl neve a tábla neve legyen, "
            f"például fact_sell_in.csv. Lehetséges: {', '.join(RAW_TABLES)}."
        )
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise TemplateError(f"{path.name}: a fájl nem UTF-8 kódolású.") from error
    except pd.errors.ParserError as error:
        raise TemplateError(f"{path.name}: a CSV nem olvasható ({error}).") from error
    except pd.errors.EmptyDataError as error:
        raise TemplateError(f"{path.name}: üres fájl, fejléc sincs benne.") from error
    _check_columns(table, list(frame.columns), path.name)
    _add(data, table, frame, path.name, sha)


def _read_xlsx(path: Path, sha: str, data: TemplateData) -> None:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as error:  # openpyxl raises several types for broken files
        raise TemplateError(f"{path.name}: az Excel-fájl nem nyitható meg.") from error
    try:
        tables = [name for name in workbook.sheetnames if name in RAW_TABLES]
        if not tables:
            raise TemplateError(
                f"{path.name}: egyik munkalap neve sem CRI-tábla. A munkalap neve a tábla "
                f"neve legyen, például fact_sell_in."
            )
        for table in tables:
            rows = list(workbook[table].iter_rows(values_only=True))
            if not rows:
                raise TemplateError(f"{path.name} / {table}: üres munkalap, fejléc sincs.")
            header = [_cell_text(v) for v in rows[0]]
            while header and header[-1] == "":
                header.pop()
            _check_columns(table, header, f"{path.name} / {table}")
            body = [
                [_cell_text(v) for v in row[: len(header)]]
                for row in rows[1:]
                if any(v not in (None, "") for v in row[: len(header)])
            ]
            frame = pd.DataFrame(body, columns=header, dtype=object)
            _add(data, table, frame, f"{path.name}#{table}", sha)
    finally:
        workbook.close()


def _add(data: TemplateData, table: str, frame: pd.DataFrame, source: str, sha: str) -> None:
    if table in data.frames:
        raise TemplateError(
            f"A(z) {table} tábla kétszer szerepel ({data.sources[table][0]} és {source})."
        )
    data.frames[table] = frame.astype(object)
    data.sources[table] = (source, sha)


def read_template(paths: list[Path]) -> TemplateData:
    """Read uploaded template files; raise :class:`TemplateError` with a clear message."""
    if not paths:
        raise TemplateError("Nincs feltöltött fájl.")
    data = TemplateData()
    for path in sorted(paths):
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        suffix = path.suffix.lower()
        if suffix == ".csv":
            _read_csv(path, sha, data)
        elif suffix == ".xlsx":
            _read_xlsx(path, sha, data)
        else:
            raise TemplateError(
                f"{path.name}: nem támogatott fájltípus. A CRI-sablon CSV- (.csv) vagy "
                "Excel- (.xlsx) fájlt fogad."
            )
    missing = [t for t in REQUIRED_TABLES if t not in data.frames]
    if missing:
        raise TemplateError(
            "Hiányzó kötelező tábla: "
            + ", ".join(missing)
            + ". A feldolgozáshoz kell: "
            + ", ".join(REQUIRED_TABLES)
            + "."
        )
    for table in OPTIONAL_TABLES:
        if table not in data.frames:
            data.frames[table] = pd.DataFrame(columns=raw_columns()[table], dtype=object)
    return data


def write_template_workbook(path: Path, frames: dict[str, pd.DataFrame] | None = None) -> Path:
    """Write the template as an Excel workbook: one sheet per table, every cell as text.

    Without ``frames`` the sheets only have the header row (an empty template).
    """
    workbook = Workbook()
    workbook.remove(workbook.active)
    columns = raw_columns()
    for table in RAW_TABLES:
        sheet = workbook.create_sheet(table)
        sheet.append(columns[table])
        if frames and table in frames:
            for row in frames[table][columns[table]].itertuples(index=False):
                sheet.append([str(v) for v in row])
        for row in sheet.iter_rows():
            for cell in row:
                cell.number_format = "@"
    fixed = datetime(2026, 12, 1)
    workbook.properties.created = fixed
    workbook.properties.modified = fixed
    workbook.properties.creator = "CRI"
    workbook.save(path)
    return path
