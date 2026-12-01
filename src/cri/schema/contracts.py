"""Data contracts for raw-layer data (T04).

Validation runs in two steps:

1. **Strict parsing.** Raw values are text (ADR 0007/B). Each column is parsed into
   its type as defined by the core DDL: ISO dates only, numbers with a decimal point
   and no thousand separator, ``true``/``false``, upper-case currency and country
   codes. A value that does not parse is reported (``FMT_*``) and treated as missing
   by the later checks, so one bad cell produces one finding, not a cascade.
2. **Rules.** Row rules, cross-row rules (duplicates, overlapping periods, credit
   notes against their original line) and cross-table rules (references, list price,
   COGS and exchange rate on the invoice date) run as named Pandera checks with lazy
   validation. Each failed check becomes a :class:`~cri.quality.report.Finding`.

Column types, required columns and primary keys are read from the DDL, so the
schema is defined in one place. Code value lists mirror the DDL CHECK constraints.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

import duckdb
import pandas as pd
import pandera.pandas as pa

from cri import db
from cri.quality.report import Finding, QualityReport
from cri.quality.rules import RULES

__all__ = ["RAW_TABLES", "RULES", "validate_database", "validate_frames"]

RAW_TABLES: tuple[str, ...] = (
    "dim_product",
    "dim_customer",
    "dim_price_list",
    "dim_fx_rate",
    "map_retailer_sku",
    "fact_promo",
    "fact_sell_in",
    "fact_off_invoice",
    "fact_sell_out",
    "fact_cogs",
)
LINEAGE_COLUMNS = frozenset({"source_file", "source_row", "file_sha256", "ingested_at"})

ENUMS: dict[tuple[str, str], frozenset[str]] = {
    ("dim_product", "price_tier"): frozenset({"value", "core", "premium"}),
    ("dim_customer", "channel"): frozenset(
        {"grocery", "discount", "drugstore", "wholesale", "export"}
    ),
    ("fact_promo", "mechanic"): frozenset({"pct_off", "multibuy", "display"}),
    ("fact_sell_in", "document_type"): frozenset({"invoice", "credit_note"}),
    ("fact_off_invoice", "term_type"): frozenset(
        {"annual_bonus", "listing_fee", "marketing_support", "payment_discount"}
    ),
    ("fact_off_invoice", "allocation_basis"): frozenset({"net_invoice", "units", "sku_specific"}),
}
CODE_PATTERNS: dict[str, re.Pattern[str]] = {
    "currency": re.compile(r"[A-Z]{3}"),
    "invoice_currency": re.compile(r"[A-Z]{3}"),
    "country": re.compile(r"[A-Z]{2}"),
}
_INT = re.compile(r"-?\d+")
_DECIMAL = re.compile(r"-?\d+(\.\d+)?")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
AMOUNT_TOLERANCE = 0.005  # half a cent: line amounts are rounded to cents
# Values are parsed to float for vectorised checks. An exact difference of 0.005 can
# come out as 0.0050000000000000044 in float, so comparisons allow this much extra.
# Real differences are multiples of 0.0001 (prices have at most 4 decimals), and float
# error stays far below 1e-6 for amounts up to about 1e9, so no real case is affected.
FLOAT_EPSILON = 1e-6


# ----------------------------------------------------------------------------- schema metadata


@dataclass(frozen=True)
class ColumnSpec:
    """Type and requiredness of one raw column, taken from the core DDL."""

    name: str
    kind: str  # text | int | decimal | date | bool
    required: bool


def _kind(duckdb_type: str) -> str:
    if duckdb_type.startswith("DECIMAL"):
        return "decimal"
    return {
        "VARCHAR": "text",
        "INTEGER": "int",
        "BIGINT": "int",
        "SMALLINT": "int",
        "DATE": "date",
        "BOOLEAN": "bool",
    }[duckdb_type]


@cache
def _metadata() -> tuple[dict[str, tuple[ColumnSpec, ...]], dict[str, tuple[str, ...]]]:
    """Column specs of the raw business columns and core primary keys, from the DDL."""
    con = db.create_database(None)
    try:
        specs: dict[str, tuple[ColumnSpec, ...]] = {}
        for table in RAW_TABLES:
            raw_columns = [
                r[0]
                for r in con.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'raw' AND table_name = ? ORDER BY ordinal_position",
                    [table],
                ).fetchall()
                if r[0] not in LINEAGE_COLUMNS
            ]
            core = {
                name: (dtype, nullable == "YES")
                for name, dtype, nullable in con.execute(
                    "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
                    "WHERE table_schema = 'core' AND table_name = ?",
                    [table],
                ).fetchall()
            }
            specs[table] = tuple(
                ColumnSpec(name, _kind(core[name][0]), not core[name][1]) for name in raw_columns
            )
        keys = {
            table: tuple(columns)
            for table, columns in con.execute(
                "SELECT table_name, constraint_column_names FROM duckdb_constraints() "
                "WHERE schema_name = 'core' AND constraint_type = 'PRIMARY KEY'"
            ).fetchall()
        }
        return specs, keys
    finally:
        con.close()


# ----------------------------------------------------------------------------- parsing


@dataclass
class _Table:
    """One table: normalised raw text, typed values and lineage, all on a 0..n-1 index."""

    name: str
    text: pd.DataFrame
    typed: pd.DataFrame
    source_file: pd.Series
    source_row: pd.Series


def _normalise_text(series: pd.Series) -> pd.Series:
    """Raw cell -> stripped string; missing values become ''."""
    return series.astype(object).map(lambda v: "" if v is None or v != v else str(v).strip())


def _parse_table(name: str, raw: pd.DataFrame) -> tuple[_Table, list[Finding]]:
    specs, _ = _metadata()
    missing = [s.name for s in specs[name] if s.name not in raw.columns]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}")

    raw = raw.reset_index(drop=True)
    source_row = (
        raw["source_row"].astype("int64")
        if "source_row" in raw.columns
        else pd.Series(range(1, len(raw) + 1), dtype="int64")
    )
    source_file = (
        _normalise_text(raw["source_file"])
        if "source_file" in raw.columns
        else pd.Series([""] * len(raw), dtype=object)
    )
    text = pd.DataFrame({s.name: _normalise_text(raw[s.name]) for s in specs[name]})
    typed = pd.DataFrame(index=text.index)
    findings: list[Finding] = []

    def report(rule_id: str, column: str, mask: pd.Series) -> None:
        for i in mask[mask].index:
            findings.append(
                Finding(
                    name, int(source_row[i]), rule_id, source_file[i], column, text.loc[i, column]
                )
            )

    for spec in specs[name]:
        values = text[spec.name]
        empty = values == ""
        if spec.required:
            report("REQUIRED", spec.name, empty)

        if spec.kind == "text":
            parsed = values.where(~empty, None).astype("string")
            pattern = CODE_PATTERNS.get(spec.name)
            if pattern is not None:
                bad = ~empty & ~values.map(lambda v, p=pattern: bool(p.fullmatch(v)))
                report("FMT_CODE", spec.name, bad)
                parsed = parsed.mask(bad)
        elif spec.kind == "int":
            ok = values.map(lambda v: bool(_INT.fullmatch(v)))
            report("FMT_INT", spec.name, ~empty & ~ok)
            parsed = pd.array(
                [int(v) if good else None for v, good in zip(values, ok, strict=True)],
                dtype="Int64",
            )
        elif spec.kind == "decimal":
            ok = values.map(lambda v: bool(_DECIMAL.fullmatch(v)))
            report("FMT_DECIMAL", spec.name, ~empty & ~ok)
            parsed = pd.array(
                [float(v) if good else None for v, good in zip(values, ok, strict=True)],
                dtype="Float64",
            )
        elif spec.kind == "date":
            shaped = values.map(lambda v: bool(_DATE.fullmatch(v)))
            parsed = pd.to_datetime(values.where(shaped, None), format="%Y-%m-%d", errors="coerce")
            report("FMT_DATE", spec.name, ~empty & parsed.isna())
        else:  # bool
            lowered = values.str.lower()
            ok = lowered.isin(["true", "false"])
            report("FMT_BOOL", spec.name, ~empty & ~ok)
            parsed = pd.array(
                [v == "true" if good else None for v, good in zip(lowered, ok, strict=True)],
                dtype="boolean",
            )
        typed[spec.name] = parsed

    return _Table(name, text, typed, source_file, source_row), findings


# ----------------------------------------------------------------------------- check helpers

CheckFn = Callable[[pd.DataFrame], pd.Series]


@dataclass(frozen=True)
class _Check:
    rule_id: str
    column: str | None
    fn: CheckFn  # returns True where the row is OK


def _known(series: pd.Series, allowed: set[object]) -> pd.Series:
    """OK where the value is missing (reported elsewhere) or in the allowed set."""
    return series.isna() | series.isin(allowed)


def _valid_periods(df: pd.DataFrame, start: str, end: str) -> pd.Series:
    return df[start].notna() & (df[end].isna() | (df[end] >= df[start]))


def _no_overlap(df: pd.DataFrame, key: str, start: str, end: str) -> pd.Series:
    """OK unless the row's valid period overlaps another valid period of the same key."""
    usable = _valid_periods(df, start, end) & df[key].notna()
    rows = df.loc[usable, [key, start, end]].reset_index()
    pairs = rows.merge(rows, on=key, suffixes=("_a", "_b"))
    pairs = pairs[pairs["index_a"] != pairs["index_b"]]
    a_before_b_ends = pairs[f"{end}_b"].isna() | (pairs[f"{start}_a"] <= pairs[f"{end}_b"])
    b_before_a_ends = pairs[f"{end}_a"].isna() | (pairs[f"{start}_b"] <= pairs[f"{end}_a"])
    overlapping = set(pairs.loc[a_before_b_ends & b_before_a_ends, "index_a"])
    return pd.Series(~df.index.isin(overlapping), index=df.index)


