"""Deliberate data defects (T09): a "dirty" copy of a run with an exact defect list.

The clean run is never changed. The dirty copy holds the raw text files a client
might really send, with six kinds of defect injected. Each defect states which
findings the quality check (T04) must report for it: table, source row and rule.
``tests/simulator/test_defects.py`` checks that the quality check finds exactly
these, nothing more and nothing less, and leaves the regular credit notes alone.

Defects and the finding each must produce:

- ``duplicate_invoice_line``: an invoice line is exported twice (copy at the end
  of the file) -> ``DUP_FULL`` on both rows.
- ``missing_cogs``: the second COGS period of one SKU starts ``cogs_gap_days``
  late -> ``SI_NO_COGS`` on every line of that SKU in the gap.
- ``unmapped_retailer_code``: a sell-out row carries an article code the mapping
  does not know -> ``FK`` on that row.
- ``negative_invoice_quantity``: an invoice line has quantity and amounts with a
  minus sign -> ``SI_INVOICE_NOT_POSITIVE``.
- ``credit_note_without_reference``: a credit note lost its reference
  -> ``SI_CREDIT_NO_REFERENCE``.
- ``wrong_currency``: an EUR customer's invoice line says CHF
  -> ``SI_CURRENCY_MISMATCH``.

Rows are chosen at random (from the run's generator, after every clean draw) among
invoice lines that are not credited, not of the COGS-gap SKU and not used by another
defect, so the defects never interact. All values stay well-formed text.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd

from cri.simulator.config import CUSTOMERS, SimulatorConfig
from cri.simulator.output import to_raw_frames

__all__ = ["DEFECT_TYPES", "DirtyRun", "inject_defects"]

DEFECT_TYPES: tuple[str, ...] = (
    "duplicate_invoice_line",
    "missing_cogs",
    "unmapped_retailer_code",
    "negative_invoice_quantity",
    "credit_note_without_reference",
    "wrong_currency",
)


@dataclass(frozen=True)
class DirtyRun:
    """Raw text frames with defects (with ``source_file``/``source_row``) and the
    expected findings, one dict per (defect, table, source_row, rule_id)."""

    frames: dict[str, pd.DataFrame]
    defects: list[dict[str, object]]

    def expected_findings(self) -> set[tuple[str, int, str]]:
        """(table, source_row, rule_id) of every finding the quality check must report."""
        return {(d["table"], d["source_row"], d["rule_id"]) for d in self.defects}


def _negate(text: str) -> str:
    value = Decimal(text)
    return format(-value, "f") if value != 0 else text


def inject_defects(
    config: SimulatorConfig, tables: dict[str, pd.DataFrame], rng: np.random.Generator
) -> DirtyRun:
    """Build the dirty copy of a clean run's tables."""
    frames = {name: frame.copy() for name, frame in to_raw_frames(tables).items()}
    si = frames["fact_sell_in"]
    defects: list[dict[str, object]] = []

    def record(defect: str, table: str, row: int, rule: str, note: str) -> None:
        defects.append(
            {"defect": defect, "table": table, "source_row": int(row), "rule_id": rule,
             "note": note}
        )  # fmt: skip

    # 1. Missing COGS: the later COGS period of one SKU starts late, leaving a gap.
    cogs = frames["fact_cogs"]
    latest = cogs.groupby("sku_id")["valid_from"].transform("max")
    two_periods = cogs["sku_id"].map(cogs["sku_id"].value_counts()) == 2
    second = cogs[two_periods & (cogs["valid_from"] == latest)]
    sku_with_gap = None
    for pos in rng.permutation(len(second)).tolist():
        row = second.iloc[pos]
        start = date.fromisoformat(row["valid_from"])
        gap_end = start + timedelta(days=config.cogs_gap_days - 1)
        in_gap = si[
            (si["sku_id"] == row["sku_id"])
            & (si["invoice_date"] >= start.isoformat())
            & (si["invoice_date"] <= gap_end.isoformat())
        ]
        if len(in_gap):
            cogs.loc[second.index[pos], "valid_from"] = (gap_end + timedelta(days=1)).isoformat()
            sku_with_gap = row["sku_id"]
            for line in in_gap.itertuples(index=False):
                record(
                    "missing_cogs",
                    "fact_sell_in",
                    line.source_row,
                    "SI_NO_COGS",
                    f"{sku_with_gap}: no COGS from {start} to {gap_end}",
                )
            break
    if sku_with_gap is None:  # pragma: no cover - every SKU sells in a 4-week window
        raise ValueError("No SKU with invoice lines in a COGS gap")

    # Candidate invoice lines for the row defects: never credited, not the gap SKU.
    credited = set(si.loc[si["document_type"] == "credit_note", "reference_invoice_line_id"])
    candidates = si[
        (si["document_type"] == "invoice")
        & ~si["invoice_line_id"].isin(credited)
        & (si["sku_id"] != sku_with_gap)
    ]
    order = rng.permutation(len(candidates)).tolist()
    picked = iter(candidates.index[order].tolist())
    n = config.defects_per_type

    # 2. Duplicate invoice line: exported twice, the copy at the end of the file.
    copies = []
    for _ in range(n):
        index = next(picked)
        copies.append(si.loc[index].copy())
        record(
            "duplicate_invoice_line",
            "fact_sell_in",
            si.loc[index, "source_row"],
            "DUP_FULL",
            f"invoice line {si.loc[index, 'invoice_line_id']} (original)",
        )
    for offset, copy in enumerate(copies, start=1):
        copy["source_row"] = len(si) + offset
        record(
            "duplicate_invoice_line",
            "fact_sell_in",
            copy["source_row"],
            "DUP_FULL",
            f"invoice line {copy['invoice_line_id']} (copy)",
        )
    si = pd.concat([si, pd.DataFrame(copies)], ignore_index=True)

    # 3. Negative quantity on an invoice: sign error on quantity and all amounts.
    for _ in range(n):
        index = next(picked)
        for column in (
            "quantity_units",
            "gross_amount",
            "on_invoice_discount",
            "net_invoice_amount",
        ):
            si.loc[index, column] = _negate(si.loc[index, column])
        record(
            "negative_invoice_quantity",
            "fact_sell_in",
            si.loc[index, "source_row"],
            "SI_INVOICE_NOT_POSITIVE",
            f"invoice line {si.loc[index, 'invoice_line_id']}",
        )  # fmt: skip

    # 4. Wrong currency: an EUR customer's line says CHF (a rate exists, so only this).
    eur_customers = {c.customer_id for c in CUSTOMERS if c.invoice_currency == "EUR"}
    for _ in range(n):
        index = next(picked)
        while si.loc[index, "customer_id"] not in eur_customers:
            index = next(picked)
        si.loc[index, "currency"] = "CHF"
        record(
            "wrong_currency",
            "fact_sell_in",
            si.loc[index, "source_row"],
            "SI_CURRENCY_MISMATCH",
            f"invoice line {si.loc[index, 'invoice_line_id']}: CHF instead of EUR",
        )

    # 5. Credit note without reference (a regular credit note loses its reference).
    credits = si[(si["document_type"] == "credit_note") & (si["sku_id"] != sku_with_gap)]
    for pos in rng.choice(len(credits), size=n, replace=False).tolist():
        index = credits.index[pos]
        si.loc[index, "reference_invoice_line_id"] = ""
        record(
            "credit_note_without_reference",
            "fact_sell_in",
            si.loc[index, "source_row"],
            "SI_CREDIT_NO_REFERENCE",
            f"credit line {si.loc[index, 'invoice_line_id']}",
        )
    frames["fact_sell_in"] = si

    # 6. Unmapped retailer article code in the sell-out.
    sell_out = frames["fact_sell_out"]
    known = set(frames["map_retailer_sku"]["retailer_sku_code"])
    for pos in rng.choice(len(sell_out), size=n, replace=False).tolist():
        index = sell_out.index[pos]
        code = sell_out.loc[index, "retailer_sku_code"]
        new_code = code
        while new_code in known:
            new_code = f"{code[0]}{int(rng.integers(100_000, 1_000_000))}"
        known.add(new_code)
        sell_out.loc[index, "retailer_sku_code"] = new_code
        record(
            "unmapped_retailer_code",
            "fact_sell_out",
            sell_out.loc[index, "source_row"],
            "FK",
            f"{sell_out.loc[index, 'customer_id']}: unknown article code {new_code}",
        )
    defects.sort(key=lambda d: (d["defect"], d["table"], d["source_row"]))
    return DirtyRun(frames=frames, defects=defects)
