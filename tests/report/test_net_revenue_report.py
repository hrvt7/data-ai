"""Net Revenue Check report (W15, ADR 0014).

1. Content: the report figures are the engine's figures and agree with the hand-checked
   golden results; shares, ordering and findings follow from them.
2. Formatting: German and Hungarian numbers, dates and months, rounded once, half up.
3. PDF: both languages render, the output is byte-for-byte reproducible, the draft
   flag only disappears with an approver, unknown languages are refused.
4. Missing data stops the report instead of printing an empty result.
"""

from __future__ import annotations

import csv
import re
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from cri import db
from cri.learning.datasets import dataset_path
from cri.metrics.waterfall import customer_profitability, price_waterfall
from cri.report import ReportMeta, build_report, net_revenue_check
from cri.report import model as report_model
from cri.report.texts import texts

GOLDEN_EXPECTED = Path(__file__).resolve().parents[2] / "data" / "golden" / "expected"
META = ReportMeta(
    client_name="Arany Kft. (teszt)",
    report_date="2026-12-02",
    dataset_label="golden",
    run_id="test-run",
    code_version="0.1.0",
)


@pytest.fixture(scope="module")
def golden_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return dataset_path("golden", tmp_path_factory.mktemp("golden"))


@pytest.fixture(scope="module")
def report(golden_db: Path) -> report_model.ReportData:
    con = db.connect(golden_db, read_only=True)
    try:
        return build_report(con)
    finally:
        con.close()


def _pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b(?!s)", pdf))


# --------------------------------------------------------------------------- content


