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


def premium_report(
    con: duckdb.DuckDBPyConnection,
    meta: ReportMeta,
    lang: str,
    interpretation: dict | None = None,
) -> bytes:
    """The premium report of a database with a loaded core layer, as PDF bytes.

    An AI ``interpretation`` is number-checked again against today's figures before it
    is printed; a text with an unknown number raises ``ValueError``.
    """
    texts(lang)  # checks the language before any work
    data = build_premium(con)
    if interpretation is not None:
        from cri.ai.check import check_content
        from cri.ai.facts import report_facts

        check = check_content(interpretation["content"], report_facts(data, lang))
        if not check.ok:
            raise ValueError(f"AI text with numbers not in the report: {check.problems}")
    return html_to_pdf(premium_html(data, meta, lang, interpretation))