def _covered_on_date(
    df: pd.DataFrame, key: str, date: str, periods: pd.DataFrame, known_keys: set[object]
) -> pd.Series:
    """OK where a valid period of ``periods`` covers the row's date for its key.

    Rows with a missing date or an unknown key are skipped (reported elsewhere).
    """
    valid = periods.loc[
        _valid_periods(periods, "valid_from", "valid_to"), [key, "valid_from", "valid_to"]
    ]
    rows = df.loc[df[key].notna() & df[date].notna(), [key, date]].reset_index()
    joined = rows.merge(valid, on=key)
    hit = joined[
        (joined["valid_from"] <= joined[date])
        & (joined["valid_to"].isna() | (joined[date] <= joined["valid_to"]))
    ]
    covered = df.index.isin(set(hit["index"]))
    skipped = df[key].isna() | df[date].isna() | ~df[key].isin(known_keys)
    return pd.Series(covered, index=df.index) | skipped


def _close(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a - b).abs() <= AMOUNT_TOLERANCE + FLOAT_EPSILON


def _duplicate_checks(table: _Table, key: tuple[str, ...]) -> list[_Check]:
    """DUP_FULL: identical business values; DUP_KEY: same key, different values."""
    text = table.text
    business = list(text.columns)
    full_dup = text.duplicated(subset=business, keep=False)
    row_tuple = text[business].apply(tuple, axis=1)
    key_tuple = text[list(key)].apply(tuple, axis=1)
    key_present = (text[list(key)] != "").all(axis=1)
    distinct = row_tuple.groupby(key_tuple).transform("nunique")
    key_dup = key_present & (distinct > 1)
    return [
        _Check("DUP_FULL", None, lambda df, m=full_dup: ~m),
        _Check("DUP_KEY", None, lambda df, m=key_dup: ~m),
    ]


