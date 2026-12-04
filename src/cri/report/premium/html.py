"""HTML of the premium Net Revenue Check (W17, ADR 0016): 16:9 pages, SVG charts.

Layout only. Figures come from :class:`cri.report.premium.content.PremiumData`, number
formats from :mod:`cri.report.texts`, strings from :mod:`cri.report.premium.texts`.
The output is a pure function of its inputs (no clock, no randomness).
"""

from __future__ import annotations

import base64
import html as _html
from decimal import Decimal
from pathlib import Path

from cri.metrics.pvm import COMPONENTS
from cri.report.coverage import COVERAGE_TEXTS, cover_note, coverage_paragraphs
from cri.report.pdf import ReportMeta
from cri.report.premium.content import PremiumData
from cri.report.premium.texts import PREMIUM
from cri.report.texts import texts

__all__ = ["premium_html"]

HERE = Path(__file__).parent
INK, INK2, MUTED, LINE = "#1d2023", "#43484e", "#767b80", "#e3ded3"
ACC, ACC2, NEG, GREY = "#1d5a61", "#2f7a82", "#a43a2a", "#9aa3a8"


def _e(text: object) -> str:
    return _html.escape(str(text), quote=True)


class _Page:
    """Helpers shared by the page builders of one report."""

    def __init__(
        self, data: PremiumData, meta: ReportMeta, lang: str, ai: dict | None = None
    ) -> None:
        self.d, self.meta, self.t = data, meta, texts(lang)
        self.s = PREMIUM[lang]
        self.r = data.report
        self.ai = ai

    def ai_label(self) -> str:
        if not self.ai:
            return ""
        if self.ai.get("status") == "approved":
            return self("ai_approved", name=self.ai["approved_by"])
        return self("ai_draft")

    def __call__(self, key: str, **values: object) -> str:
        return self.s[key].format(**values) if values else self.s[key]

    def money(self, v: Decimal, signed: bool = False) -> str:
        return self.t.money(v, signed=signed)

    def mm(self, v: Decimal) -> str:
        return self.t.money_m(v)

    def amount(self, v: Decimal) -> str:
        """Millions for large amounts, whole euros below 100 000 €."""
        return self.t.money_m(v) if abs(v) >= 100_000 else self.t.money(v)

    def pct(self, v: Decimal | None, signed: bool = False) -> str:
        return self.t.pct(v, signed=signed)

    def depth(self, v: Decimal) -> str:
        """A promotion depth: ``30%`` when whole, else one decimal (``33,3%``)."""
        whole = v * 100 == (v * 100).to_integral_value()
        if not whole:
            return self.t.pct(v)
        text = self.t._digits(v * 100, 0)
        return f"{text}\u00a0%" if self.t.lang == "de" else f"{text}%"

    def unit(self, v: Decimal) -> str:
        return f"{self.t._digits(v, 2)}\u00a0€"


def _ai_box(p: _Page, text: str) -> str:
    return f'<div class="aibox-note"><p class="ai-k">{_e(p.ai_label())}</p><p>{_e(text)}</p></div>'


def _page(p: _Page, n: int, total: int, eyebrow: str, title: str, body: str) -> str:
    source = p("source", period=p.t.period(p.r.data.first_month, p.r.data.last_month))
    if p.meta.synthetic:
        source += p("source_synthetic")
    return f"""
<section class="page">
  <header><span class="eb"><b>{n:02d}</b> · {_e(eyebrow)}</span>
  <span class="eb">{_e(p.meta.client_name)} · {_e(p("title"))}</span></header>
  <h2>{title}</h2>
  <div class="body">{body}</div>
  <footer><span>{_e(source)}</span><span>{_status(p)}{f' <i class="aimark">{_e(p.ai_label())}</i>' if p.ai else ""}</span><span>{n} / {total}</span></footer>
</section>"""


def _status(p: _Page) -> str:
    if p.meta.approved_by:
        return f'<i class="ok">{_e(p("approved", name=p.meta.approved_by))}</i>'
    return f'<i class="draft">{_e(p("draft"))}</i>'


# ------------------------------------------------------------------ cover


def _cover(p: _Page) -> str:
    r = p.r
    steps = r.waterfall
    lst = steps[0].amount_eur
    art, level = [], Decimal(0)
    for i, s in enumerate(steps):
        h = float(s.amount_eur / lst) * 280 if lst else 0
        if s.kind == "total":
            top = 20 + float((lst - s.amount_eur) / lst) * 280 if lst else 20
            col, op = "#2f7a82", max(0.85 - i * 0.06, 0.3)
            level = s.amount_eur
        else:
            top = 20 + float((lst - level) / lst) * 280 if lst else 20
            col, op = "#c9705f", 0.9
            level -= s.amount_eur
        if s.amount_eur < 0:
            top, h = top + h, -h
        art.append(
            f'<rect x="{30 + i * 54}" y="{top:.1f}" width="32" height="{max(h, 1.5):.1f}" '
            f'fill="{col}" opacity="{op:.2f}"/>'
        )
    pills = (
        f'<span class="pill">{_e(p("draft"))}</span>'
        if not p.meta.approved_by
        else (f'<span class="pill ok">{_e(p("approved", name=p.meta.approved_by))}</span>')
    )
    if p.meta.synthetic:
        pills += f'<span class="pill ghost">{_e(p("synthetic"))}</span>'
    d = r.data
    lines = d.invoice_lines + d.credit_note_lines
    note = cover_note(p.d.coverage, p.t.lang)
    basis = p(
        "basis_value",
        lines=p.t.integer(lines),
        customers=p.t.integer(d.customer_count),
        skus=p.t.integer(d.sku_count),
    ) + (f" · {note}" if note else "")
    return f"""
<section class="page cover">
  <div class="cv-top">{pills}</div>
  <div class="cv-main">
    <p class="cv-eb">{_e(p("brand"))}</p>
    <h1>Net Revenue<br>Check</h1>
    <p class="cv-sub">{_e(p("subtitle"))}</p>
  </div>
  <div class="cv-meta">
    <div><span>{_e(p("client"))}</span><b>{_e(p.meta.client_name)}</b></div>
    <div><span>{_e(p("period"))}</span><b>{_e(p.t.period(d.first_month, d.last_month))}</b></div>
    <div><span>{_e(p("basis"))}</span><b>{_e(basis)}</b></div>
    <div><span>{_e(p("date"))}</span><b>{_e(p.t.date(p.meta.report_date))}</b></div>
  </div>
  <svg class="cv-art" viewBox="0 0 520 310">{"".join(art)}</svg>
</section>"""


