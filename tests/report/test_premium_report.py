"""Premium Net Revenue Check (W17, ADR 0016).

1. Content: the price band and the focus customer are ratios of engine measures.
2. HTML: a pure function of its inputs; action titles carry the engine's figures;
   draft, approval and synthetic labels; both languages complete.
3. PDF: renders with a Chromium-based browser (skipped only where none is installed;
   the CI installs one).
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from cri import db
from cri.metrics.opportunity import opportunity_sizing
from cri.report import ReportMeta
from cri.report.premium import BrowserMissingError, build_premium, premium_html, premium_report
from cri.report.premium.content import price_band
from cri.report.premium.texts import PREMIUM
from cri.report.texts import texts
from cri.simulator.config import SimulatorConfig
from cri.simulator.output import DATABASE_NAME, write_run
from cri.simulator.run import simulate

META = ReportMeta("Alpenkorn Foods", "2026-12-02", "seed-42", run_id="run-1", code_version="0.1.0")


@pytest.fixture(scope="module")
def sim_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    config = SimulatorConfig()
    sim = simulate(config)
    out = tmp_path_factory.mktemp("sim") / "run"
    write_run(sim.tables, config, out, sim.truths)
    return out / DATABASE_NAME


@pytest.fixture(scope="module")
def data(sim_db: Path):
    con = db.connect(sim_db, read_only=True)
    try:
        return build_premium(con)
    finally:
        con.close()


def test_price_band_is_net_net_per_unit() -> None:
    """S1 has the most net-net (100 + 60); X pays 100/20 = 5, Y 60/30 = 2. S2 ignored."""
    frame = pd.DataFrame(
        [
            ("X", "S1", 20, "120", "100"),
            ("Y", "S1", 30, "150", "60"),
            ("X", "S2", 10, "50", "40"),
        ],
        columns=["customer_id", "sku_id", "units", "list_revenue_eur", "net_net_eur"],
    ).assign(
        list_revenue_eur=lambda f: f["list_revenue_eur"].map(Decimal),
        net_net_eur=lambda f: f["net_net_eur"].map(Decimal),
    )
    sku, band = price_band(frame, {"X": "Xa", "Y": "Ya"})
    assert sku == "S1"
    assert [(b.customer_name, b.net_net_per_unit, b.list_per_unit) for b in band] == [
        ("Xa", Decimal(5), Decimal(6)),
        ("Ya", Decimal(2), Decimal(5)),
    ]


def test_focus_is_the_lowest_margin_customer(data) -> None:
    """Retailer D (truth: the only negative-contribution customer) is the focus page."""
    assert data.focus is not None
    assert data.focus.name == "Retailer D"
    assert data.focus.margin == min(c.contribution_margin for c in data.report.customers)
    assert data.focus.benchmark_rate is not None
    assert data.band[-1].customer_name == "Retailer D"


def test_html_is_deterministic_and_states_engine_figures(sim_db: Path, data) -> None:
    html = premium_html(data, META, "hu")
    assert html == premium_html(data, META, "hu")
    con = db.connect(sim_db, read_only=True)
    try:
        opp = opportunity_sizing(con)
    finally:
        con.close()
    t = texts("hu")
    assert f"Évente {t.money_m(opp.low_annual_eur)}–{t.money_m(opp.total_annual_eur)}" in html
    assert t.pct(data.focus.margin) in html
    assert "Retailer D veszteséges" in html
    assert html.count('<section class="page') == 11


@pytest.mark.parametrize(
    ("meta", "present", "absent"),
    [
        (META, ["TERVEZET · NINCS JÓVÁHAGYVA"], ["JÓVÁHAGYTA", "SZINTETIKUS"]),
        (
            ReportMeta(**(META.__dict__ | {"approved_by": "Fruzsina", "synthetic": True})),
            ["JÓVÁHAGYTA · Fruzsina", "SZINTETIKUS DEMÓADAT"],
            ["TERVEZET"],
        ),
    ],
)
def test_status_labels(data, meta: ReportMeta, present: list[str], absent: list[str]) -> None:
    html = premium_html(data, meta, "hu")
    for text in present:
        assert text in html
    for text in absent:
        assert text not in html


def test_both_languages_have_the_same_strings() -> None:
    assert set(PREMIUM["de"]) == set(PREMIUM["hu"])
    for lang in ("de", "hu"):
        for key, value in PREMIUM[lang].items():
            fields = set(re.findall(r"{(\w+)}", value))
            other = set(re.findall(r"{(\w+)}", PREMIUM["hu" if lang == "de" else "de"][key]))
            assert fields == other, key


def test_german_html(data) -> None:
    html = premium_html(data, META, "de")
    assert 'lang="de"' in html
    assert "Ab 30\u00a0% Rabatt hat sich keine einzige Aktion gelohnt" in html


def test_pdf_renders(sim_db: Path) -> None:
    con = db.connect(sim_db, read_only=True)
    try:
        pdf = premium_report(con, META, "de")
    except BrowserMissingError:
        pytest.skip("no Chromium-based browser on this machine")
    finally:
        con.close()
    assert pdf.startswith(b"%PDF-")
    assert len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf)) == 11


@pytest.mark.parametrize("lang", ["de", "hu"])
def test_small_dataset_renders_without_missing_pages(tmp_path: Path, lang: str) -> None:
    """The golden mini dataset (3 customers, no channel peers) still gives a full report:
    levers without a benchmark are left out, never guessed."""
    from cri.learning.datasets import dataset_path

    con = db.connect(dataset_path("golden", tmp_path), read_only=True)
    try:
        data = build_premium(con)
    finally:
        con.close()
    assert not [i for i in data.opportunity.items if i.lever == "off_invoice_excess"]
    html = premium_html(data, META, lang)
    assert html.count('<section class="page') >= 9