# ----------------------------------------------------------------------------- rules per table


def _checks(name: str, t: dict[str, pd.DataFrame]) -> list[_Check]:
    """Rule checks for one table; ``t`` holds the typed frames of all tables."""
    skus = set(t["dim_product"]["sku_id"].dropna())
    customers = set(t["dim_customer"]["customer_id"].dropna())
    enum_checks = [
        _Check("ENUM", column, lambda df, c=column, a=allowed: _known(df[c], set(a)))
        for (table, column), allowed in ENUMS.items()
        if table == name
    ]

    if name == "dim_product":
        return [
            *enum_checks,
            _Check("POSITIVE", "pack_size_g", lambda df: df["pack_size_g"] > 0),
            _Check(
                "PERIOD_ORDER",
                "delist_date",
                lambda df: df["delist_date"].isna() | (df["delist_date"] >= df["launch_date"]),
            ),
        ]
    if name == "dim_customer":
        return enum_checks
    if name in ("dim_price_list", "fact_cogs"):
        value = "list_price_eur" if name == "dim_price_list" else "cogs_per_unit_eur"
        return [
            _Check("FK", "sku_id", lambda df: _known(df["sku_id"], skus)),
            _Check("POSITIVE", value, lambda df, v=value: df[v] > 0),
            _Check(
                "PERIOD_ORDER",
                "valid_to",
                lambda df: df["valid_to"].isna() | (df["valid_to"] >= df["valid_from"]),
            ),
            _Check(
                "PERIOD_OVERLAP",
                "valid_from",
                lambda df: _no_overlap(df, "sku_id", "valid_from", "valid_to"),
            ),
        ]
    if name == "dim_fx_rate":
        return [
            _Check("POSITIVE", "eur_per_unit", lambda df: df["eur_per_unit"] > 0),
            _Check("FX_MONTH", "month", lambda df: df["month"].dt.day == 1),
            _Check(
                "FX_EUR_NOT_ONE",
                "eur_per_unit",
                lambda df: (df["currency"] != "EUR") | (df["eur_per_unit"] == 1),
            ),
        ]
    if name == "map_retailer_sku":
        return [
            _Check("FK", "customer_id", lambda df: _known(df["customer_id"], customers)),
            _Check("FK", "sku_id", lambda df: _known(df["sku_id"], skus)),
        ]
    if name == "fact_promo":
        return [
            *enum_checks,
            _Check("FK", "customer_id", lambda df: _known(df["customer_id"], customers)),
            _Check("FK", "sku_id", lambda df: _known(df["sku_id"], skus)),
            _Check(
                "PROMO_DEPTH",
                "depth_pct",
                lambda df: (df["depth_pct"] >= 0) & (df["depth_pct"] <= 0.6),
            ),
            _Check(
                "NON_NEGATIVE", "funding_per_unit_eur", lambda df: df["funding_per_unit_eur"] >= 0
            ),
            _Check("PERIOD_ORDER", "end_date", lambda df: df["end_date"] >= df["start_date"]),
        ]
    if name == "fact_off_invoice":
        return [
            *enum_checks,
            _Check("FK", "customer_id", lambda df: _known(df["customer_id"], customers)),
            _Check("FK", "sku_id", lambda df: _known(df["sku_id"], skus)),
            _Check("NON_NEGATIVE", "amount", lambda df: df["amount"] >= 0),
            _Check("PERIOD_ORDER", "period_end", lambda df: df["period_end"] >= df["period_start"]),
            _Check(
                "OI_SKU_REQUIRED",
                "sku_id",
                lambda df: (df["allocation_basis"] != "sku_specific") | df["sku_id"].notna(),
            ),
        ]
    if name == "fact_sell_out":
        mapped = set(
            zip(
                t["map_retailer_sku"]["customer_id"],
                t["map_retailer_sku"]["retailer_sku_code"],
                strict=True,
            )
        )

        def mapped_code(df: pd.DataFrame) -> pd.Series:
            pairs = pd.Series(
                list(zip(df["customer_id"], df["retailer_sku_code"], strict=True)), index=df.index
            )
            missing = df["customer_id"].isna() | df["retailer_sku_code"].isna()
            return missing | pairs.isin(mapped)

        return [
            _Check("FK", "retailer_sku_code", mapped_code),
            _Check("NON_NEGATIVE", "units_sold", lambda df: df["units_sold"] >= 0),
            _Check("NON_NEGATIVE", "sales_value_eur", lambda df: df["sales_value_eur"] >= 0),
            _Check("POSITIVE", "avg_shelf_price_eur", lambda df: df["avg_shelf_price_eur"] > 0),
        ]
    if name == "fact_sell_in":
        return [*enum_checks, *_sell_in_checks(t, skus, customers)]
    raise ValueError(f"No contract for table {name}")


