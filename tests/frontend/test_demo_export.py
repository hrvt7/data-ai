"""The committed frontend demo data equals what the engine exports today.

The web frontend shows these JSON files as synthetic demo data. If engine logic or
the simulator changes, this test fails until `uv run cri frontend-demo --out
frontend/src/data/demo` is re-run, so the UI never shows numbers the engine
would no longer produce.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cri.frontend_demo import DEMO_FILES, DEMO_PDFS, export_demo

COMMITTED = Path(__file__).resolve().parents[2] / "frontend" / "src" / "data" / "demo"
COMMITTED_PDFS = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo"


@pytest.fixture(scope="module")
def exported(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Export the demo data into a temporary folder."""
    out = tmp_path_factory.mktemp("demo")
    export_demo(out, pdf_dir=out / "pdf")
    return out


@pytest.mark.parametrize("name", DEMO_FILES)
def test_committed_demo_matches_engine(exported: Path, name: str) -> None:
    """Each committed JSON file is byte-identical to a fresh export."""
    assert (COMMITTED / name).read_bytes() == (exported / name).read_bytes(), (
        f"{name} elavult: futtasd: uv run cri frontend-demo --out frontend/src/data/demo"
    )


@pytest.mark.parametrize("name", DEMO_PDFS)
def test_committed_demo_reports_match_engine(exported: Path, name: str) -> None:
    """The demo PDFs the frontend serves are byte-identical to a fresh report."""
    assert (COMMITTED_PDFS / name).read_bytes() == (exported / "pdf" / name).read_bytes(), (
        f"{name} elavult: futtasd: uv run cri frontend-demo --out frontend/src/data/demo"
    )


def test_demo_is_labelled_synthetic(exported: Path) -> None:
    """The metadata marks the data as synthetic with a Hungarian disclaimer."""
    meta = json.loads((exported / "meta.json").read_text(encoding="utf-8"))
    assert meta["synthetic"] is True
    assert "Szintetikus" in meta["disclaimer"]


def test_demo_totals_match_customer_totals(exported: Path) -> None:
    """Customer totals add up to the overall waterfall (cent tolerance per row)."""
    total = json.loads((exported / "waterfall_total.json").read_text(encoding="utf-8"))
    customers = json.loads((exported / "customer_totals.json").read_text(encoding="utf-8"))
    for key in ("net_invoice_eur", "off_invoice_eur", "contribution_eur"):
        summed = sum(c[key] for c in customers)
        assert abs(summed - total[key]) <= 0.005 * len(customers)