# ------------------------------------------------------------------ executive summary


def _lever_rows(p: _Page) -> list[tuple[str, str, str, Decimal, str]]:
    """(lever, customer name or "", label, annual €, detail) – off-invoice per customer,
    the other levers pooled."""
    o = p.d.opportunity
    rows = []
    for item in o.items:
        if item.lever == "off_invoice_excess":
            b = item.basis
            name = p.d.customer_names[item.scope]
            rows.append((
                item.lever, name,
                p("l_off_invoice_excess", name=name),
                item.annual_eur,
                p("l_off_invoice_excess_d", benchmark=p.pct(b["benchmark_rate"]), rate=p.pct(b["rate"])),
            ))  # fmt: skip
    promos = [i for i in o.items if i.lever == "loss_making_promotions"]
    if promos:
        rows.append((
            "loss_making_promotions", "", p("l_loss_making_promotions"),
            sum((i.annual_eur for i in promos), Decimal(0)),
            p("l_loss_making_promotions_d", count=p.t.integer(sum(i.basis["promo_count"] for i in promos)),
              groups=p.t.integer(len(promos))),
        ))  # fmt: skip
    passes = [i for i in o.items if i.lever == "late_pass_through"]
    if passes:
        rows.append((
            "late_pass_through", "", p("l_late_pass_through"),
            sum((i.annual_eur for i in passes), Decimal(0)),
            p("l_late_pass_through_d", customers=p.t.integer(len(passes))),
        ))  # fmt: skip
    return sorted(rows, key=lambda r: -r[3])


def _exec(p: _Page, method_page: int) -> tuple[str, str]:
    o = p.d.opportunity
    rows = _lever_rows(p)
    if not rows:
        return p("t_exec_none"), f'<p class="empty">{_e(p("plan_none"))}</p>'
    mx = max(r[3] for r in rows)
    levers = "".join(
        f"""<div class="lev"><div class="lev-t"><b>{_e(label)}</b><span>{_e(detail)}</span></div>
        <div class="lev-bar"><i style="width:{float(v / mx) * 100:.1f}%"></i></div>
        <div class="lev-v">{p.money(v.quantize(Decimal(1)))}</div></div>"""
        for _, _, label, v, detail in rows[:5]
    )
    r = p.r
    contribution = r.waterfall[-1].share_of_list
    facts = [f"<div><b>{p.pct(contribution)}</b><span>{_e(p('f_contribution'))}</span></div>"]
    if p.d.focus:
        neg = " neg" if p.d.focus.margin is not None and p.d.focus.margin < 0 else ""
        facts.append(
            f'<div><b class="{neg.strip()}">{p.pct(p.d.focus.margin)}</b>'
            f"<span>{_e(p('f_worst', name=p.d.focus.name))}</span></div>"
        )
    if r.promo_totals and r.promo_totals["evaluable_count"]:
        pt = r.promo_totals
        facts.append(
            f"<div><b>{p.t.integer(pt['paid_off_count'])} / {p.t.integer(pt['evaluable_count'])}</b>"
            f"<span>{_e(p('f_promos'))}</span></div>"
        )
    if r.pass_through_totals and r.pass_through_totals["leakage_eur"]:
        facts.append(
            f"<div><b>{p.amount(r.pass_through_totals['leakage_eur'])}</b>"
            f"<span>{_e(p('f_leakage'))}</span></div>"
        )
    body = f"""
<div class="grid2">
  <div class="hero">
    <p class="k">{_e(p("k_hero"))}</p>
    <p class="big">{p.mm(o.total_annual_eur)}</p>
    <p class="sub">{p("hero_low", low=p.mm(o.low_annual_eur))}</p>
    <div class="rule"></div>
    <p class="note">{p("hero_note", share=p.pct(o.share_of_contribution), page=method_page)}</p>
  </div>
  <div class="levers"><p class="k">{_e(p("k_levers"))}</p>{levers}</div>
</div>
<div class="facts" style="grid-template-columns:repeat({len(facts)},1fr)">{"".join(facts)}</div>"""
    title = p("t_exec", low=p.mm(o.low_annual_eur), total=p.mm(o.total_annual_eur),
              n=p.t.integer(len(rows)))  # fmt: skip
    return _e(title), body


# ------------------------------------------------------------------ waterfall


