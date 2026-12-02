"""Commercial Pulse (W19, ADR 0018).

1. Month figures are sums and ratios of the engine's waterfall for that month.
2. Comparison: the same month a year earlier when the data has it, else the previous.
3. Watch list: negative margin or a drop of at least 2 percentage points.
4. HTML: pure function of its inputs, both languages complete; PDF renders.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest

from cri import db
from cri.learning.datasets import dataset_path
from cri.metrics.waterfall import price_waterfall
from cri.report import ReportMeta
from cri.report.premium import BrowserMissingError
from cri.report.pulse import build_pulse, pulse_html, pulse_report
from cri.report.pulse.content import WATCH_MARGIN_DROP, shift_month
from cri.report.pulse.texts import PULSE
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate

META = ReportMeta("Alpenkorn Foods", "2026-12-02", "seed-42", run_id="r", code_version="0.1.0")


@pytest.fixture(scope="module")
def sim_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    config = SimulatorConfig()
    sim = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(sim.tables, config, out, sim.truths)
    return out / DATABASE_NAME


def pulse(path: Path, month: str | None = None):
    con = db.connect(path, read_only=True)
    try:
        return build_pulse(con, month), price_waterfall(con)
    finally:
        con.close()


def test_shift_month() -> None:
    assert shift_month("2026-01", -1) == "2025-12"
    assert shift_month("2026-11", -12) == "2025-11"
    assert shift_month("2025-12", 1) == "2026-01"


def test_month_totals_are_the_waterfall_of_the_month(sim_db: Path) -> None:
    data, wf = pulse(sim_db)
    assert data.month == max(wf["month"])
    rows = wf[wf["month"] == data.month]
    for key in ("net_invoice_eur", "off_invoice_eur", "contribution_eur"):
        assert data.current.measures[key] == sum(rows[key], Decimal(0))
    assert data.current.units == int(rows["units"].sum())
    assert data.compare == "last_year"
    assert data.last_year.month == shift_month(data.month, -12)
    assert sum(data.bridge.components.values(), Decimal(0)) == data.bridge.change_eur
    assert len(data.trend) == 13


def test_watch_list_rule(sim_db: Path) -> None:
    data, _ = pulse(sim_db, "2026-01")
    for c in data.customers:
        expected = (c.margin is not None and c.margin < 0) or (
            c.margin_change is not None and c.margin_change <= -WATCH_MARGIN_DROP
        )
        assert (c in data.watch) == expected
    assert "Retailer D" in {c.name for c in data.watch}  # truth: the loss-making customer


def test_open_pass_through_after_the_increase(sim_db: Path) -> None:
    """January 2026: the increase of 19 January is still open at several customers;
    before it (December 2025) nothing is open."""
    jan, _ = pulse(sim_db, "2026-01")
    assert {c["customer"] for c in jan.pass_through_open} >= {"Retailer C", "Retailer D"}
    assert jan.pass_through_month_eur > 0
    dec, _ = pulse(sim_db, "2025-12")
    assert dec.pass_through_open == []


def test_small_dataset_compares_with_previous_month(tmp_path: Path) -> None:
    data, _ = pulse(dataset_path("golden", tmp_path))
    assert (data.month, data.compare, data.last_year) == ("2026-04", "previous", None)
    assert data.previous.month == "2026-03"


def test_unknown_month_is_refused(sim_db: Path) -> None:
    with pytest.raises(ValueError, match="No invoice lines in 2030-01"):
        pulse(sim_db, "2030-01")


def test_html_and_languages(sim_db: Path) -> None:
    data, _ = pulse(sim_db)
    html = pulse_html(data, META, "hu")
    assert html == pulse_html(data, META, "hu")
    assert "2026. nov.: a nettó árbevétel" in html
    assert html.count('<section class="page') == 7
    assert set(PULSE["de"]) == set(PULSE["hu"])
    for key, value in PULSE["de"].items():
        assert set(re.findall(r"{(\w+)}", value)) == set(re.findall(r"{(\w+)}", PULSE["hu"][key]))


def test_pdf_renders(sim_db: Path) -> None:
    con = db.connect(sim_db, read_only=True)
    try:
        pdf = pulse_report(con, META, "de")
    except BrowserMissingError:
        pytest.skip("no Chromium-based browser on this machine")
    finally:
        con.close()
    assert pdf.startswith(b"%PDF-")
    assert len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf)) == 7
