"""Print the premium HTML to PDF with a headless Chromium (ADR 0016).

Tries Playwright's own Chromium first, then an installed Google Chrome or Microsoft
Edge, so a Mac or Windows machine with Chrome needs no extra download.
"""

from __future__ import annotations

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

__all__ = ["BrowserMissingError", "html_to_pdf"]

#: Browsers tried in order: Playwright's Chromium, Google Chrome, Microsoft Edge.
CHANNELS: tuple[str | None, ...] = (None, "chrome", "msedge")


class BrowserMissingError(RuntimeError):
    """No usable Chromium-based browser was found."""


def html_to_pdf(html: str) -> bytes:
    """Render ``html`` (16:9 pages of 1280 × 720 px) to PDF bytes."""
    with sync_playwright() as p:
        browser = None
        for channel in CHANNELS:
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except PlaywrightError:
                continue
        if browser is None:
            raise BrowserMissingError(
                "Nincs használható böngésző a PDF-hez. Telepíts Google Chrome-ot, vagy "
                "futtasd: uv run playwright install chromium"
            )
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            page.evaluate("document.fonts.ready")
            return page.pdf(width="1280px", height="720px", print_background=True)
        finally:
            browser.close()