def _waterfall(p: _Page) -> tuple[str, str]:
    steps = p.r.waterfall
    lst = steps[0].amount_eur
    width, base, slot, bw = 760, 330, 82, 50
    levels = []
    level = Decimal(0)
    for s in steps:
        if s.kind == "total":
            levels.append((Decimal(0), s.amount_eur))
            level = s.amount_eur
        else:
            levels.append((level, level - s.amount_eur))
            level -= s.amount_eur
    lo = min(Decimal(0), *(v for pair in levels for v in pair))
    span = (lst - lo) or Decimal(1)

    def y(v: Decimal) -> float:
        return base - float((v - lo) / span) * 290

    svg = []
    for i, (s, (a, b)) in enumerate(zip(steps, levels, strict=True)):
        x = 20 + i * slot
        y0, y1 = sorted((y(a), y(b)))
        col = (INK if s.measure == "contribution_eur" else ACC) if s.kind == "total" else NEG
        svg.append(
            f'<rect x="{x}" y="{y0:.1f}" width="{bw}" height="{max(y1 - y0, 1.5):.1f}" fill="{col}" rx="1"/>'
        )
        label = p.mm(s.amount_eur) if s.kind == "total" else "−" + p.mm(s.amount_eur)
        svg.append(
            f'<text x="{x + bw / 2}" y="{y0 - 8:.1f}" class="vl" text-anchor="middle">{_e(label)}</text>'
        )
        svg.append(
            f'<text x="{x + bw / 2}" y="{base + 20}" class="xl" text-anchor="middle">{_e(p(f"w_{s.measure}"))}</text>'
        )
        svg.append(
            f'<text x="{x + bw / 2}" y="{base + 36}" class="xs" text-anchor="middle">{p.pct(s.share_of_list)}</text>'
        )
        if i < len(steps) - 1:
            ly = y(b)
            svg.append(
                f'<line x1="{x + bw}" x2="{x + slot}" y1="{ly:.1f}" y2="{ly:.1f}" stroke="{MUTED}" stroke-dasharray="2 3" stroke-width=".8"/>'
            )
    svg.append(f'<line x1="10" x2="{width - 10}" y1="{y(Decimal(0)):.1f}" y2="{y(Decimal(0)):.1f}" stroke="{INK}" stroke-width=".8"/>')  # fmt: skip
    tot = p.r.totals
    deductions = {
        "price_deviation_eur": tot["price_deviation_eur"],
        "on_invoice_discount_eur": tot["on_invoice_discount_eur"],
        "off_invoice_eur": tot["off_invoice_eur"],
    }
    largest = max(deductions, key=lambda k: (deductions[k], k))
    off_wins = tot["off_invoice_eur"] > tot["price_deviation_eur"] + tot["on_invoice_discount_eur"]
    if largest == "off_invoice_eur" and off_wins:
        largest_text = p(
            "largest_off",
            dev=p.mm(tot["price_deviation_eur"]),
            oid=p.mm(tot["on_invoice_discount_eur"]),
        )
    else:
        largest_text = p("largest_other", name=p(f"w_{largest}"))
    contribution = steps[-1].share_of_list
    title = p(
        "t_waterfall", x=p.t._digits(contribution * 100, 0) if contribution is not None else "–"
    )
    if off_wins:
        title += p("t_waterfall_after")
    body = f"""
<div class="grid-chart">
  <svg viewBox="0 0 {width} 400" class="chart">{"".join(svg)}</svg>
  <aside class="callouts">
    <div><p class="k">{_e(p("k_largest"))}</p><p class="cv">{p.mm(deductions[largest])}</p><p>{_e(largest_text)}</p></div>
    <div><p class="k">{_e(p("k_remains"))}</p><p class="cv">{p.pct(contribution)}</p><p>{_e(p("remains"))}</p></div>
  </aside>
</div>"""  # fmt: skip
    return _e(title), body


# ------------------------------------------------------------------ customers