def _sell_in_checks(
    t: dict[str, pd.DataFrame], skus: set[object], customers: set[object]
) -> list[_Check]:
    si = t["fact_sell_in"]
    promos = set(t["fact_promo"]["promo_id"].dropna())
    is_invoice = si["document_type"] == "invoice"
    is_credit = si["document_type"] == "credit_note"

    # Credit notes against their original invoice line (ADR 0007/D)
    invoices = si.loc[is_invoice.fillna(False) & si["invoice_line_id"].notna()]
    original_qty = invoices.drop_duplicates("invoice_line_id").set_index("invoice_line_id")[
        "quantity_units"
    ]
    referenced = is_credit.fillna(False) & si["reference_invoice_line_id"].notna()
    bad_reference = referenced & ~si["reference_invoice_line_id"].isin(set(original_qty.index))
    countable = referenced & ~bad_reference & (si["quantity_units"] < 0).fillna(False)
    credited = (
        (-si.loc[countable, "quantity_units"])
        .groupby(si.loc[countable, "reference_invoice_line_id"])
        .sum()
    )
    over = credited[credited > original_qty.reindex(credited.index)].index
    exceeds = countable & si["reference_invoice_line_id"].isin(set(over))

    # Currency (ADR 0007/C)
    customer_currency = (
        t["dim_customer"]
        .dropna(subset=["customer_id"])
        .drop_duplicates("customer_id")
        .set_index("customer_id")["invoice_currency"]
    )
    fx = t["dim_fx_rate"]
    fx_keys = set(
        (fx["currency"] + "|" + fx["month"].dt.strftime("%Y-%m"))[fx["month"].dt.day == 1].dropna()
    )

    def has_fx(df: pd.DataFrame) -> pd.Series:
        key = df["currency"] + "|" + df["invoice_date"].dt.strftime("%Y-%m")
        return key.isna() | key.isin(fx_keys)

    def currency_matches(df: pd.DataFrame) -> pd.Series:
        expected = df["customer_id"].map(customer_currency)
        return df["currency"].isna() | expected.isna() | (df["currency"] == expected)

    def discount_ok(df: pd.DataFrame) -> pd.Series:
        g, d = df["gross_amount"], df["on_invoice_discount"]
        same_sign = (d == 0) | ((d > 0) & (g > 0)) | ((d < 0) & (g < 0))
        return same_sign & (d.abs() <= g.abs() + AMOUNT_TOLERANCE + FLOAT_EPSILON)

    return [
        _Check("FK", "customer_id", lambda df: _known(df["customer_id"], customers)),
        _Check("FK", "sku_id", lambda df: _known(df["sku_id"], skus)),
        _Check("FK", "promo_id", lambda df: _known(df["promo_id"], promos)),
        _Check("POSITIVE", "invoice_unit_price", lambda df: df["invoice_unit_price"] > 0),
        _Check(
            "SI_GROSS",
            "gross_amount",
            lambda df: _close(df["gross_amount"], df["invoice_unit_price"] * df["quantity_units"]),
        ),
        _Check(
            "SI_NET",
            "net_invoice_amount",
            lambda df: _close(
                df["net_invoice_amount"], df["gross_amount"] - df["on_invoice_discount"]
            ),
        ),
        _Check("SI_DISCOUNT", "on_invoice_discount", discount_ok),
        _Check(
            "SI_INVOICE_NOT_POSITIVE",
            "quantity_units",
            lambda df: ~(is_invoice & (df["quantity_units"] <= 0)),
        ),
        _Check(
            "SI_CREDIT_NOT_NEGATIVE",
            "quantity_units",
            lambda df: ~(is_credit & (df["quantity_units"] >= 0)),
        ),
        _Check(
            "SI_CREDIT_NO_REFERENCE",
            "reference_invoice_line_id",
            lambda df: ~(is_credit & df["reference_invoice_line_id"].isna()),
        ),
        _Check(
            "SI_INVOICE_WITH_REFERENCE",
            "reference_invoice_line_id",
            lambda df: ~(is_invoice & df["reference_invoice_line_id"].notna()),
        ),
        _Check("SI_CREDIT_BAD_REFERENCE", "reference_invoice_line_id", lambda df: ~bad_reference),
        _Check("SI_CREDIT_EXCEEDS_ORIGINAL", "quantity_units", lambda df: ~exceeds),
        _Check("SI_CURRENCY_MISMATCH", "currency", currency_matches),
        _Check("SI_NO_FX_RATE", "currency", has_fx),
        _Check(
            "SI_NO_LIST_PRICE",
            "sku_id",
            lambda df: _covered_on_date(df, "sku_id", "invoice_date", t["dim_price_list"], skus),
        ),
        _Check(
            "SI_NO_COGS",
            "sku_id",
            lambda df: _covered_on_date(df, "sku_id", "invoice_date", t["fact_cogs"], skus),
        ),
    ]