def test_totals_match_hand_checked_golden(report: report_model.ReportData) -> None:
    """Net invoice, COGS, off-invoice and contribution equal the golden expected sums."""
    with (GOLDEN_EXPECTED / "customer_month_summary.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    def total(column: str) -> Decimal:
        return sum((Decimal(r[column]) for r in rows), Decimal(0))

    assert report.totals["net_invoice_eur"] == total("net_invoice_amount_eur")
    assert report.totals["cogs_eur"] == total("cogs_eur")
    assert report.totals["off_invoice_eur"] == total("off_invoice_eur")
    assert report.totals["contribution_eur"] == total("margin_after_off_invoice_eur")


def test_waterfall_steps_are_the_engine_waterfall(
    golden_db: Path, report: report_model.ReportData
) -> None:
    """Every printed step is the engine's measure; each level = previous level − step."""
    con = db.connect(golden_db, read_only=True)
    try:
        waterfall = price_waterfall(con)
    finally:
        con.close()
    steps = {s.measure: s for s in report.waterfall}
    for measure, step in steps.items():
        assert step.amount_eur == sum(waterfall[measure], Decimal(0))
    levels = [s for s in report.waterfall if s.kind == "total"]
    deductions = [s for s in report.waterfall if s.kind == "deduction"]
    for before, step, after in zip(levels[:-1], deductions, levels[1:], strict=True):
        assert before.amount_eur - step.amount_eur == after.amount_eur
    assert steps["list_revenue_eur"].share_of_list == Decimal("1.0000")


def test_customers_sorted_and_equal_engine_profitability(
    golden_db: Path, report: report_model.ReportData
) -> None:
    """Customer rows are the engine's profitability, largest net invoice first."""
    con = db.connect(golden_db, read_only=True)
    try:
        engine = customer_profitability(price_waterfall(con)).set_index("customer_id")
    finally:
        con.close()
    nets = [c.net_invoice_eur for c in report.customers]
    assert nets == sorted(nets, reverse=True)
    for c in report.customers:
        row = engine.loc[c.customer_id]
        assert c.contribution_eur == row["contribution_eur"]
        assert c.contribution_margin == row["contribution_margin"]
        assert c.off_invoice_rate == report_model.share(
            row["off_invoice_eur"], row["net_invoice_eur"]
        )
    assert (
        sum((c.net_invoice_eur for c in report.customers), Decimal(0))
        == (report.totals["net_invoice_eur"])
    )


def test_pvm_components_add_up(report: report_model.ReportData) -> None:
    """The bridge on the PVM page closes: base + components = current."""
    assert report.pvm is not None
    p = report.pvm
    assert sum(p.components.values(), Decimal(0)) == p.change_eur
    assert p.base_revenue_eur + p.change_eur == p.current_revenue_eur


def test_findings_state_computed_values(report: report_model.ReportData) -> None:
    """Findings are keys with the engine's values, never free text."""
    by_key = {f.key: dict(f.values) for f in report.findings}
    assert set(by_key) >= {"gap", "pass_through", "promotions", "pvm"}
    gap = by_key["gap"]
    assert gap["amount"] == report.totals["list_revenue_eur"] - report.totals["net_net_eur"]
    low = min(report.customers, key=lambda c: c.contribution_margin)
    margin_key = "margin_negative" if low.contribution_margin < 0 else "margin_low"
    assert by_key[margin_key]["customer"] == low.name
    assert by_key["pass_through"]["leakage_eur"] == report.pass_through_totals["leakage_eur"]
    assert by_key["promotions"]["paid_off_count"] == sum(
        p.paid_off_count for p in report.promotions
    )


def test_no_invoice_lines_stops_the_report(
    golden_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An empty core layer raises instead of printing a report of zeros (CLAUDE.md 4.6)."""
    monkeypatch.setattr(report_model, "price_waterfall", lambda con: pd.DataFrame())
    con = db.connect(golden_db, read_only=True)
    try:
        with pytest.raises(ValueError, match="nothing to report"):
            build_report(con)
    finally:
        con.close()


# --------------------------------------------------------------------------- formatting


def test_german_and_hungarian_number_formats() -> None:
    """Whole euros, one-decimal shares, half up; typographic minus; local separators."""
    de, hu = texts("de"), texts("hu")
    assert de.money(Decimal("1234567.5")) == "1.234.568\u00a0€"
    assert hu.money(Decimal("1234567.5")) == "1\u00a0234\u00a0568\u00a0€"
    assert de.money(Decimal("-196030.4")) == "−196.030\u00a0€"
    assert de.money(Decimal("0.4"), signed=True) == "0\u00a0€"
    assert de.money(Decimal("820605.59"), signed=True) == "+820.606\u00a0€"
    assert de.pct(Decimal("0.0648")) == "6,5\u00a0%"
    assert hu.pct(Decimal("-0.048")) == "−4,8%"
    assert hu.pct(None) == "–"
    assert de.money_m(Decimal("44969117.04")) == "44,97\u00a0Mio. €"
    assert de.factor(Decimal("2.0188")) == "×2,02"


def test_dates_and_months() -> None:
    de, hu = texts("de"), texts("hu")
    assert de.date("2026-01-19") == "19.01.2026"
    assert hu.date("2026-01-19") == "2026. 01. 19."
    assert de.period("2024-12", "2026-11") == "Dez 2024 – Nov 2026"
    assert hu.period("2024-12", "2026-11") == "2024. dec. – 2026. nov."


def test_both_languages_have_the_same_strings() -> None:
    from cri.report.texts import _STRINGS

    assert set(_STRINGS["de"]) == set(_STRINGS["hu"])


# --------------------------------------------------------------------------- pdf


@pytest.mark.parametrize("lang", ["de", "hu"])
def test_pdf_renders_and_is_reproducible(golden_db: Path, lang: str) -> None:
    """A PDF with a cover and seven sections; two runs give identical bytes."""
    con = db.connect(golden_db, read_only=True)
    try:
        first = net_revenue_check(con, META, lang)
        second = net_revenue_check(con, META, lang)
    finally:
        con.close()
    assert first.startswith(b"%PDF-")
    assert first == second
    assert _pages(first) == 8


def test_draft_flag_needs_an_approver(golden_db: Path) -> None:
    """Without ``approved_by`` the report is a draft; naming the approver changes it."""
    con = db.connect(golden_db, read_only=True)
    try:
        draft = net_revenue_check(con, META, "de")
        approved = net_revenue_check(
            con, ReportMeta(**(META.__dict__ | {"approved_by": "Fruzsina"})), "de"
        )
    finally:
        con.close()
    assert draft != approved


def test_unknown_language_is_refused(golden_db: Path) -> None:
    con = db.connect(golden_db, read_only=True)
    try:
        with pytest.raises(ValueError, match="Unknown report language"):
            net_revenue_check(con, META, "en")
    finally:
        con.close()


class _Canvas:
    """Records the strings a page decoration draws."""

    def __init__(self) -> None:
        self.strings: list[str] = []

    def drawString(self, x: float, y: float, text: str) -> None:
        self.strings.append(text)

    drawRightString = drawString

    def __getattr__(self, name: str):
        return lambda *args, **kwargs: None


@pytest.mark.parametrize(
    ("lang", "approved_by", "expected"),
    [
        ("de", None, "ENTWURF – nicht freigegeben"),
        ("hu", None, "TERVEZET – nincs jóváhagyva"),
        ("de", "Fruzsina", "Freigegeben von Fruzsina"),
        ("hu", "Fruzsina", "Jóváhagyta: Fruzsina"),
    ],
)
def test_status_line_on_every_page(lang: str, approved_by: str | None, expected: str) -> None:
    """The page header states draft or approval in the report language."""
    from cri.report.pdf import _register_fonts, _status

    _register_fonts()
    for cover in (True, False):
        canvas = _Canvas()
        _status(canvas, texts(lang), ReportMeta("X", "2026-12-02", approved_by=approved_by), cover)
        assert expected in canvas.strings


def test_cli_writes_both_languages(golden_db: Path, tmp_path: Path) -> None:
    """``cri report`` writes the premium report and the detailed appendix, DE and HU."""
    from cri.cli import main

    code = main(["report", str(golden_db), "--client", "Arany Kft.", "--out", str(tmp_path),
                 "--date", "2026-12-02"])  # fmt: skip
    assert code == 0
    for lang in ("de", "hu"):
        for kind in ("net-revenue-check", "net-revenue-check-detail"):
            assert (tmp_path / f"{kind}_{lang}_draft.pdf").read_bytes().startswith(b"%PDF-")
    assert main(["report", str(tmp_path / "missing.duckdb"), "--client", "X"]) == 2