def _customers(p: _Page) -> tuple[str, str]:
    cs = [c for c in p.r.customers if c.contribution_margin is not None]
    width, height, left, right, top, bottom = 720, 400, 70, 30, 20, 50
    xmax = max(c.net_invoice_eur for c in cs) * Decimal("1.1")
    tot = p.r.totals
    avg = tot["contribution_eur"] / tot["net_invoice_eur"] if tot["net_invoice_eur"] else Decimal(0)
    margins = [c.contribution_margin for c in cs] + [avg, Decimal(0)]
    ymin = (min(margins) - Decimal("0.05")).quantize(Decimal("0.1"), rounding="ROUND_FLOOR")
    ymax = (max(margins) + Decimal("0.05")).quantize(Decimal("0.1"), rounding="ROUND_CEILING")

    def x(v: Decimal) -> float:
        return left + float(v / xmax) * (width - left - right)

    def y(v: Decimal) -> float:
        return top + float((ymax - v) / (ymax - ymin)) * (height - top - bottom)

    g = []
    tick = ymin
    while tick <= ymax:
        zero = tick == 0
        g.append(f'<line x1="{left}" x2="{width - right}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" stroke="{INK if zero else LINE}" stroke-width="{1 if zero else .6}"/>'
                 f'<text x="{left - 8}" y="{y(tick) + 4:.1f}" class="xs" text-anchor="end">{p.pct(tick)}</text>')  # fmt: skip
        tick += Decimal("0.1")
    g.append(f'<line x1="{left}" x2="{width - right}" y1="{y(avg):.1f}" y2="{y(avg):.1f}" stroke="{INK2}" stroke-dasharray="4 4" stroke-width=".8"/>'
             f'<text x="{width - right}" y="{y(avg) - 6:.1f}" class="xs" text-anchor="end">{_e(p("avg", pct=p.pct(avg)))}</text>')  # fmt: skip
    placed: list[tuple[float, float, float, float]] = []
    for c in sorted(cs, key=lambda c: -c.net_invoice_eur):
        radius = 6 + float(c.off_invoice_rate or 0) * 90
        neg = c.contribution_margin < 0
        col = NEG if neg else ACC2
        cx, cy = x(c.net_invoice_eur), y(c.contribution_margin)
        g.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="{col}" fill-opacity="{0.85 if neg else 0.55}" stroke="{col}"/>'
        )
        tw = 7.2 * len(c.name)
        candidates = [
            (cx + radius + 5, cy + 4, "start"),
            (cx - radius - 5, cy + 4, "end"),
            (cx, cy - radius - 7, "middle"),
            (cx, cy + radius + 15, "middle"),
            (cx + radius + 5, cy + 18, "start"),
            (cx + radius + 5, cy - 12, "start"),
            (cx, cy - radius - 22, "middle"),
            (cx, cy + radius + 30, "middle"),
        ]
        for tx, ty, anchor in candidates:
            x0 = tx if anchor == "start" else tx - tw if anchor == "end" else tx - tw / 2
            box = (x0, ty - 11, x0 + tw, ty + 3)
            inside = left <= box[0] and box[2] <= width - right + 20
            clear = all(
                box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3] for b in placed
            )
            if inside and clear:
                break
        placed.append(box)
        g.append(
            f'<text x="{tx:.1f}" y="{ty:.1f}" class="bl{" neg" if neg else ""}" text-anchor="{anchor}">{_e(c.name)}</text>'
        )
    g.append(f'<text x="{width / 2}" y="{height - 8}" class="xs" text-anchor="middle">{_e(p("axis_net"))}</text>'
             f'<text transform="translate(16 {height / 2}) rotate(-90)" class="xs" text-anchor="middle">{_e(p("axis_margin"))}</text>')  # fmt: skip
    f = p.d.focus
    card = ""
    title = ""
    if f is not None:
        bench = (
            p("focus_bench", benchmark=p.pct(f.benchmark_rate))
            if f.benchmark_rate is not None
            else ""
        )
        neg = f.margin is not None and f.margin < 0
        card = f"""<div><p class="k">{_e(f.name)}</p><p class="cv{" neg" if neg else ""}">{p.pct(f.margin)}</p>
        <p>{_e(p("focus_card", contribution=p.money(f.steps["contribution_eur"]), discount=p.pct(f.discount_rate), rate=p.pct(f.off_invoice_rate), bench=bench))}</p></div>"""  # fmt: skip
        title = p(
            "t_customers_negative" if neg else "t_customers_low",
            name=f.name,
            margin=p.pct(f.margin),
        )
        if f.benchmark_rate is not None:
            title += p("t_customers_cause")
    body = f"""
<div class="grid-chart">
  <svg viewBox="0 0 {width} {height}" class="chart">{"".join(g)}</svg>
  <aside class="callouts">{card}<p class="legend">{_e(p("bubble_note"))}</p></aside>
</div>"""
    return _e(title), body


# ------------------------------------------------------------------ price band


def _band(p: _Page) -> tuple[str, str]:
    band = p.d.band
    width, height, left, right, top = 760, 380, 170, 40, 30
    values = [b.net_net_per_unit for b in band] + [b.list_per_unit for b in band]
    lo = (min(values) * Decimal("0.9")).quantize(Decimal("0.5"), rounding="ROUND_FLOOR")
    hi = (max(values) * Decimal("1.04")).quantize(Decimal("0.5"), rounding="ROUND_CEILING")

    def x(v: Decimal) -> float:
        return left + float((v - lo) / (hi - lo)) * (width - left - right)

    row_h = (height - top - 40) / len(band)
    low = band[-1]
    g = []
    tick = lo
    step = Decimal("0.5") if hi - lo <= 4 else Decimal(1)
    while tick <= hi:
        g.append(f'<line x1="{x(tick):.1f}" x2="{x(tick):.1f}" y1="{top - 10}" y2="{height - 40}" stroke="{LINE}"/>'
                 f'<text x="{x(tick):.1f}" y="{height - 22}" class="xs" text-anchor="middle">{_e(p.unit(tick))}</text>')  # fmt: skip
        tick += step
    for i, b in enumerate(band):
        yy = top + i * row_h + row_h / 2
        neg = b is low
        col = NEG if neg else ACC
        g.append(
            f'<text x="{left - 14}" y="{yy + 4:.1f}" class="bl{" neg" if neg else ""}" text-anchor="end">{_e(b.customer_name)}</text>'
        )
        g.append(
            f'<line x1="{x(b.net_net_per_unit):.1f}" x2="{x(b.list_per_unit):.1f}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{NEG if neg else ACC2}" stroke-width="5" stroke-opacity=".22"/>'
        )
        g.append(
            f'<line x1="{x(b.list_per_unit):.1f}" x2="{x(b.list_per_unit):.1f}" y1="{yy - 9:.1f}" y2="{yy + 9:.1f}" stroke="{INK2}" stroke-width="1.4"/>'
        )
        g.append(f'<circle cx="{x(b.net_net_per_unit):.1f}" cy="{yy:.1f}" r="7" fill="{col}"/>')
        g.append(f'<text x="{x(b.net_net_per_unit) - 14:.1f}" y="{yy + 4:.1f}" class="vl{" neg" if neg else ""}" text-anchor="end">{_e(p.unit(b.net_net_per_unit))}</text>')  # fmt: skip
    others = [b.net_net_per_unit for b in band if b is not low]
    title = p("t_band", sku=p.d.band_sku, name=low.customer_name, low=p.unit(low.net_net_per_unit),
              lo=p.unit(min(others)), hi=p.unit(max(others)))  # fmt: skip
    share = low.net_net_per_unit / low.list_per_unit if low.list_per_unit else None
    body = f"""
<div class="grid-chart">
  <svg viewBox="0 0 {width} {height}" class="chart">{"".join(g)}</svg>
  <aside class="callouts">
    <div><p class="k">{_e(p("k_band"))}</p><p>{_e(p("band_note"))}</p></div>
    <div><p class="k">{_e(p("k_band_why"))}</p><p>{_e(p("band_why", name=low.customer_name, share=p.pct(share)))}</p></div>
  </aside>
</div>"""  # fmt: skip
    return _e(title), body


