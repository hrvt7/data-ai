"""Deliberate defects (T09): the quality check finds exactly the injected defects.

Hit rate = found expected findings / expected findings; false alarms = findings that
are not expected. Done means 100 % and 0, for several seeds, in memory and after the
dirty copy has gone through files and the raw layer.
"""

import json
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

from cri import db
from cri.schema.contracts import validate_database, validate_frames
from cri.simulator.config import SimulatorConfig
from cri.simulator.defects import DEFECT_TYPES, DirtyRun
from cri.simulator.output import DATABASE_NAME, to_raw_frames, write_run
from cri.simulator.run import simulate

CONFIG = SimulatorConfig()
SIM = simulate(CONFIG, defects=True)
DIRTY: DirtyRun = SIM.dirty


def found(report: object) -> set[tuple[str, int, str]]:
    return {(f.table, f.source_row, f.rule_id) for f in report.findings}


def score(expected: set, actual: set) -> tuple[float, int]:
    """Hit rate and number of false alarms."""
    return len(expected & actual) / len(expected), len(actual - expected)


@pytest.mark.parametrize("seed", [0, 1, 7, 42])
def test_quality_check_finds_exactly_the_injected_defects(seed: int) -> None:
    sim = simulate(SimulatorConfig(seed=seed), defects=True)
    expected = sim.dirty.expected_findings()
    actual = found(validate_frames(sim.dirty.frames))
    assert score(expected, actual) == (1.0, 0), (
        f"missed: {sorted(expected - actual)}, false alarms: {sorted(actual - expected)}"
    )


def test_every_defect_type_is_present() -> None:
    counts = Counter(d["defect"] for d in DIRTY.defects)
    assert set(counts) == set(DEFECT_TYPES)
    n = CONFIG.defects_per_type
    assert counts["duplicate_invoice_line"] == 2 * n  # original and copy
    for defect in ("negative_invoice_quantity", "credit_note_without_reference"):
        assert counts[defect] == n
    assert counts["wrong_currency"] == counts["unmapped_retailer_code"] == n
    assert counts["missing_cogs"] >= 1


def test_clean_run_is_unchanged_and_has_no_findings() -> None:
    clean = simulate(CONFIG)
    for table, frame in clean.tables.items():
        pd.testing.assert_frame_equal(SIM.tables[table], frame)
    assert validate_frames(to_raw_frames(SIM.tables)).findings == []


def test_regular_credit_notes_are_not_flagged() -> None:
    """No credit-note rule fires on a regular credit note; a credit note is reported
    only where a defect was injected into it (or it falls into the COGS gap)."""
    si = DIRTY.frames["fact_sell_in"]
    credit_rows = set(si.loc[si["document_type"] == "credit_note", "source_row"])
    deliberate = {
        d["source_row"] for d in DIRTY.defects if d["defect"] == "credit_note_without_reference"
    }
    findings = [
        f
        for f in validate_frames(DIRTY.frames).findings
        if f.table == "fact_sell_in" and f.source_row in credit_rows
    ]
    assert len(credit_rows) > 100
    assert {f.source_row for f in findings if f.rule_id.startswith("SI_CREDIT")} == deliberate
    expected_rows = {row for table, row, _ in DIRTY.expected_findings() if table == "fact_sell_in"}
    assert {f.source_row for f in findings} <= expected_rows


def test_defective_rows_look_like_real_mistakes() -> None:
    si = DIRTY.frames["fact_sell_in"].set_index("source_row")
    by_type: dict[str, list[int]] = {}
    for d in DIRTY.defects:
        by_type.setdefault(d["defect"], []).append(d["source_row"])
    for row in by_type["negative_invoice_quantity"]:
        line = si.loc[row]
        assert line["document_type"] == "invoice"
        assert int(line["quantity_units"]) < 0 and float(line["gross_amount"]) < 0
    for row in by_type["credit_note_without_reference"]:
        assert si.loc[row, "reference_invoice_line_id"] == ""
    for row in by_type["wrong_currency"]:
        assert si.loc[row, "currency"] == "CHF"
    duplicated = si.loc[by_type["duplicate_invoice_line"]]
    groups = duplicated.groupby("invoice_line_id")
    assert len(groups) == CONFIG.defects_per_type
    for _, group in groups:
        assert len(group) == 2
        assert group.drop(columns="source_file").drop_duplicates().shape[0] == 1


def test_dirty_copy_through_files_and_raw_layer(tmp_path: Path) -> None:
    out = tmp_path / "dirty"
    manifest = write_run(DIRTY.frames, CONFIG, out, load_core=False, defects=DIRTY.defects)
    assert not (out / "parquet").exists()
    written = json.loads((out / "defects.json").read_text("utf-8"))
    assert written == {"seed": CONFIG.seed, "defects": DIRTY.defects}
    assert "defects.json" in json.loads(manifest.read_text("utf-8"))["files"]
    con = db.connect(out / DATABASE_NAME, read_only=True)
    try:
        assert con.execute("SELECT count(*) FROM core.fact_sell_in").fetchone()[0] == 0
        actual = found(validate_database(con))
    finally:
        con.close()
    assert score(DIRTY.expected_findings(), actual) == (1.0, 0)


def test_same_seed_gives_the_same_defects() -> None:
    again = simulate(CONFIG, defects=True).dirty
    assert again.defects == DIRTY.defects
    for table, frame in DIRTY.frames.items():
        pd.testing.assert_frame_equal(again.frames[table], frame)


def test_documented_defect_count_matches() -> None:
    doc = (Path(__file__).resolve().parents[2] / "docs" / "simulator.md").read_text("utf-8")
    assert f"Seed 42-vel ez {len(DIRTY.expected_findings())} jelzés." in doc
    assert f"Hibafajtánként {CONFIG.defects_per_type} sor" in doc
    assert f"{CONFIG.cogs_gap_days} nappal később" in doc
