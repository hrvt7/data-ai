"""The committed frontend demo data equals what the engine exports today.

The web frontend shows these JSON files as synthetic demo data. If engine logic or
the simulator changes, this test fails until `uv run cri frontend-demo --out
frontend/src/data/demo` is re-run, so the UI never shows numbers the engine
would no longer produce.
"""

from __future__ import annotations

import base64
import json
import re
import zlib
from pathlib import Path

import pytest

from cri.frontend_demo import DEMO_FILES, DEMO_PDFS, DEMO_PREMIUM, export_demo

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


def pdf_streams(pdf: bytes) -> list[bytes]:
    """The PDF's content and font streams, decompressed.

    Compressed bytes depend on the zlib build and even the CPU (zlib-ng picks SIMD
    paths at run time), so the committed demo PDF is compared by what it draws, not by
    its compressed bytes. On one machine the bytes are identical (tests/report).
    """
    streams = []
    pattern = rb"/Filter \[ ([^\]]*)\] /Length (\d+)[^>]*>>\s*stream\r?\n"
    for m in re.finditer(pattern, pdf):
        data = pdf[m.end() : m.end() + int(m.group(2))]
        if b"/ASCII85Decode" in m.group(1):
            data = base64.a85decode(data.strip().removesuffix(b"~>"))
        streams.append(zlib.decompress(data))
    return streams


@pytest.mark.parametrize("name", DEMO_PDFS)
def test_committed_demo_reports_match_engine(exported: Path, name: str) -> None:
    """The demo PDFs the frontend serves draw exactly what a fresh report draws."""
    committed = pdf_streams((COMMITTED_PDFS / name).read_bytes())
    fresh = pdf_streams((exported / "pdf" / name).read_bytes())
    assert len(committed) > 10
    assert committed == fresh, (
        f"{name} elavult: futtasd: uv run cri frontend-demo --out frontend/src/data/demo"
    )


@pytest.mark.parametrize("name", DEMO_PREMIUM)
def test_committed_premium_demo_matches_engine(exported: Path, name: str) -> None:
    """The premium demo PDF was printed from exactly the HTML the engine gives today.

    Chrome's PDF bytes depend on the browser build, so the check is on the HTML it
    was printed from (its SHA-256 is committed next to the PDF).
    """
    digest = f"{name}.html.sha256"
    assert (COMMITTED_PDFS / digest).read_text() == (exported / "pdf" / digest).read_text(), (
        f"{name} elavult: futtasd: uv run cri frontend-demo --out frontend/src/data/demo"
    )
    assert (COMMITTED_PDFS / name).read_bytes().startswith(b"%PDF-")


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