# ----------------------------------------------------------------------------- running checks


def _run_checks(table: _Table, checks: list[_Check]) -> list[Finding]:
    """Run checks as named Pandera DataFrame checks (lazy) and turn failures into findings."""
    by_name = {f"{c.rule_id}|{c.column or ''}|{n}": c for n, c in enumerate(checks)}
    schema = pa.DataFrameSchema(
        checks=[
            pa.Check(lambda df, c=c: c.fn(df).fillna(True).astype(bool), name=name)
            for name, c in by_name.items()
        ]
    )
    try:
        schema.validate(table.typed, lazy=True)
    except pa.errors.SchemaErrors as errors:
        cases = errors.failure_cases.dropna(subset=["index"])
        failed = cases[["check", "index"]].drop_duplicates()
    else:
        return []

    findings: list[Finding] = []
    for check_name, index in failed.itertuples(index=False):
        check = by_name.get(str(check_name))
        if check is None:  # a Pandera error that is not one of our rules
            raise RuntimeError(f"Unexpected validation failure: {check_name}")
        i = int(index)
        value = table.text.loc[i, check.column] if check.column else None
        findings.append(
            Finding(
                table.name,
                int(table.source_row[i]),
                check.rule_id,
                table.source_file[i],
                check.column,
                value,
            )
        )
    return findings