# ------------------------------------------------------------------ promotions


def _promo(p: _Page) -> tuple[str, str]:
    rows = [r for r in p.r.promotions if r.mechanic == "pct_off" and r.evaluable_count]
    if not rows:
        return _e(p("e_promo")), f'<p class="empty">{_e(p("promo_none"))}</p>'
    width, height, left, bottom, top = 760, 380, 60, 70, 40
    vals = [r.incremental_contribution_eur for r in rows]
    vmin = min([*vals, Decimal(0)]) * Decimal("1.15")
    vmax = max([*vals, Decimal(0)]) * Decimal("1.4")
    if vmax == vmin:
        vmax = vmin + 1

    def y(v: Decimal) -> float:
        return top + float((vmax - v) / (vmax - vmin)) * (height - top - bottom)

    slot = (width - left - 20) / len(rows)
    g = [
        f'<line x1="{left}" x2="{width - 10}" y1="{y(Decimal(0)):.1f}" y2="{y(Decimal(0)):.1f}" stroke="{INK}"/>'
    ]
    for i, r in enumerate(rows):
        xx, w, v = left + i * slot + slot * 0.25, slot * 0.5, r.incremental_contribution_eur
        y0, y1 = sorted((y(Decimal(0)), y(v)))
        g.append(
            f'<rect x="{xx:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{max(y1 - y0, 1.5):.1f}" fill="{ACC if v >= 0 else NEG}"/>'
        )
        g.append(
            f'<text x="{xx + w / 2:.1f}" y="{(y0 - 8 if v >= 0 else y1 + 16):.1f}" class="vl{"" if v >= 0 else " neg"}" text-anchor="middle">{_e(p.money(v, signed=True))}</text>'
        )
        g.append(
            f'<text x="{xx + w / 2:.1f}" y="{height - bottom + 24}" class="xl" text-anchor="middle">{_e(p("promo_label", depth=p.depth(r.depth_pct)))}</text>'
        )
        g.append(f'<text x="{xx + w / 2:.1f}" y="{height - bottom + 40}" class="xs" text-anchor="middle">{_e(p("promo_sub", paid=r.paid_off_count, count=r.evaluable_count, uplift=p.t.factor(r.median_uplift)))}</text>')  # fmt: skip
    cut = None
    for i, r in enumerate(rows):
        if all(x.paid_off_count == 0 for x in rows[i:]) and i > 0:
            cut = r.depth_pct
            break
    if cut is not None:
        title = p("t_promo_cut", depth=p.depth(cut))
    else:
        title = p("t_promo_some", paid=p.t.integer(sum(r.paid_off_count for r in rows)),
                  count=p.t.integer(sum(r.evaluable_count for r in rows)))  # fmt: skip
    effect = p.d.opportunity.by_lever["loss_making_promotions"]
    body = f"""
<div class="grid-chart">
  <svg viewBox="0 0 {width} {height}" class="chart">{"".join(g)}</svg>
  <aside class="callouts">
    <div><p class="k">{_e(p("k_promo_curve"))}</p><p>{_e(p("promo_curve", first=p.t.factor(rows[0].median_uplift), last=p.t.factor(rows[-1].median_uplift)))}</p></div>
    <div><p class="k">{_e(p("k_promo_effect"))}</p><p class="cv">{p.amount(effect)}</p><p>{_e(p("promo_effect"))}</p></div>
  </aside>
</div>"""  # fmt: skip
    return _e(title), body


# ------------------------------------------------------------------ pass-through


