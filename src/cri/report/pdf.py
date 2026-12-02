"""Draw the Net Revenue Check report as a PDF with ReportLab (ADR 0014).

Layout only: every figure comes from :class:`cri.report.model.ReportData` and every
string and number format from :mod:`cri.report.texts`. The output is byte-for-byte
reproducible (``invariant`` mode, report date passed in).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from cri.metrics.pvm import COMPONENTS
from cri.report.model import ReportData, share
from cri.report.texts import Texts

__all__ = ["ReportMeta", "render_pdf"]

FONT_DIR = Path(__file__).parent / "fonts"
SANS, SANS_MED, SANS_BOLD, SERIF = "Plex", "Plex-Medium", "Plex-SemiBold", "PlexSerif-Medium"

INK = colors.HexColor("#1d2023")
INK_2 = colors.HexColor("#43484e")
MUTED = colors.HexColor("#767b80")
LINE = colors.HexColor("#e3ded3")
LINE_STRONG = colors.HexColor("#cfc8ba")
ACCENT = colors.HexColor("#1d5a61")
ACCENT_SOFT = colors.HexColor("#e2ebe9")
POSITIVE = colors.HexColor("#2f7a82")
NEGATIVE = colors.HexColor("#a43a2a")
NEGATIVE_SOFT = colors.HexColor("#f6e5e0")
PAPER = colors.HexColor("#faf8f3")

PAGE_W, PAGE_H = A4
MARGIN_X = 20 * mm
MARGIN_TOP = 26 * mm
MARGIN_BOTTOM = 20 * mm
WIDTH = PAGE_W - 2 * MARGIN_X


@dataclass(frozen=True)
class ReportMeta:
    """Who and what the report is for; nothing here is a computed figure."""

    client_name: str
    report_date: str
    dataset_label: str | None = None
    run_id: str | None = None
    code_version: str | None = None
    approved_by: str | None = None
    synthetic: bool = False


def _register_fonts() -> None:
    if SANS in pdfmetrics.getRegisteredFontNames():
        return
    for name, file in (
        (SANS, "IBMPlexSans-Regular.ttf"),
        (SANS_MED, "IBMPlexSans-Medium.ttf"),
        (SANS_BOLD, "IBMPlexSans-SemiBold.ttf"),
        (SERIF, "IBMPlexSerif-Medium.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file)))
    pdfmetrics.registerFontFamily(
        SANS, normal=SANS, bold=SANS_BOLD, italic=SANS, boldItalic=SANS_BOLD
    )


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("body", fontName=SANS, fontSize=9, leading=13.5, textColor=INK_2)
    return {
        "body": base,
        "small": ParagraphStyle("small", base, fontSize=7.5, leading=10.5, textColor=MUTED),
        "h1": ParagraphStyle(
            "h1", base, fontName=SERIF, fontSize=21, leading=26, textColor=INK, spaceAfter=4
        ),
        "h2": ParagraphStyle(
            "h2",
            base,
            fontName=SANS_BOLD,
            fontSize=10,
            leading=14,
            textColor=INK,
            spaceBefore=6,
            spaceAfter=4,
        ),
        "eyebrow": ParagraphStyle(
            "eyebrow", base, fontName=SANS_MED, fontSize=7.5, leading=10, textColor=ACCENT
        ),
        "finding": ParagraphStyle("finding", base, fontSize=9.5, leading=14.5, textColor=INK),
        "cell": ParagraphStyle("cell", base, fontSize=8, leading=10.5, textColor=INK),
    }


# --------------------------------------------------------------------------- charts


def _bridge_chart(
    t: Texts, steps: list[tuple[str, Decimal, bool]], height: float, zero_based: bool
) -> Drawing:
    """Floating-bar bridge. ``steps``: (label, value, is_total); deltas move the level."""
    levels: list[tuple[float, float]] = []
    level = 0.0
    for _, value, is_total in steps:
        v = float(value)
        if is_total:
            levels.append((0.0, v))
            level = v
        else:
            levels.append((level, level + v))
            level += v
    if zero_based:
        tops = [x for pair in levels for x in pair]
        y_min, y_max = min(0.0, *tops), max(tops)
    else:  # truncated axis: only the levels the bars reach, not zero
        tops = [b for (_, b) in levels] + [
            a for (a, _), s in zip(levels, steps, strict=True) if not s[2]
        ]
        hi, lo = max(tops), min(tops)
        span = (hi - lo) or abs(hi) * 0.01 or 1.0
        y_min, y_max = lo - span * 1.2, hi + span * 0.15
    label_h, value_h = 26.0, 12.0
    plot_h = height - label_h - value_h

    def y(v: float) -> float:
        return label_h + (v - y_min) / ((y_max - y_min) or 1.0) * plot_h

    drawing = Drawing(WIDTH, height)
    slot = WIDTH / len(steps)
    bar = min(34.0, slot * 0.62)
    drawing.add(Line(0, label_h, WIDTH, label_h, strokeColor=LINE_STRONG, strokeWidth=0.6))
    previous_end: float | None = None
    for i, ((label, value, is_total), (a, b)) in enumerate(zip(steps, levels, strict=True)):
        x = i * slot + (slot - bar) / 2
        if is_total:
            a = y_min if not zero_based else 0.0
            color = ACCENT
        else:
            color = POSITIVE if value >= 0 else NEGATIVE
        y0, y1 = sorted((y(a), y(b)))
        drawing.add(Rect(x, y0, bar, max(y1 - y0, 0.8), fillColor=color, strokeColor=None))
        if previous_end is not None:
            start = y(levels[i - 1][1])
            drawing.add(
                Line(
                    x - (slot - bar),
                    start,
                    x,
                    start,
                    strokeColor=MUTED,
                    strokeWidth=0.4,
                    strokeDashArray=[1.5, 1.5],
                )
            )
        previous_end = b
        text = t.money_m(value)
        if not is_total and value > 0:
            text = "+" + text
        drawing.add(
            String(
                x + bar / 2,
                y1 + 3.5,
                text,
                fontName=SANS_MED,
                fontSize=6.6,
                fillColor=INK,
                textAnchor="middle",
            )
        )
        for j, part in enumerate(_wrap(label, 15)[:2]):
            drawing.add(
                String(
                    x + bar / 2,
                    label_h - 10 - j * 8.5,
                    part,
                    fontName=SANS,
                    fontSize=6.8,
                    fillColor=INK_2,
                    textAnchor="middle",
                )
            )
    return drawing


def _wrap(text: str, width: int) -> list[str]:
    words, lines, line = text.split(), [], ""
    for word in words:
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return [*lines, line] if line else lines


def _margin_chart(
    t: Texts, rows: list[tuple[str, Decimal | None]], total: Decimal | None
) -> Drawing:
    """Horizontal bars of contribution margin per customer, total as a reference line."""
    rows = [(n, m) for n, m in rows if m is not None]
    row_h, name_w, top = 15.0, 120.0, 16.0
    height = top + row_h * len(rows) + 14
    drawing = Drawing(WIDTH, height)
    values = [float(m) for _, m in rows] + [0.0] + ([float(total)] if total is not None else [])
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.18 or 0.05
    lo, hi = min(lo - pad if lo < 0 else 0.0, 0.0), hi + pad
    plot_w = WIDTH - name_w - 8

    def x(v: float) -> float:
        return name_w + (v - lo) / ((hi - lo) or 1.0) * plot_w

    drawing.add(
        String(0, height - 9, t("margin_chart"), fontName=SANS_BOLD, fontSize=8, fillColor=INK)
    )
    for i, (name, margin) in enumerate(rows):
        yy = height - top - (i + 1) * row_h + 4
        v = float(margin)
        x0, x1 = sorted((x(0.0), x(v)))
        drawing.add(
            String(
                name_w - 6,
                yy + 1.5,
                _clip(name, 26),
                fontName=SANS,
                fontSize=7.4,
                fillColor=INK_2,
                textAnchor="end",
            )
        )
        drawing.add(
            Rect(
                x0,
                yy,
                max(x1 - x0, 0.8),
                8.5,
                strokeColor=None,
                fillColor=NEGATIVE if v < 0 else ACCENT,
            )
        )
        anchor_x = x1 + 3 if v >= 0 else x0 - 3
        drawing.add(
            String(
                anchor_x,
                yy + 1.5,
                t.pct(margin),
                fontName=SANS_MED,
                fontSize=7,
                fillColor=NEGATIVE if v < 0 else INK,
                textAnchor="start" if v >= 0 else "end",
            )
        )
    bottom = height - top - len(rows) * row_h
    drawing.add(
        Line(x(0.0), bottom, x(0.0), height - top + 2, strokeColor=LINE_STRONG, strokeWidth=0.6)
    )
    if total is not None:
        tx = x(float(total))
        drawing.add(
            Line(
                tx,
                bottom - 2,
                tx,
                height - top + 2,
                strokeColor=INK,
                strokeWidth=0.6,
                strokeDashArray=[2, 2],
            )
        )
        drawing.add(
            String(
                tx,
                bottom - 10,
                f"{t('total')} {t.pct(total)}",
                fontName=SANS_MED,
                fontSize=6.8,
                fillColor=INK,
                textAnchor="middle",
            )
        )
    return drawing


def _clip(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


# --------------------------------------------------------------------------- tables


def _table(
    rows: list[list[object]],
    widths: list[float],
    numeric_from: int = 1,
    total_row: bool = False,
    extra: list[tuple] | None = None,
) -> Table:
    """A report table: header row, hairline rules, numbers right-aligned."""
    table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    style = [
        ("FONT", (0, 0), (-1, 0), SANS_MED, 7.2),
        ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("FONT", (0, 1), (-1, -1), SANS, 8.2),
        ("TEXTCOLOR", (0, 1), (-1, -1), INK),
        ("ALIGN", (numeric_from, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, INK),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.6),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if total_row:
        style += [
            ("FONT", (0, -1), (-1, -1), SANS_BOLD, 8.2),
            ("LINEABOVE", (0, -1), (-1, -1), 0.7, INK),
            ("LINEBELOW", (0, -1), (-1, -1), 0, colors.white),
        ]
    table.setStyle(TableStyle(style + (extra or [])))
    return table


def _negative_cells(cells: list[tuple[int, int, Decimal | None]]) -> list[tuple]:
    return [
        ("TEXTCOLOR", (col, row), (col, row), NEGATIVE)
        for col, row, v in cells
        if v is not None and v < 0
    ]


# --------------------------------------------------------------------------- sections


class _Anchor(Flowable):
    """Zero-size flowable that records the page a section starts on (for the contents)."""

    def __init__(self, key: str, pages: dict[str, int]) -> None:
        super().__init__()
        self.key, self.pages = key, pages
        self.width = self.height = 0

    def draw(self) -> None:
        self.pages[self.key] = self.canv.getPageNumber()


def _section(key: str, t: Texts, st: dict, pages: dict[str, int], number: int) -> list:
    return [
        _Anchor(key, pages),
        Paragraph(f"{number:02d}", st["eyebrow"]),
        Paragraph(t(key), st["h1"]),
        Spacer(1, 4),
    ]


def _summary(r: ReportData, t: Texts, st: dict) -> list:
    tot = r.totals
    gap = tot["list_revenue_eur"] - tot["net_net_eur"]
    lst = tot["list_revenue_eur"]
    margin = (
        None if not tot["net_invoice_eur"] else tot["contribution_eur"] / tot["net_invoice_eur"]
    )
    tiles = [
        (t("kpi_list"), t.money_m(lst), t.period(r.data.first_month, r.data.last_month)),
        (t("kpi_gap"), t.money_m(gap), t("kpi_of_list", pct=t.pct(gap / lst if lst else None))),
        (
            t("kpi_netnet"),
            t.money_m(tot["net_net_eur"]),
            t("kpi_of_list", pct=t.pct(tot["net_net_eur"] / lst if lst else None)),
        ),
        (
            t("kpi_contribution"),
            t.money_m(tot["contribution_eur"]),
            t("kpi_margin", pct=t.pct(margin)),
        ),
    ]
    label = ParagraphStyle("kl", st["small"], textColor=INK_2, fontName=SANS_MED)
    big = ParagraphStyle("kb", st["body"], fontName=SERIF, fontSize=17, leading=21, textColor=INK)
    cells = [
        [
            Paragraph(a, label),
            Spacer(1, 3),
            Paragraph(b, big),
            Spacer(1, 2),
            Paragraph(c, st["small"]),
        ]
        for a, b, c in tiles
    ]
    tile_table = Table([cells], colWidths=[WIDTH / 4] * 4, hAlign="LEFT")
    tile_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEABOVE", (0, 0), (-1, 0), 1.4, ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    out: list = [tile_table, Spacer(1, 18), Paragraph(t("findings"), st["h2"]), Spacer(1, 2)]
    for i, finding in enumerate(r.findings, start=1):
        text = _finding_text(finding.key, finding.values, r, t)
        row = Table(
            [
                [
                    Paragraph(
                        f"{i}", ParagraphStyle("n", st["finding"], fontName=SERIF, textColor=ACCENT)
                    ),
                    Paragraph(text, st["finding"]),
                ]
            ],
            colWidths=[18, WIDTH - 18],
            hAlign="LEFT",
        )
        row.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.35, LINE),
                ]
            )
        )
        out.append(row)
    return out


def _finding_text(key: str, v: dict, r: ReportData, t: Texts) -> str:
    def b(text: str) -> str:
        return f"<b>{text}</b>"

    if key == "gap":
        return t(
            "f_gap",
            list=t.money(r.totals["list_revenue_eur"]),
            netnet=t.money(r.totals["net_net_eur"]),
            amount=b(t.money(v["amount"])),
            share=b(t.pct(v["share"])),
            off_invoice=t.money(v["off_invoice"]),
            off_invoice_share=t.pct(v["off_invoice_share"]),
        )
    if key in ("margin_low", "margin_negative"):
        return t(
            f"f_{key}",
            customer=b(v["customer"]),
            margin=b(t.pct(v["margin"])),
            total_margin=t.pct(v["total_margin"]),
            discount_rate=t.pct(v["discount_rate"]),
            contribution=t.money(v["contribution"]),
        )
    if key == "pass_through":
        text = t(
            "f_pass_through",
            customer_count=t.integer(v["customer_count"]),
            leakage=b(t.money(v["leakage_eur"])),
            max_delay=v["max_delay_days"] if v["max_delay_days"] is not None else "–",
        )
        if v["open_count"]:
            text += t("f_pass_through_open", open_count=t.integer(v["open_count"]))
        return text
    if key == "pass_through_none":
        return t("f_pass_through_none", increase_count=t.integer(v["increase_count"]))
    if key == "promotions":
        return t(
            "f_promotions",
            paid_off_count=b(t.integer(v["paid_off_count"])),
            evaluable_count=t.integer(v["evaluable_count"]),
            incremental=b(t.money(v["incremental_contribution_eur"], signed=True)),
            investment=t.money(v["investment_eur"]),
            fee=t.money(v["fee_eur"]),
        )
    if key == "pvm":
        return t(
            "f_pvm",
            preset=t(f"p_{v['preset']}"),
            change=b(t.money(v["change"], signed=True)),
            change_share=t.pct(v["change_share"], signed=True),
            driver=t(f"c_{v['driver']}") if t.lang == "de" else t(f"c_{v['driver']}").lower(),
            driver_amount=t.money(v["driver_amount"], signed=True),
        )
    raise ValueError(f"Unknown finding {key!r}")


def _waterfall(r: ReportData, t: Texts, st: dict) -> list:
    steps = [
        (
            t(f"short_{s.measure}"),
            s.amount_eur if s.kind == "total" else -s.amount_eur,
            s.kind == "total",
        )
        for s in r.waterfall
    ]
    rows: list[list[object]] = [[t("col_step"), t("col_amount"), t("col_of_list")]]
    extra = []
    for i, s in enumerate(r.waterfall, start=1):
        sign = MINUS_PREFIX if s.kind == "deduction" else ""
        rows.append([sign + t(s.measure), t.money(s.amount_eur), t.pct(s.share_of_list)])
        if s.kind == "total":
            extra.append(("FONT", (0, i), (-1, i), SANS_BOLD, 8.2))
        else:
            extra.append(("TEXTCOLOR", (0, i), (0, i), INK_2))
    return [
        Paragraph(t("waterfall_intro"), st["body"]),
        Spacer(1, 10),
        _bridge_chart(t, steps, 190, zero_based=True),
        Spacer(1, 14),
        _table(rows, [WIDTH * 0.56, WIDTH * 0.24, WIDTH * 0.20], extra=extra),
    ]


MINUS_PREFIX = "− "


def _customers(r: ReportData, t: Texts, st: dict) -> list:
    header = [
        t("col_customer"),
        t("col_channel"),
        t("col_net_invoice"),
        t("col_discount_rate"),
        t("col_off_invoice_rate"),
        t("col_contribution"),
        t("col_margin"),
    ]
    rows: list[list[object]] = [header]
    negatives = []
    for i, c in enumerate(r.customers, start=1):
        rows.append(
            [
                Paragraph(c.name, st["cell"]),
                t(f"ch_{c.channel}") if c.channel else "",
                t.money(c.net_invoice_eur),
                t.pct(c.discount_rate),
                t.pct(c.off_invoice_rate),
                t.money(c.contribution_eur),
                t.pct(c.contribution_margin),
            ]
        )
        negatives += [(5, i, c.contribution_eur), (6, i, c.contribution_margin)]
    tot = r.totals
    rows.append(
        [
            t("total"),
            "",
            t.money(tot["net_invoice_eur"]),
            t.pct(
                _ratio(
                    tot["price_deviation_eur"] + tot["on_invoice_discount_eur"],
                    tot["list_revenue_eur"],
                )
            ),
            t.pct(_ratio(tot["off_invoice_eur"], tot["net_invoice_eur"])),
            t.money(tot["contribution_eur"]),
            t.pct(_ratio(tot["contribution_eur"], tot["net_invoice_eur"])),
        ]
    )
    w = WIDTH
    table = _table(
        rows,
        [w * 0.25, w * 0.11, w * 0.15, w * 0.11, w * 0.12, w * 0.14, w * 0.12],
        numeric_from=2,
        total_row=True,
        extra=_negative_cells(negatives),
    )
    chart = _margin_chart(
        t,
        [(c.name, c.contribution_margin) for c in r.customers[:15]],
        _ratio(tot["contribution_eur"], tot["net_invoice_eur"]),
    )
    return [
        Paragraph(t("customers_intro"), st["body"]),
        Spacer(1, 10),
        table,
        Spacer(1, 18),
        KeepTogether([chart]),
    ]


def _ratio(a: Decimal, b: Decimal) -> Decimal | None:
    return share(a, b)


def _pvm(r: ReportData, t: Texts, st: dict) -> list:
    p = r.pvm
    if p is None:
        return [Paragraph(t("pvm_none"), st["body"])]
    base, current = t.period(*p.base), t.period(*p.current)
    shown = [c for c in COMPONENTS if c in ("price", "volume", "mix") or p.components[c]]
    steps = [(f"{t('c_base')} {_short_period(t, p.base)}", p.base_revenue_eur, True)]
    steps += [(t(f"c_{c}"), p.components[c], False) for c in shown]
    steps.append((f"{t('c_current')} {_short_period(t, p.current)}", p.current_revenue_eur, True))
    comp_rows: list[list[object]] = [[t("col_step"), t("col_amount"), t("col_of_base")]]
    comp_rows.append([f"{t('c_base')} · {base}", t.money(p.base_revenue_eur), ""])
    neg = []
    for i, c in enumerate(COMPONENTS, start=2):
        comp_rows.append(
            [
                t(f"c_{c}"),
                t.money(p.components[c], signed=True),
                t.pct(_ratio(p.components[c], p.base_revenue_eur), signed=True),
            ]
        )
        neg.append((1, i, p.components[c]))
        neg.append((2, i, p.components[c]))
    comp_rows.append(
        [
            f"{t('c_current')} · {current}",
            t.money(p.current_revenue_eur),
            t.pct(_ratio(p.change_eur, p.base_revenue_eur), signed=True),
        ]
    )
    neg.append((2, len(comp_rows) - 1, p.change_eur))
    comp_table = _table(
        comp_rows,
        [WIDTH * 0.56, WIDTH * 0.24, WIDTH * 0.20],
        total_row=True,
        extra=[*_negative_cells(neg), ("FONT", (0, 1), (-1, 1), SANS_BOLD, 8.2)],
    )
    top_rows: list[list[object]] = [
        [
            t("col_item"),
            t("col_change"),
            t("c_price"),
            t("c_volume"),
            t("c_mix"),
            t("col_other"),
        ]
    ]
    neg = []
    for i, item in enumerate(p.top_items, start=1):
        other = item.components["new"] + item.components["lost"] + item.components["not_bridged"]
        top_rows.append(
            [
                Paragraph(f"{item.customer_name} · {item.sku_name}", st["cell"]),
                t.money(item.change_eur, signed=True),
                t.money(item.components["price"], signed=True),
                t.money(item.components["volume"], signed=True),
                t.money(item.components["mix"], signed=True),
                t.money(other, signed=True) if other else "–",
            ]
        )
        for col, v in (
            (1, item.change_eur),
            (2, item.components["price"]),
            (3, item.components["volume"]),
            (4, item.components["mix"]),
            (5, other),
        ):
            neg.append((col, i, v))
    w = WIDTH
    top_table = _table(
        top_rows,
        [w * 0.38, w * 0.13, w * 0.12, w * 0.13, w * 0.12, w * 0.12],
        extra=_negative_cells(neg),
    )
    return [
        Paragraph(t("pvm_intro", base=base, current=current), st["body"]),
        Spacer(1, 10),
        _bridge_chart(t, steps, 175, zero_based=False),
        Spacer(1, 14),
        comp_table,
        Spacer(1, 16),
        CondPageBreak(120),
        Paragraph(t("pvm_top"), st["h2"]),
        top_table,
    ]


def _short_period(t: Texts, period: tuple[str, str]) -> str:
    return t.month(period[0]) if period[0] == period[1] else t.period(*period)


def _promotions(r: ReportData, t: Texts, st: dict) -> list:
    if not r.promotions:
        return [Paragraph(t("promo_none"), st["body"])]
    rows: list[list[object]] = [
        [
            t("col_mechanic"),
            t("col_count"),
            t("col_paid_off"),
            t("col_uplift"),
            t("col_investment"),
            t("col_fee"),
            t("col_incremental"),
        ]
    ]
    neg = []
    for i, p in enumerate(r.promotions, start=1):
        rows.append(
            [
                t(f"m_{p.mechanic}", depth=t.pct(p.depth_pct))
                if p.mechanic != "display"
                else t("m_display"),
                t.integer(p.promo_count),
                f"{t.integer(p.paid_off_count)} / {t.integer(p.evaluable_count)}",
                t.factor(p.median_uplift),
                t.money(p.investment_eur),
                t.money(p.fee_eur),
                t.money(p.incremental_contribution_eur, signed=True),
            ]
        )
        neg.append((6, i, p.incremental_contribution_eur))
    pt = r.promo_totals or {}
    rows.append(
        [
            t("total"),
            t.integer(pt["promo_count"]),
            f"{t.integer(pt['paid_off_count'])} / {t.integer(pt['evaluable_count'])}",
            "",
            t.money(pt["investment_eur"]),
            t.money(pt["fee_eur"]),
            t.money(pt["incremental_contribution_eur"], signed=True),
        ]
    )
    neg.append((6, len(rows) - 1, pt["incremental_contribution_eur"]))
    w = WIDTH
    table = _table(
        rows,
        [w * 0.25, w * 0.09, w * 0.12, w * 0.12, w * 0.14, w * 0.12, w * 0.16],
        total_row=True,
        extra=_negative_cells(neg),
    )
    return [
        Paragraph(t("promo_intro"), st["body"]),
        Spacer(1, 10),
        table,
        Spacer(1, 8),
        Paragraph(t("promo_limits"), st["small"]),
    ]


def _pass_through(r: ReportData, t: Texts, st: dict) -> list:
    if not r.pass_through:
        return [Paragraph(t("pass_none"), st["body"])]
    rows: list[list[object]] = [
        [
            t("col_customer"),
            t("col_increase"),
            t("col_skus"),
            t("col_late"),
            t("col_open"),
            t("col_delay"),
            t("col_leakage"),
        ]
    ]
    extra = []
    for i, p in enumerate(r.pass_through, start=1):
        rows.append(
            [
                Paragraph(p.customer_name, st["cell"]),
                t.date(p.increase_date),
                t.integer(p.sku_count),
                t.integer(p.late_sku_count) if p.late_sku_count else "–",
                t.integer(p.not_passed_through_count) if p.not_passed_through_count else "–",
                t("days", n=p.delay_days) if p.delay_days is not None else "–",
                t.money(p.leakage_eur) if p.leakage_eur else "–",
            ]
        )
        if p.leakage_eur or p.not_passed_through_count:
            extra.append(("TEXTCOLOR", (6, i), (6, i), NEGATIVE))
    pt = r.pass_through_totals or {}
    rows.append(
        [
            t("total"),
            "",
            "",
            "",
            t.integer(pt["open_count"]) if pt["open_count"] else "–",
            "",
            t.money(pt["leakage_eur"]),
        ]
    )
    w = WIDTH
    table = _table(
        rows,
        [w * 0.25, w * 0.15, w * 0.10, w * 0.11, w * 0.10, w * 0.13, w * 0.16],
        numeric_from=1,
        total_row=True,
        extra=extra,
    )
    return [
        Paragraph(t("pass_intro"), st["body"]),
        Spacer(1, 10),
        table,
        Spacer(1, 8),
        Paragraph(t("pass_open_note"), st["small"]),
    ]


def _method(r: ReportData, t: Texts, st: dict, meta: ReportMeta) -> list:
    d = r.data
    out = [
        Paragraph(t("m_scope"), st["h2"]),
        Paragraph(
            t(
                "m_scope_text",
                first=t.month(d.first_month),
                last=t.month(d.last_month),
                invoice_lines=t.integer(d.invoice_lines),
                credit_lines=t.integer(d.credit_note_lines),
                customers=t.integer(d.customer_count),
                skus=t.integer(d.sku_count),
            ),
            st["body"],
        ),
        Paragraph(t("m_currency"), st["h2"]),
        Paragraph(t("m_currency_text"), st["body"]),
        Spacer(1, 3),
    ]
    for currency, source, lines in d.currencies:
        out.append(
            Paragraph(
                "– "
                + t("m_currency_row", currency=currency, lines=t.integer(lines), source=source),
                st["body"],
            )
        )
    if d.unallocated_off_invoice_count:
        out += [
            Spacer(1, 4),
            Paragraph(
                t(
                    "m_unallocated",
                    count=d.unallocated_off_invoice_count,
                    amount=t.money(d.unallocated_off_invoice_eur),
                ),
                st["body"],
            ),
        ]
    none = t("m_trace_none")
    out += [
        Paragraph(t("m_rounding"), st["h2"]),
        Paragraph(t("m_rounding_text"), st["body"]),
        Paragraph(t("m_ai"), st["h2"]),
        Paragraph(t("m_ai_text"), st["body"]),
        Paragraph(t("m_trace"), st["h2"]),
        Paragraph(
            t("m_trace_text", run_id=meta.run_id or none, code_version=meta.code_version or none),
            st["body"],
        ),
    ]
    return out


# --------------------------------------------------------------------------- pages


SECTIONS = ("s_summary", "s_waterfall", "s_customers", "s_pvm", "s_promo", "s_pass", "s_method")


def _cover(canvas, t: Texts, r: ReportData, meta: ReportMeta, pages: dict[str, int]) -> None:
    canvas.saveState()
    canvas.setFillColor(PAPER)
    canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    canvas.setFillColor(ACCENT)
    canvas.rect(0, PAGE_H - 9 * mm, PAGE_W, 9 * mm, stroke=0, fill=1)
    x = MARGIN_X
    canvas.setFillColor(ACCENT)
    canvas.setFont(SANS_MED, 8)
    canvas.drawString(x, PAGE_H - 42 * mm, t("prepared_by").upper())
    canvas.setFillColor(INK)
    canvas.setFont(SERIF, 40)
    canvas.drawString(x, PAGE_H - 62 * mm, t("report_title"))
    canvas.setFont(SANS, 12)
    canvas.setFillColor(INK_2)
    canvas.drawString(x, PAGE_H - 72 * mm, t("report_subtitle"))
    canvas.setStrokeColor(INK)
    canvas.setLineWidth(0.8)
    canvas.line(x, PAGE_H - 84 * mm, PAGE_W - MARGIN_X, PAGE_H - 84 * mm)

    facts = [
        (t("client"), meta.client_name),
        (t("period"), t.period(r.data.first_month, r.data.last_month)),
        (t("dataset"), meta.dataset_label or "–"),
        (t("report_date"), t.date(meta.report_date)),
    ]
    y = PAGE_H - 96 * mm
    for label, value in facts:
        canvas.setFont(SANS_MED, 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(x, y, label.upper())
        canvas.setFont(SANS, 12)
        canvas.setFillColor(INK)
        canvas.drawString(x + 48 * mm, y - 1, _clip(value, 60))
        y -= 11 * mm
    canvas.setFont(SANS, 8)
    canvas.setFillColor(INK_2)
    canvas.drawString(x, y - 2 * mm, t("currency_line"))

    y = 78 * mm
    canvas.setFont(SANS_MED, 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(x, y, t("contents").upper())
    y -= 7 * mm
    for n, key in enumerate(SECTIONS, start=1):
        canvas.setFont(SANS, 9.5)
        canvas.setFillColor(INK)
        canvas.drawString(x, y, f"{n:02d}   {t(key)}")
        if key in pages:
            canvas.drawRightString(PAGE_W - MARGIN_X, y, str(pages[key]))
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.35)
        canvas.line(x, y - 2.6 * mm, PAGE_W - MARGIN_X, y - 2.6 * mm)
        y -= 6.6 * mm

    _status(canvas, t, meta, cover=True)
    canvas.restoreState()


def _status(canvas, t: Texts, meta: ReportMeta, cover: bool) -> None:
    if meta.approved_by:
        text, color = t("approved", name=meta.approved_by), ACCENT
    else:
        text, color = t("draft"), NEGATIVE
    if cover:
        canvas.setFillColor(NEGATIVE_SOFT if not meta.approved_by else ACCENT_SOFT)
        w = pdfmetrics.stringWidth(text, SANS_BOLD, 8) + 8 * mm
        canvas.roundRect(MARGIN_X, PAGE_H - 30 * mm, w, 7 * mm, 1.2 * mm, stroke=0, fill=1)
        canvas.setFillColor(color)
        canvas.setFont(SANS_BOLD, 8)
        canvas.drawString(MARGIN_X + 4 * mm, PAGE_H - 30 * mm + 2.4 * mm, text)
        if not meta.approved_by:
            canvas.setFont(SANS, 7.5)
            canvas.setFillColor(INK_2)
            canvas.drawString(MARGIN_X + w + 4 * mm, PAGE_H - 30 * mm + 2.5 * mm, t("draft_note"))
    else:
        canvas.setFont(SANS_BOLD, 7)
        canvas.setFillColor(color)
        canvas.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 14 * mm, text)


def _body_page(canvas, doc, t: Texts, meta: ReportMeta) -> None:
    canvas.saveState()
    canvas.setFont(SANS_MED, 7)
    canvas.setFillColor(INK)
    canvas.drawString(
        MARGIN_X, PAGE_H - 14 * mm, f"{t('report_title')}  ·  {_clip(meta.client_name, 50)}"
    )
    _status(canvas, t, meta, cover=False)
    canvas.setStrokeColor(LINE_STRONG)
    canvas.setLineWidth(0.5)
    canvas.line(MARGIN_X, PAGE_H - 16.5 * mm, PAGE_W - MARGIN_X, PAGE_H - 16.5 * mm)
    canvas.setFont(SANS, 7)
    canvas.setFillColor(MUTED)
    footer = t("prepared_by") + (f"  ·  {meta.run_id}" if meta.run_id else "")
    canvas.drawString(MARGIN_X, 11 * mm, footer)
    canvas.drawRightString(PAGE_W - MARGIN_X, 11 * mm, t("page", n=canvas.getPageNumber()))
    canvas.restoreState()


def _build(r: ReportData, meta: ReportMeta, t: Texts, pages: dict[str, int]) -> bytes:
    buffer = io.BytesIO()
    doc = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=f"{t('report_title')} – {meta.client_name}",
        author=t("prepared_by"),
        subject=t.period(r.data.first_month, r.data.last_month),
        creator="cri",
        invariant=1,
    )
    frame = Frame(
        MARGIN_X,
        MARGIN_BOTTOM,
        WIDTH,
        PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
        id="body",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates(
        [
            PageTemplate(
                id="cover", frames=[frame], onPage=lambda c, d: _cover(c, t, r, meta, pages)
            ),
            PageTemplate(id="body", frames=[frame], onPage=lambda c, d: _body_page(c, d, t, meta)),
        ]
    )
    st = _styles()
    story: list = [NextPageTemplate("body"), PageBreak()]
    builders = (
        lambda: _summary(r, t, st),
        lambda: _waterfall(r, t, st),
        lambda: _customers(r, t, st),
        lambda: _pvm(r, t, st),
        lambda: _promotions(r, t, st),
        lambda: _pass_through(r, t, st),
        lambda: _method(r, t, st, meta),
    )
    for n, (key, build) in enumerate(zip(SECTIONS, builders, strict=True), start=1):
        if n > 1:
            story.append(PageBreak())
        story += _section(key, t, st, pages, n)
        story += build()
    doc.build(story)
    return buffer.getvalue()


def render_pdf(report: ReportData, meta: ReportMeta, t: Texts) -> bytes:
    """The report as PDF bytes. Two passes: the contents on the cover need page numbers."""
    _register_fonts()
    pages: dict[str, int] = {}
    _build(report, meta, t, pages)
    return _build(report, meta, t, dict(pages))