def validate_frames(frames: dict[str, pd.DataFrame]) -> QualityReport:
    """Validate raw-layer frames (all values as text) and return every finding.

    ``frames`` maps each name in :data:`RAW_TABLES` to its raw data; optional
    ``source_file`` and ``source_row`` columns are used to point at the source.
    """
    missing = [name for name in RAW_TABLES if name not in frames]
    if missing:
        raise ValueError(f"Missing tables: {missing}")
    _, keys = _metadata()

    tables: dict[str, _Table] = {}
    findings: list[Finding] = []
    for name in RAW_TABLES:
        table, parse_findings = _parse_table(name, frames[name])
        tables[name] = table
        findings += parse_findings

    typed = {name: table.typed for name, table in tables.items()}
    for name, table in tables.items():
        checks = _duplicate_checks(table, keys[name]) + _checks(name, typed)
        findings += _run_checks(table, checks)

    return QualityReport(
        findings=sorted(set(findings)),
        row_counts={name: len(table.typed) for name, table in tables.items()},
    )


def validate_database(con: duckdb.DuckDBPyConnection) -> QualityReport:
    """Validate the raw schema of a project database."""
    frames = {name: con.execute(f"SELECT * FROM raw.{name}").df() for name in RAW_TABLES}
    return validate_frames(frames)