def _pass(p: _Page) -> tuple[str, str]:
    rows = sorted(p.r.pass_through, key=lambda r: (-(r.delay_days or 0), r.customer_name))
    if not rows:
        return _e(p("e_pass")), f'<p class="empty">{_e(p("pass_none"))}</p>'
    totals = p.r.pass_through_totals
    width, height, left = 760, 360, 170
    longest = max((r.delay_days or 0) for r in rows) or 1
    row_h = (height - 40) / len(rows)
    g = []
    for i, r in enumerate(rows):
        yy = 10 + i * row_h
        w = (r.delay_days or 0) / (longest * 1.15) * (width - left - 170)
        late = r.leakage_eur > 0
        label = p("pass_days", n=r.delay_days if r.delay_days is not None else "–")
        if late:
            label += " · " + p.money(r.leakage_eur)
        g.append(
            f'<text x="{left - 14}" y="{yy + row_h / 2 + 4:.1f}" class="bl" text-anchor="end">{_e(r.customer_name)}</text>'
        )
        g.append(
            f'<rect x="{left}" y="{yy + row_h * 0.22:.1f}" width="{max(w, 2):.1f}" height="{row_h * 0.56:.1f}" fill="{NEG if late else "#c9d6d3"}"/>'
        )
        g.append(f'<text x="{left + max(w, 2) + 8:.1f}" y="{yy + row_h / 2 + 4:.1f}" class="vl">{_e(label)}</text>')  # fmt: skip
    if totals["affected_count"]:
        title = p("t_pass", n=p.t.integer(totals["customer_count"]), max=totals["max_delay_days"])
    else:
        title = p("t_pass_none")
    body = f"""
<div class="grid-chart">
  <svg viewBox="0 0 {width} {height}" class="chart">{"".join(g)}</svg>
  <aside class="callouts">
    <div><p class="k">{_e(p("k_pass_total"))}</p><p class="cv">{p.amount(totals["leakage_eur"])}</p><p>{_e(p("pass_total"))}</p></div>
    <div><p class="k">{_e(p("k_todo"))}</p><p>{_e(p("pass_todo"))}</p></div>
  </aside>
</div>"""  # fmt: skip
    return _e(title), body


# ------------------------------------------------------------------ PVM


def _pvm(p: _Page) -> tuple[str, str]:
    v = p.r.pvm
    if v is None:
        return _e(p("e_pvm")), f'<p class="empty">{_e(p("pvm_none"))}</p>'
    shown = [c for c in COMPONENTS if c in ("price", "volume", "mix") or v.components[c]]
    steps = [(p("c_base"), v.base_revenue_eur, True)]
    steps += [(p(f"c_{c}"), v.components[c], False) for c in shown]
    steps.append((p("c_current"), v.current_revenue_eur, True))
    levels, level = [], Decimal(0)
    for _, value, total in steps:
        if total:
            levels.append((None, value))
            level = value
        else:
            levels.append((level, level + value))
            level += value
    tops = [b for _, b in levels] + [a for a, _ in levels if a is not None]
    hi, lo = max(tops), min(tops)
    span = (hi - lo) or abs(hi) * Decimal("0.01") or Decimal(1)
    ymin, ymax = lo - span * Decimal("1.2"), hi + span * Decimal("0.2")
    width, height, base = 760, 380, 320
    slot = (width - 40) / len(steps)
    bw = min(64.0, slot * 0.55)

    def y(val: Decimal) -> float:
        return 30 + float((ymax - val) / (ymax - ymin)) * (base - 30)

    g = [
        f'<line x1="10" x2="{width - 10}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width=".8"/>'
    ]
    for i, ((label, value, total), (a, b)) in enumerate(zip(steps, levels, strict=True)):
        xx = 20 + i * slot + (slot - bw) / 2
        if total:
            y0, y1, col = y(b), base, ACC
            text = p.mm(value)
        else:
            y0, y1 = sorted((y(a), y(b)))
            col = ACC2 if value >= 0 else NEG
            text = ("+" if value > 0 else "") + p.mm(value)
        g.append(
            f'<rect x="{xx:.1f}" y="{y0:.1f}" width="{bw:.1f}" height="{max(y1 - y0, 1.5):.1f}" fill="{col}"/>'
        )
        g.append(
            f'<text x="{xx + bw / 2:.1f}" y="{y0 - 8:.1f}" class="vl{" neg" if not total and value < 0 else ""}" text-anchor="middle">{_e(text)}</text>'
        )
        g.append(
            f'<text x="{xx + bw / 2:.1f}" y="{base + 20}" class="xl" text-anchor="middle">{_e(label)}</text>'
        )
        if i < len(steps) - 1:
            g.append(f'<line x1="{xx + bw:.1f}" x2="{xx + slot:.1f}" y1="{y(b):.1f}" y2="{y(b):.1f}" stroke="{MUTED}" stroke-dasharray="2 3" stroke-width=".8"/>')  # fmt: skip
    neg_parts = {c: v.components[c] for c in ("price", "volume", "mix")}
    if v.change_eur < 0 and v.components["price"] >= 0:
        worst = min(("volume", "mix"), key=lambda c: (neg_parts[c], c))
        title = p("t_pvm_mix" if worst == "mix" else "t_pvm_volume")
    elif abs(v.components["price"]) >= max(abs(v.components["volume"]), abs(v.components["mix"])):
        title = p("t_pvm_price")
    else:
        title = p("t_pvm_generic", change=p.money(v.change_eur, signed=True),
                  share=p.pct(v.change_eur / v.base_revenue_eur if v.base_revenue_eur else None, signed=True))  # fmt: skip
    top = "".join(
        f"<tr><td>{_e(i.customer_name)} · {_e(i.sku_name)}</td>"
        f'<td class="r{" neg" if i.change_eur < 0 else ""}">{_e(p.money(i.change_eur, signed=True))}</td></tr>'
        for i in v.top_items[:6]
    )
    body = f"""
<div class="grid-chart">
  <svg viewBox="0 0 {width} {height}" class="chart">{"".join(g)}</svg>
  <aside class="callouts">
    <div><p class="k">{_e(p("k_pvm"))}</p><p class="cv{" neg" if v.change_eur < 0 else ""}">{_e(p.mm(v.change_eur))}</p>
    <p>{_e(p("pvm_comp", base=p.t.period(*v.base), current=p.t.period(*v.current)))}</p></div>
    <div><p class="k">{_e(p("k_pvm_top"))}</p><table class="mini">{top}</table></div>
  </aside>
</div>"""  # fmt: skip
    return _e(title), body


