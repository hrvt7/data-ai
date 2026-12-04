"""Coverage in the client reports (ADR 0021): the reports say what they rest on."""

from __future__ import annotations

import html
from datetime import date

import duckdb
import pytest

from cri.load import load_core
from cri.quality.quarantine import coverage, plan_quarantine, write_load_log
from cri.quality.report import Finding
from cri.report import ReportMeta
from cri.report.coverage import COVERAGE_TEXTS, report_coverage
from cri.report.premium import build_premium, premium_html
from cri.report.pulse import build_pulse
from cri.report.pulse.html import pulse_html
from cri.report.texts import texts
from cri.simulator.dims import build_calendar
from golden_db import golden_raw

META = ReportMeta("Golden GmbH", "2026-12-04", "golden", run_id="run-1", code_version="0.1.0")


def _load(quarantined: list[Finding]) -> duckdb.DuckDBPyConnection:
    con = golden_raw()
    con.execute("BEGIN TRANSACTION")
    write_load_log(con, plan_quarantine(con, quarantined))
    load_core(con, build_calendar(date(2026, 1, 1), date(2026, 12, 31)))
    con.execute("COMMIT")
    return con


@pytest.mark.parametrize("lang", ["de", "hu"])
def test_reports_state_the_coverage_of_quarantined_data(lang: str) -> None:
    """Line 7 (C03, CHF) out: the method page gives the covered share and the row
    counts from the engine, names C03's distortion, and the cover shows the share."""
    con = _load([Finding("fact_sell_in", 7, "SI_NO_COGS", "fact_sell_in.csv")])
    cov = coverage(con)
    t, s = texts(lang), COVERAGE_TEXTS[lang]
    expected = s["partial"].format(
        share=t.pct(cov.covered_share), rows=t.integer(1), lines=t.integer(1)
    )
    premium = html.unescape(premium_html(build_premium(con), META, lang))
    assert expected in premium
    assert s["cover"].format(share=t.pct(cov.covered_share)) in premium
    assert "C03" in cov.customers_over_warning
    names = dict(con.execute("SELECT customer_id, customer_name FROM core.dim_customer").fetchall())
    assert names["C03"] in premium.split(s["title"])[1]
    pulse = html.unescape(pulse_html(build_pulse(con), META, lang))
    assert expected in pulse


@pytest.mark.parametrize("lang", ["de", "hu"])
def test_complete_data_is_reported_as_complete(lang: str) -> None:
    con = _load([])
    premium = html.unescape(premium_html(build_premium(con), META, lang))
    assert COVERAGE_TEXTS[lang]["full"] in premium
    cover = COVERAGE_TEXTS[lang]["cover"].split("{")[0]
    assert cover not in premium  # no cover note without exclusions


def test_a_database_without_load_log_has_no_coverage() -> None:
    con = _load([])
    con.execute("DROP TABLE core.load_log")
    assert report_coverage(con) is None
    assert build_premium(con).coverage is None
