"""Handling of quality findings: blocking, quarantine and coverage (ADR 0021).

Every finding gets a **handling** that depends on its table and rule:

* ``blocking`` – the upload stops (``quality_failed``), nothing reaches the core layer.
  Any finding in a master or reference table (products, customers, price list,
  exchange rates, COGS, retailer article codes): one wrong master row affects many
  invoice lines, so excluding it would distort the analysis without showing it.
* ``quarantine`` – the row is kept out of the core layer and logged in
  ``core.load_log``; the analysis runs on the other rows. Any finding on a single
  transaction row (invoice line, promotion, off-invoice term, sell-out row). A
  duplicate (``DUP_FULL``, ``DUP_KEY``) puts **every** copy in quarantine: we do not
  choose which copy is right.
* ``warning`` – the row is loaded and the finding is listed (no rule has it yet).

**Cascades.** A row that refers to a quarantined row would be orphaned in core, so it
is quarantined too (``REF_QUARANTINED``): a credit note whose original invoice line is
quarantined, an invoice line whose promotion is quarantined (and in turn its credit
notes).

**Coverage.** :func:`coverage` measures what the analysis rests on: per table the rows
kept and excluded, and for invoice lines the share of net invoice value in EUR. The
share uses absolute EUR values (a credit note counts with its size, not its sign)
converted with the fixed monthly rate of ``raw.dim_fx_rate`` – the same rate the core
loader uses. When an excluded line's EUR value cannot be read, the value share is not
reliable, so the decisive share is the larger of the value and the row share.

If the excluded share of invoice lines exceeds :data:`MAX_QUARANTINE_SHARE`, the upload
is blocked as well. A customer with more than :data:`CUSTOMER_WARNING_SHARE` of its net
invoice value excluded gets a warning.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pandas as pd

from cri.quality.report import Finding
from cri.quality.rules import RULES
from cri.schema.contracts import RAW_TABLES

__all__ = [
    "BLOCKING",
    "BLOCKING_TABLES",
    "CUSTOMER_WARNING_SHARE",
    "HANDLINGS",
    "MAX_QUARANTINE_SHARE",
    "QUARANTINE",
    "REF_QUARANTINED",
    "WARNING",
    "Coverage",
    "TableCoverage",
    "coverage",
    "handling_of",
    "plan_quarantine",
    "write_load_log",
]

BLOCKING = "blocking"
QUARANTINE = "quarantine"
WARNING = "warning"
HANDLINGS: tuple[str, ...] = (BLOCKING, QUARANTINE, WARNING)

#: Master and reference tables: any finding here stops the upload.
BLOCKING_TABLES: frozenset[str] = frozenset(
    {
        "dim_product",
        "dim_customer",
        "dim_price_list",
        "dim_fx_rate",
        "fact_cogs",
        "map_retailer_sku",
    }
)
#: Rules that would be listed but not exclude the row (none yet; ADR 0021).
WARNING_RULES: frozenset[str] = frozenset()
#: Largest share of net invoice value (EUR) that may be excluded before the upload stops.
MAX_QUARANTINE_SHARE = Decimal("0.05")
#: A customer with a larger excluded share of its net invoice value gets a warning.
CUSTOMER_WARNING_SHARE = Decimal("0.10")
#: Reason code of a row excluded because a row it refers to is quarantined.
REF_QUARANTINED = "REF_QUARANTINED"
REF_QUARANTINED_HU = "A sor egy karanténba került sorra hivatkozik (eredeti számlasor vagy akció)."

RATIO = Decimal("0.0001")


def handling_of(table: str, rule_id: str) -> str:
    """How a finding of ``rule_id`` in ``table`` is handled: blocking, quarantine or warning."""
    if table in BLOCKING_TABLES:
        return BLOCKING
    if rule_id in WARNING_RULES:
        return WARNING
    return QUARANTINE


def _cascade(con: duckdb.DuckDBPyConnection, excluded: pd.DataFrame) -> pd.DataFrame:
    """Rows referring to excluded rows, repeated until nothing new is added."""
    rows = excluded[["table_name", "source_file", "source_row"]].drop_duplicates()
    added: list[pd.DataFrame] = []
    con.register("_excluded", rows)
    try:
        while True:
            new = con.execute(
                """
                WITH kept_promo AS (
                    SELECT promo_id FROM raw.fact_promo AS p
                    WHERE NOT EXISTS (
                        SELECT 1 FROM _excluded AS e
                        WHERE e.table_name = 'fact_promo'
                          AND e.source_file = p.source_file AND e.source_row = p.source_row
                    )
                ),
                kept_line AS (
                    SELECT invoice_line_id FROM raw.fact_sell_in AS s
                    WHERE NOT EXISTS (
                        SELECT 1 FROM _excluded AS e
                        WHERE e.table_name = 'fact_sell_in'
                          AND e.source_file = s.source_file AND e.source_row = s.source_row
                    )
                )
                SELECT 'fact_sell_in' AS table_name, s.source_file, s.source_row
                FROM raw.fact_sell_in AS s
                WHERE NOT EXISTS (
                        SELECT 1 FROM _excluded AS e
                        WHERE e.table_name = 'fact_sell_in'
                          AND e.source_file = s.source_file AND e.source_row = s.source_row
                    )
                  AND (
                        (NULLIF(s.reference_invoice_line_id, '') IS NOT NULL
                         AND s.reference_invoice_line_id IN (
                             SELECT invoice_line_id FROM raw.fact_sell_in
                             EXCEPT SELECT invoice_line_id FROM kept_line))
                     OR (NULLIF(s.promo_id, '') IS NOT NULL
                         AND s.promo_id IN (
                             SELECT promo_id FROM raw.fact_promo
                             EXCEPT SELECT promo_id FROM kept_promo))
                  )
                ORDER BY s.source_file, s.source_row
                """
            ).df()
            if new.empty:
                break
            added.append(new)
            rows = pd.concat([rows, new], ignore_index=True)
            con.unregister("_excluded")
            con.register("_excluded", rows)
    finally:
        con.unregister("_excluded")
    if not added:
        return pd.DataFrame(columns=["table_name", "source_file", "source_row"])
    return pd.concat(added, ignore_index=True)


@dataclass
class QuarantinePlan:
    """What the findings of one upload mean for loading the core layer."""

    blocking: list[Finding] = field(default_factory=list)
    #: Excluded raw rows: table_name, source_file, source_row, rule_id, reason_hu.
    rows: pd.DataFrame = field(
        default_factory=lambda: pd.DataFrame(
            columns=["table_name", "source_file", "source_row", "rule_id", "reason_hu"]
        )
    )

    @property
    def is_blocked(self) -> bool:
        return bool(self.blocking)


def plan_quarantine(con: duckdb.DuckDBPyConnection, findings: list[Finding]) -> QuarantinePlan:
    """Sort the findings into blocking ones and quarantined rows (with cascades)."""
    blocking = [f for f in findings if handling_of(f.table, f.rule_id) == BLOCKING]
    direct = pd.DataFrame(
        [
            {
                "table_name": f.table,
                "source_file": f.source_file,
                "source_row": f.source_row,
                "rule_id": f.rule_id,
                "reason_hu": RULES[f.rule_id].message_hu,
            }
            for f in findings
            if handling_of(f.table, f.rule_id) == QUARANTINE
        ],
        columns=["table_name", "source_file", "source_row", "rule_id", "reason_hu"],
    )
    if blocking or direct.empty:
        return QuarantinePlan(blocking=blocking, rows=direct)
    cascaded = _cascade(con, direct).assign(rule_id=REF_QUARANTINED, reason_hu=REF_QUARANTINED_HU)
    rows = (
        pd.concat([direct, cascaded], ignore_index=True)
        .drop_duplicates(subset=["table_name", "source_file", "source_row", "rule_id"])
        .sort_values(["table_name", "source_file", "source_row", "rule_id"])
        .reset_index(drop=True)
    )
    rows["source_row"] = rows["source_row"].astype("int64")
    return QuarantinePlan(blocking=[], rows=rows)


def write_load_log(con: duckdb.DuckDBPyConnection, plan: QuarantinePlan) -> int:
    """Write the quarantined rows into ``core.load_log``; returns the number of log rows."""
    if plan.rows.empty:
        return 0
    con.register("_load_log", plan.rows)
    try:
        con.execute(
            """
            INSERT INTO core.load_log
                (table_name, source_file, source_row, action, rule_id, reason_hu)
            SELECT table_name, source_file, source_row, 'quarantined', rule_id, reason_hu
            FROM _load_log
            ORDER BY table_name, source_file, source_row, rule_id
            """
        )
    finally:
        con.unregister("_load_log")
    return len(plan.rows)


@dataclass(frozen=True)
class TableCoverage:
    """Rows of one raw table: all, and those kept out of the core layer."""

    table: str
    rows: int
    excluded: int


@dataclass(frozen=True)
class Coverage:
    """What the analysis rests on (ADR 0021): rows and net invoice value kept."""

    tables: list[TableCoverage]
    invoice_lines: int
    excluded_lines: int
    net_eur_abs: Decimal
    excluded_net_eur_abs: Decimal
    value_readable: bool
    #: Decisive excluded share of invoice lines (value share, or the larger of value and
    #: row share when an excluded line's value cannot be read), 4 decimal places.
    excluded_share: Decimal
    #: customer_id -> excluded share of its net invoice value, only above the warning level.
    customers_over_warning: dict[str, Decimal]

    @property
    def covered_share(self) -> Decimal:
        """Share of the net invoice value (EUR) the analysis covers."""
        return Decimal(1) - self.excluded_share

    @property
    def excluded_rows(self) -> int:
        return sum(t.excluded for t in self.tables)

    @property
    def over_threshold(self) -> bool:
        return self.excluded_share > MAX_QUARANTINE_SHARE


def _ratio(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        return Decimal(0)
    return (part / whole).quantize(RATIO, rounding=ROUND_HALF_UP)


def coverage(con: duckdb.DuckDBPyConnection) -> Coverage:
    """Coverage of the core layer against the raw layer, from ``core.load_log``."""
    tables = []
    for table in RAW_TABLES:
        rows, excluded = con.execute(
            f"""
            SELECT
                count(*),
                count(*) FILTER (WHERE EXISTS (
                    SELECT 1 FROM core.load_log AS l
                    WHERE l.table_name = ? AND l.source_file = r.source_file
                      AND l.source_row = r.source_row))
            FROM raw.{table} AS r
            """,
            [table],
        ).fetchone()
        tables.append(TableCoverage(table, int(rows), int(excluded)))

    lines = con.execute(
        """
        WITH fx AS (
            SELECT currency, TRY_CAST(month AS DATE) AS month,
                   TRY_CAST(eur_per_unit AS DECIMAL(18, 8)) AS eur_per_unit
            FROM raw.dim_fx_rate
        )
        SELECT
            s.customer_id,
            EXISTS (
                SELECT 1 FROM core.load_log AS l
                WHERE l.table_name = 'fact_sell_in' AND l.source_file = s.source_file
                  AND l.source_row = s.source_row
            ) AS excluded,
            abs(TRY_CAST(s.net_invoice_amount AS DECIMAL(18, 2)) * fx.eur_per_unit) AS net_eur
        FROM raw.fact_sell_in AS s
        LEFT JOIN fx
            ON fx.currency = s.currency
            AND fx.month = date_trunc('month', TRY_CAST(s.invoice_date AS DATE))
        ORDER BY s.source_file, s.source_row
        """
    ).fetchall()
    total = sum((Decimal(v) for _, _, v in lines if v is not None), Decimal(0))
    excluded_value = sum((Decimal(v) for _, x, v in lines if x and v is not None), Decimal(0))
    excluded_lines = sum(1 for _, x, _ in lines if x)
    readable = all(v is not None for _, x, v in lines if x)
    share = _ratio(excluded_value, total)
    if not readable:
        share = max(share, _ratio(Decimal(excluded_lines), Decimal(len(lines))))

    per_customer: dict[str, tuple[Decimal, Decimal]] = {}
    for customer, excluded, value in lines:
        if value is None:
            continue
        whole, part = per_customer.get(customer, (Decimal(0), Decimal(0)))
        per_customer[customer] = (
            whole + Decimal(value),
            part + (Decimal(value) if excluded else 0),
        )
    warnings = {
        customer: _ratio(part, whole)
        for customer, (whole, part) in sorted(per_customer.items())
        if _ratio(part, whole) > CUSTOMER_WARNING_SHARE
    }
    return Coverage(
        tables=tables,
        invoice_lines=len(lines),
        excluded_lines=excluded_lines,
        net_eur_abs=total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        excluded_net_eur_abs=excluded_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        value_readable=readable,
        excluded_share=share,
        customers_over_warning=warnings,
    )