# ------------------------------------------------------------------ action plan


def _plan(p: _Page) -> tuple[str, str]:
    rows = _lever_rows(p)
    o = p.d.opportunity
    if not rows:
        return _e(p("t_plan", n=0)), f'<p class="empty">{_e(p("plan_none"))}</p>'
    body_rows = []
    for n, (lever, name, _, value, _) in enumerate(rows, start=1):
        action = p(f"a_{lever}", name=name) if name else p(f"a_{lever}")
        body_rows.append(
            f'<tr><td class="num-c">{n}</td><td><b>{_e(action)}</b></td>'
            f'<td class="r">{p.money(value.quantize(Decimal(1)))}</td>'
            f"<td>{_e(p(f'o_{lever}'))}</td><td>{_e(p(f'w_{lever}'))}</td></tr>"
        )
    body = f"""
<table class="plan">
<thead><tr><th></th><th>{_e(p("plan_action"))}</th><th class="r">{_e(p("plan_effect"))}</th><th>{_e(p("plan_owner"))}</th><th>{_e(p("plan_when"))}</th></tr></thead>
<tbody>{"".join(body_rows)}</tbody>
<tfoot><tr><td></td><td>{_e(p("plan_total", low=p.mm(o.low_annual_eur)))}</td><td class="r">{p.money(o.total_annual_eur.quantize(Decimal(1)))}</td><td colspan="2"></td></tr></tfoot>
</table>"""  # fmt: skip
    return _e(p("t_plan", n=p.t.integer(len(rows)))), body


# ------------------------------------------------------------------ focus customer


def _focus(p: _Page) -> tuple[str, str]:
    f = p.d.focus
    s = f.steps
    order = ["list_revenue_eur", "price_deviation_eur", "on_invoice_discount_eur",
             "off_invoice_eur", "cogs_eur", "contribution_eur"]  # fmt: skip
    lst = s["list_revenue_eur"] or Decimal(1)
    zero = 250

    def h(v: Decimal) -> float:
        return float(v / lst) * 200

    g, level = [], Decimal(0)
    for i, k in enumerate(order):
        xx, v = 20 + i * 84, s[k]
        if k == "list_revenue_eur":
            y0, y1, col = zero - h(v), zero, ACC
            level = v
        elif k == "contribution_eur":
            y0, y1 = sorted((zero, zero - h(v)))
            col = NEG if v < 0 else INK
        else:
            y0, y1 = zero - h(level), zero - h(level - v)
            col = GREY if k == "cogs_eur" else NEG
            level -= v
        g.append(
            f'<rect x="{xx}" y="{y0:.1f}" width="48" height="{max(y1 - y0, 1.5):.1f}" fill="{col}"/>'
        )
        label = p.amount(v) if k in ("list_revenue_eur", "contribution_eur") else "−" + p.amount(v)
        ly = y1 + 14 if k == "contribution_eur" and v < 0 else y0 - 6
        g.append(
            f'<text x="{xx + 24}" y="{ly:.1f}" class="vl" text-anchor="middle">{_e(label)}</text>'
        )
        g.append(f'<text x="{xx + 24}" y="{zero + (40 if k == "contribution_eur" and v < 0 else 18)}" class="xs" text-anchor="middle">{_e(p(f"s_{k}"))}</text>')  # fmt: skip
    g.append(f'<line x1="10" x2="520" y1="{zero}" y2="{zero}" stroke="{INK}" stroke-width=".8"/>')
    neg = f.margin is not None and f.margin < 0
    kpis = [
        (p("k_net"), p.mm(s["net_invoice_eur"]), False),
        (p("k_margin"), p.pct(f.margin), neg),
        (p("k_discount"), p.pct(f.discount_rate), False),
        (p("k_off"), p.pct(f.off_invoice_rate), f.benchmark_rate is not None),
    ]
    if f.pass_delay_days is not None:
        kpis.append((p("k_delay"), p("pass_days", n=f.pass_delay_days), False))
    bench = (
        p("focus_bench", benchmark=p.pct(f.benchmark_rate)) if f.benchmark_rate is not None else ""
    )
    points = [
        p(
            "p_off",
            amount=p.money(s["off_invoice_eur"]),
            rate=p.pct(f.off_invoice_rate),
            bench=bench,
        )
    ]
    if f.promo and f.promo["evaluable_count"]:
        points.append(p("p_promo", paid=f.promo["paid_off_count"], count=f.promo["evaluable_count"],
                        incremental=p.money(f.promo["incremental_contribution_eur"], signed=True)))  # fmt: skip
    if f.pass_delay_days is not None and f.pass_leakage_eur:
        points.append(p("p_pass", days=f.pass_delay_days, eur=p.money(f.pass_leakage_eur)))
    kpi_html = "".join(
        f'<div><span>{_e(a)}</span><b class="{"neg" if n else ""}">{_e(b)}</b></div>'
        for a, b, n in kpis
    )
    body = f"""
<div class="kpis" style="grid-template-columns:repeat({len(kpis)},1fr)">{kpi_html}</div>
<div class="grid-d">
  <div><p class="k">{_e(p("k_steps"))}</p><svg viewBox="0 0 530 300" class="chart">{"".join(g)}</svg></div>
  <div class="talk"><p class="k">{_e(p("k_points"))}</p><ol>{"".join(f"<li>{x}</li>" for x in points)}</ol></div>
</div>"""  # fmt: skip
    return _e(p("t_focus", name=f.name)), body


