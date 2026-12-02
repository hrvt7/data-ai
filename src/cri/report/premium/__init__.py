"""Premium Net Revenue Check (W17, ADR 0016): landscape PDF with action titles."""

from __future__ import annotations

import duckdb

from cri.report.pdf import ReportMeta
from cri.report.premium.content import PremiumData, build_premium
from cri.report.premium.html import premium_html
from cri.report.premium.render import BrowserMissingError, html_to_pdf
from cri.report.texts import texts

__all__ = [
    "BrowserMissingError",
    "PremiumData",
    "build_premium",
    "premium_html",
    "premium_report",
]


def premium_report(con: duckdb.DuckDBPyConnection, meta: ReportMeta, lang: str) -> bytes:
    """The premium report of a database with a loaded core layer, as PDF bytes."""
    texts(lang)  # checks the language before any work
    return html_to_pdf(premium_html(build_premium(con), meta, lang))