# ------------------------------------------------------------------ AI evaluation


def _evaluation(p: _Page) -> tuple[str, str]:
    items = "".join(
        f"""<div class="ev"><h3><span>{n}.</span> {_e(f["title"])}</h3>
        <p class="ev-k">{_e(p("k_finding"))}</p><p>{_e(f["finding"])}</p>
        <div class="ev-act"><p class="ev-k">{_e(p("k_action"))}</p><p>{_e(f["action"])}</p></div></div>"""
        for n, f in enumerate(p.ai["content"]["findings"], start=1)
    )
    numbers = p.ai.get("check", {}).get("numbers", 0)
    body = f"""<p class="ev-intro">{_e(p("ai_intro"))}</p><div class="evs">{items}</div>
<p class="ev-foot">{_e(p.ai_label())} · {_e(p("ai_check", n=numbers))}</p>"""
    return _e(p("t_ai")), body


# ------------------------------------------------------------------ method


def _coverage_block(cov: object, lang: str, names: dict[str, str]) -> str:
    """Methodology block on data coverage (ADR 0021); empty for an old database."""
    paragraphs = coverage_paragraphs(cov, lang, names)
    if not paragraphs:
        return ""
    title = f'<p class="k">{_e(COVERAGE_TEXTS[lang]["title"])}</p>'
    return title + "".join(f"<p>{_e(text)}</p>" for text in paragraphs)


def _method(p: _Page) -> tuple[str, str]:
    m = p.meta
    coverage = _coverage_block(p.d.coverage, p.t.lang, p.d.customer_names)
    body = f"""
<div class="cols3">
  <div><p class="k">{_e(p("m_calc"))}</p><p>{_e(p("m_calc_t"))}</p>
       <p class="k">{_e(p("m_currency"))}</p><p>{_e(p("m_currency_t"))}</p>{coverage}</div>
  <div><p class="k">{_e(p("m_opp"))}</p><p>{p("m_opp_off")}</p><p>{p("m_opp_promo")}</p><p>{p("m_opp_pass")}</p>
       <p>{_e(p("m_opp_year", months=p.d.opportunity.months))}</p></div>
  <div><p class="k">{_e(p("m_limits"))}</p><p>{_e(p("m_limits_t"))}</p>
       <p class="k">{_e(p("m_titles"))}</p><p>{_e(p("m_titles_ai", status=p.ai_label()) if p.ai else p("m_titles_t"))}</p>
       <p class="k">{_e(p("m_trace"))}</p><p>{_e(p("m_trace_t", run_id=m.run_id or "–", code=m.code_version or "–"))}</p></div>
</div>"""  # fmt: skip
    return _e(p("t_method")), body


def _font(name: str) -> str:
    """A bundled font as a data URI, so the HTML is self-contained."""
    data = base64.b64encode((HERE / "fonts" / name).read_bytes()).decode("ascii")
    return f"data:font/ttf;base64,{data}"


_KEYS = {
    "e_exec": "exec", "e_waterfall": "waterfall", "e_customers": "customers", "e_band": "band",
    "e_promo": "promo", "e_pass": "pass", "e_pvm": "pvm", "e_plan": "plan", "e_focus": "focus",
}  # fmt: skip


def premium_html(
    data: PremiumData, meta: ReportMeta, lang: str, interpretation: dict | None = None
) -> str:
    """The premium report as one self-contained HTML document (fonts embedded).

    ``interpretation`` is a stored AI interpretation (:mod:`cri.ai.store`): its titles
    replace the rule-based ones, its notes go under the titles, its findings get their
    own page; every AI text is marked as draft or approved.
    """
    p = _Page(data, meta, lang, interpretation)
    content = interpretation["content"] if interpretation else {}
    builders = [("e_exec", None)]
    if content.get("findings"):
        builders.append(("e_ai", _evaluation))
    builders += [("e_waterfall", _waterfall), ("e_customers", _customers)]
    if data.band:
        builders.append(("e_band", _band))
    builders += [("e_promo", _promo), ("e_pass", _pass), ("e_pvm", _pvm), ("e_plan", _plan)]
    if data.focus is not None:
        builders.append(("e_focus", _focus))
    builders.append(("e_method", _method))
    total = len(builders) + 1
    method_page = total
    pages = [_cover(p)]
    for n, (eyebrow, build) in enumerate(builders, start=2):
        title, body = _exec(p, method_page) if build is None else build(p)
        key = _KEYS.get(eyebrow)
        if key and content.get("titles", {}).get(key):
            title = _e(content["titles"][key])
        if key and content.get("notes", {}).get(key):
            body = _ai_box(p, content["notes"][key]) + body
        pages.append(_page(p, n, total, p(eyebrow), title, body))
    css = (HERE / "style.css").read_text("utf-8")
    css = css.replace("{news}", _font("Newsreader-VF.ttf"))
    css = css.replace("{inst}", _font("InstrumentSans-VF.ttf"))
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        f"<title>{_e(p('title'))} – {_e(meta.client_name)}</title><style>{css}</style></head>"
        f"<body>{''.join(pages)}</body></html>"
    )
