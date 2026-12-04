"""HTML of the Commercial Pulse (W19): the premium report's look, one month in focus.

Layout only; figures from :mod:`cri.report.pulse.content`. Pure function of its inputs.
"""

from __future__ import annotations

from decimal import Decimal

from cri.metrics.pvm import COMPONENTS
from cri.report.pdf import ReportMeta
from cri.report.premium.html import HERE as PREMIUM_DIR
from cri.report.premium.html import _coverage_block, _e, _font
from cri.report.pulse.content import PeriodTotals, PulseData, change
from cri.report.pulse.texts import PULSE
from cri.report.texts import texts

__all__ = ["pulse_html"]

INK, INK2, MUTED, LINE = "#1d2023", "#43484e", "#767b80", "#e3ded3"
ACC, ACC2, NEG = "#1d5a61", "#2f7a82", "#a43a2a"


class _P:
    def __init__(self, data: PulseData, meta: ReportMeta, lang: str) -> None:
        self.d, self.meta, self.t, self.s = data, meta, texts(lang), PULSE[lang]

    def __call__(self, key: str, **values: object) -> str:
        return self.s[key].format(**values) if values else self.s[key]

    def pp(self, v: Decimal | None) -> str:
        if v is None:
            return "–"
        text = self.t._digits(v * 100, 1)
        if v > 0:
            text = "+" + text
        return self("pp", value=text)

    def depth(self, v: Decimal) -> str:
        if v * 100 == (v * 100).to_integral_value():
            text = self.t._digits(v * 100, 0)
            return f"{text}\u00a0%" if self.t.lang == "de" else f"{text}%"
        return self.t.pct(v)

    def amount(self, v: Decimal, signed: bool = False) -> str:
        if abs(v) >= 100_000:
            text = self.t.money_m(v)
            return ("+" + text) if signed and v > 0 else text
        return self.t.money(v, signed=signed)


def _page(p: _P, n: int, total: int, eyebrow: str, title: str, body: str) -> str:
    status = (
        f'<i class="ok">{_e(PREMIUM_LABEL[p.t.lang]["approved"].format(name=p.meta.approved_by))}</i>'
        if p.meta.approved_by
        else f'<i class="draft">{_e(PREMIUM_LABEL[p.t.lang]["draft"])}</i>'
    )
    source = p("source", month=p.t.month(p.d.month))
    if p.meta.synthetic:
        source += PREMIUM_LABEL[p.t.lang]["source_synthetic"]
    return f"""
<section class="page">
  <header><span class="eb"><b>{n:02d}</b> · {_e(eyebrow)}</span>
  <span class="eb">{_e(p.meta.client_name)} · {_e(p("title"))} · {_e(p.t.month(p.d.month))}</span></header>
  <h2>{_e(title)}</h2>
  <div class="body">{body}</div>
  <footer><span>{_e(source)}</span><span>{status}</span><span>{n} / {total}</span></footer>
</section>"""


def _labels() -> dict[str, dict[str, str]]:
    from cri.report.premium.texts import PREMIUM

    keys = ("draft", "approved", "source_synthetic", "synthetic", "brand", "client", "date")
    return {lang: {k: PREMIUM[lang][k] for k in keys} for lang in PREMIUM}


PREMIUM_LABEL = _labels()


def _cover(p: _P) -> str:
    d = p.d
    pills = (
        f'<span class="pill ok">{_e(PREMIUM_LABEL[p.t.lang]["approved"].format(name=p.meta.approved_by))}</span>'
        if p.meta.approved_by
        else f'<span class="pill">{_e(PREMIUM_LABEL[p.t.lang]["draft"])}</span>'
    )
    if p.meta.synthetic:
        pills += f'<span class="pill ghost">{_e(PREMIUM_LABEL[p.t.lang]["synthetic"])}</span>'
    trend = d.trend
    peak = max((t.measures["net_invoice_eur"] for t in trend), default=Decimal(1)) or Decimal(1)
    bars = "".join(
        f'<rect x="{20 + i * 36}" y="{290 - float(t.measures["net_invoice_eur"] / peak) * 260:.1f}" width="22" '
        f'height="{float(t.measures["net_invoice_eur"] / peak) * 260:.1f}" fill="{"#c9705f" if t.month == d.month else "#2f7a82"}" '
        f'opacity="{0.95 if t.month == d.month else 0.55}"/>'
        for i, t in enumerate(trend)
    )
    compare = p("compare_last_year" if d.compare == "last_year" else "compare_previous")
    return f"""
<section class="page cover">
  <div class="cv-top">{pills}</div>
  <div class="cv-main">
    <p class="cv-eb">{_e(PREMIUM_LABEL[p.t.lang]["brand"])}</p>
    <h1>Commercial<br>Pulse</h1>
    <p class="cv-sub">{_e(p("subtitle"))}</p>
  </div>
  <div class="cv-meta">
    <div><span>{_e(p("month"))}</span><b>{_e(p.t.month(d.month))}</b></div>
    <div><span>{_e(PREMIUM_LABEL[p.t.lang]["client"])}</span><b>{_e(p.meta.client_name)}</b></div>
    <div><span>{_e(compare.split(":")[0])}</span><b>{_e(compare.split(":", 1)[1].strip())}</b></div>
    <div><span>{_e(PREMIUM_LABEL[p.t.lang]["date"])}</span><b>{_e(p.t.date(p.meta.report_date))}</b></div>
  </div>
  <svg class="cv-art" viewBox="0 0 500 300">{bars}</svg>
</section>"""


def _row(p: _P, label: str, now: str, prev: str, ly: str, delta: str, neg: bool) -> str:
    return (
        f"<tr><td>{_e(label)}</td><td class='r'>{now}</td><td class='r'>{prev}</td>"
        f"<td class='r'>{ly}</td><td class='r{' neg' if neg else ''}'><b>{delta}</b></td></tr>"
    )


def _month(p: _P) -> tuple[str, str]:
    d, t = p.d, p.t
    cur, prev, ly = d.current, d.previous, d.last_year
    base = ly if d.compare == "last_year" else prev

    def m(x: PeriodTotals | None, key: str) -> str:
        return t.money(x.measures[key]) if x else "–"

    rows = []
    for key in ("net_invoice_eur", "net_net_eur", "off_invoice_eur", "contribution_eur"):
        ch = change(cur.measures[key], base.measures[key] if base else None)
        bad = ch is not None and ((ch > 0) if key == "off_invoice_eur" else (ch < 0))
        rows.append(
            _row(
                p, p(f"m_{key}"), m(cur, key), m(prev, key), m(ly, key), t.pct(ch, signed=True), bad
            )
        )
    for key, attr in (("m_margin", "margin"), ("m_discount", "discount_rate")):
        now = getattr(cur, attr)
        old = getattr(base, attr) if base else None
        diff = None if now is None or old is None else now - old
        bad = diff is not None and ((diff < 0) if attr == "margin" else (diff > 0))
        rows.append(_row(p, p(key), t.pct(now), t.pct(getattr(prev, attr) if prev else None),
                         t.pct(getattr(ly, attr) if ly else None), p.pp(diff), bad))  # fmt: skip
    ch_units = change(Decimal(cur.units), Decimal(base.units) if base else None)
    rows.append(_row(p, p("m_units"), t.integer(cur.units), t.integer(prev.units) if prev else "–",
                     t.integer(ly.units) if ly else "–", t.pct(ch_units, signed=True),
                     ch_units is not None and ch_units < 0))  # fmt: skip
    head = (
        f"<tr><th>{_e(p('col_measure'))}</th><th class='r'>{_e(t.month(d.month))}</th>"
        f"<th class='r'>{_e(t.month(prev.month) if prev else '–')}</th>"
        f"<th class='r'>{_e(t.month(ly.month) if ly else '–')}</th><th class='r'>{_e(p('col_change'))}</th></tr>"
    )
    # trend: net invoice bars + margin line
    trend = d.trend
    width, height, top, bottom = 470, 250, 24, 40
    peak = max((x.measures["net_invoice_eur"] for x in trend), default=Decimal(1)) or Decimal(1)
    margins = [x.margin for x in trend if x.margin is not None]
    mlo = min([*margins, Decimal(0)])
    mhi = max([*margins, Decimal("0.01")])
    slot = width / max(len(trend), 1)
    g, pts = [], []
    for i, x in enumerate(trend):
        h = float(x.measures["net_invoice_eur"] / peak) * (height - top - bottom)
        xx = i * slot + slot * 0.2
        g.append(
            f'<rect x="{xx:.1f}" y="{height - bottom - h:.1f}" width="{slot * 0.6:.1f}" height="{h:.1f}" fill="{NEG if x.month == d.month else ACC2}" opacity="{0.9 if x.month == d.month else 0.45}"/>'
        )
        g.append(
            f'<text x="{xx + slot * 0.3:.1f}" y="{height - bottom + 14}" class="xs" text-anchor="middle">{_e(t.month(x.month).split()[0] if t.lang == "de" else t.month(x.month).split()[1])}</text>'
        )
        if x.margin is not None:
            my = top + float((mhi - x.margin) / ((mhi - mlo) or 1)) * (height - top - bottom) * 0.9
            pts.append((xx + slot * 0.3, my, x))
    if pts:
        g.append(
            '<polyline fill="none" stroke="#1d2023" stroke-width="1.6" points="'
            + " ".join(f"{a:.1f},{b:.1f}" for a, b, _ in pts)
            + '"/>'
        )
        for a, b, x in pts:
            g.append(
                f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{3.5 if x.month == d.month else 2.2}" fill="#1d2023"/>'
            )
        a, b, x = pts[-1]
        g.append(
            f'<text x="{a:.1f}" y="{b - 9:.1f}" class="vl" text-anchor="middle">{_e(t.pct(x.margin))}</text>'
        )
    body = f"""
<div class="pulse-grid">
  <table class="kpi-table"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>
  <div><p class="k">{_e(p("k_trend"))}</p><svg viewBox="0 0 {width} {height}" class="chart">{"".join(g)}</svg></div>
</div>"""  # fmt: skip
    base_ch = change(
        cur.measures["net_invoice_eur"], base.measures["net_invoice_eur"] if base else None
    )
    title = p(
        "t_month",
        month=t.month(d.month),
        change=t.pct(base_ch, signed=True),
        compare=p("c_last_year" if d.compare == "last_year" else "c_previous"),
        margin=t.pct(cur.margin),
    )
    return title, body


def _bridge(p: _P) -> tuple[str, str] | None:
    v, t = p.d.bridge, p.t
    if v is None:
        return None
    shown = [c for c in COMPONENTS if c in ("price", "volume", "mix") or v.components[c]]
    steps = [(f"{p('c_base')} · {t.month(v.base[0])}", v.base_revenue_eur, True)]
    steps += [(p(f"c_{c}"), v.components[c], False) for c in shown]
    steps.append((f"{p('c_current')} · {t.month(v.current[0])}", v.current_revenue_eur, True))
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
            y0, y1, col, text = y(b), base, ACC, p.amount(value)
        else:
            y0, y1 = sorted((y(a), y(b)))
            col, text = (ACC2 if value >= 0 else NEG), p.amount(value, signed=True)
        g.append(
            f'<rect x="{xx:.1f}" y="{y0:.1f}" width="{bw:.1f}" height="{max(y1 - y0, 1.5):.1f}" fill="{col}"/>'
        )
        g.append(
            f'<text x="{xx + bw / 2:.1f}" y="{y0 - 8:.1f}" class="vl{" neg" if not total and value < 0 else ""}" text-anchor="middle">{_e(text)}</text>'
        )
        g.append(f'<text x="{xx + bw / 2:.1f}" y="{base + 20}" class="xl" text-anchor="middle">{_e(label)}</text>')  # fmt: skip
    movers = "".join(
        f"<tr><td>{_e(p.d.customer_names[i_['customer_id']])} · {_e(p.d.sku_names[i_['sku_id']])}</td><td class='r{' neg' if i_['change_eur'] < 0 else ''}'>{_e(t.money(i_['change_eur'], signed=True))}</td></tr>"
        for i_ in _movers(v)
    )
    parts = {c: v.components[c] for c in COMPONENTS}
    driver = max(parts, key=lambda c: (abs(parts[c]), c))
    worst = min(parts, key=lambda c: (parts[c], c))
    if parts["price"] > 0 and parts[worst] < 0 and worst != "price":
        title = p("t_bridge_price", price=p.amount(parts["price"], signed=True),
                  driver=p(f"c_{worst}").lower() if t.lang == "hu" else p(f"c_{worst}"),
                  amount=p.amount(parts[worst], signed=True))  # fmt: skip
    else:
        title = p("t_bridge_up" if v.change_eur >= 0 else "t_bridge_down",
                  change=p.amount(v.change_eur, signed=True),
                  driver=p(f"c_{driver}").lower() if t.lang == "hu" else p(f"c_{driver}"),
                  amount=p.amount(parts[driver], signed=True))  # fmt: skip
    body = f"""
<div class="grid-chart">
  <svg viewBox="0 0 {width} {height}" class="chart">{"".join(g)}</svg>
  <aside class="callouts"><div><p class="k">{_e(p("k_movers"))}</p><table class="mini">{movers}</table></div></aside>
</div>"""
    return title, body


def _movers(v) -> list[dict]:
    items = v.items.assign(abs_change=v.items["change_eur"].map(abs))
    top = items.sort_values(["abs_change", *v.by], ascending=[False, *[True] * len(v.by)]).head(8)
    return top.to_dict("records")


def _customers(p: _P) -> tuple[str, str]:
    t = p.t
    watch = {c.customer_id for c in p.d.watch}
    rows = []
    for c in p.d.customers:
        net_ch = change(c.net_invoice_eur, c.compare_net_invoice_eur)
        rows.append(
            f"<tr class='{'hl' if c.customer_id in watch else ''}'><td>{_e(c.name)}</td>"
            f"<td class='r'>{t.money(c.net_invoice_eur)}</td>"
            f"<td class='r{' neg' if net_ch is not None and net_ch < 0 else ''}'>{t.pct(net_ch, signed=True)}</td>"
            f"<td class='r{' neg' if c.margin is not None and c.margin < 0 else ''}'>{t.pct(c.margin)}</td>"
            f"<td class='r{' neg' if c.margin_change is not None and c.margin_change < 0 else ''}'><b>{p.pp(c.margin_change)}</b></td></tr>"
        )
    head = (
        f"<tr><th>{_e(p('col_customer'))}</th><th class='r'>{_e(p('col_net'))}</th><th class='r'>{_e(p('col_net_change'))}</th>"
        f"<th class='r'>{_e(p('col_margin'))}</th><th class='r'>{_e(p('col_margin_change'))}</th></tr>"
    )
    title = p("t_customers_watch", n=len(p.d.watch)) if p.d.watch else p("t_customers_ok")
    return (
        title,
        f'<table class="kpi-table wide"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>',
    )


def _promo(p: _P) -> tuple[str, str]:
    pr, t = p.d.promo, p.t
    if pr is None:
        return p("t_promo_none"), ""
    kpis = [
        (p("k_promo_count"), t.integer(pr.count), False),
        (p("k_promo_paid"), f"{t.integer(pr.paid_off)} / {t.integer(pr.evaluable)}", False),
        (
            p("k_promo_incr"),
            t.money(pr.incremental_contribution_eur, signed=True),
            pr.incremental_contribution_eur < 0,
        ),
        (p("k_promo_inv"), t.money(pr.investment_eur), False),
        (p("k_promo_fee"), t.money(pr.fee_eur), False),
    ]
    kpi = "".join(
        f'<div><span>{_e(a)}</span><b class="{"neg" if n else ""}">{_e(b)}</b></div>'
        for a, b, n in kpis
    )
    rows = "".join(
        f"<tr><td>{_e(w['customer'])} · {_e(p.d.sku_names[w['sku_id']])}</td>"
        f"<td>{_e(p('mech_display') if w['mechanic'] == 'display' else p('mech_' + w['mechanic'], depth=p.depth(w['depth_pct'])))}</td>"
        f"<td class='r neg'>{_e(t.money(w['incremental_contribution_eur'], signed=True))}</td></tr>"
        for w in pr.worst
    )
    table = (
        f'<p class="k" style="margin-top:22px">{_e(p("k_worst"))}</p><table class="kpi-table wide"><thead><tr>'
        f"<th>{_e(p('col_promo'))}</th><th>{_e(p('col_mechanic'))}</th><th class='r'>{_e(p('col_incremental'))}</th>"
        f"</tr></thead><tbody>{rows}</tbody></table>"
        if rows
        else ""
    )
    title = p("t_promo", paid=t.integer(pr.paid_off), count=t.integer(pr.evaluable),
              incremental=t.money(pr.incremental_contribution_eur, signed=True))  # fmt: skip
    return (
        title,
        f'<div class="kpis" style="grid-template-columns:repeat(5,1fr)">{kpi}</div>{table}',
    )


def _watch(p: _P) -> tuple[str, str]:
    t = p.t
    items = []
    for c in p.d.watch:
        if c.margin is not None and c.margin < 0:
            items.append(p("w_negative", name=_e(c.name), margin=t.pct(c.margin)))
        else:
            items.append(
                p("w_margin", name=_e(c.name), margin=t.pct(c.margin), change=p.pp(c.margin_change))
            )
    for case in p.d.pass_through_open:
        items.append(
            p("w_pass", name=_e(case["customer"]), skus=case["sku_count"], days=case["days_open"])
        )
    if p.d.promo and p.d.promo.worst:
        losing = sum(1 for w in p.d.promo.worst if w["incremental_contribution_eur"] < 0)
        items.append(p("w_promo", count=t.integer(losing)))
    title = p("t_watch", n=len(items)) if items else p("t_watch_none")
    return title, '<ol class="watch">' + "".join(f"<li>{x}</li>" for x in items) + "</ol>"


def _method(p: _P) -> tuple[str, str]:
    m = p.meta
    coverage = _coverage_block(p.d.coverage, p.t.lang, p.d.customer_names)
    body = f"""<div class="cols3">
  <div><p class="k">{_e(p("m_calc"))}</p><p>{_e(p("m_calc_t"))}</p>{coverage}</div>
  <div><p class="k">{_e(p("m_compare"))}</p><p>{_e(p("m_compare_t"))}</p></div>
  <div><p class="k">{_e(p("m_trace"))}</p><p>{_e(p("m_trace_t", run_id=m.run_id or "–", code=m.code_version or "–"))}</p></div>
</div>"""
    return p("e_method"), body


PULSE_CSS = """
.pulse-grid{display:grid;grid-template-columns:1fr 470px;gap:44px;align-items:start}
table.kpi-table{width:100%;border-collapse:collapse;font-size:13.5px}
.kpi-table th{font-size:10.5px;letter-spacing:.07em;text-transform:uppercase;color:#767b80;font-weight:600;text-align:left;padding:0 10px 9px;border-bottom:1.5px solid #1d2023}
.kpi-table td{padding:10px;border-bottom:1px solid #e3ded3;color:#1d2023}
.kpi-table .r{text-align:right}
.kpi-table td.neg{color:#a43a2a}
.kpi-table tr.hl td:first-child{box-shadow:inset 3px 0 0 #a43a2a;font-weight:600}
table.mini{width:100%;font-size:12px;border-collapse:collapse}
.mini td{padding:5px 0;border-bottom:1px solid #e3ded3;color:#43484e}
.mini td.r{text-align:right;white-space:nowrap}
.mini td.neg{color:#a43a2a}
ol.watch{padding-left:26px;font-size:15px;line-height:1.55;color:#43484e;max-width:1000px}
ol.watch li{margin-bottom:14px;padding-left:6px}
ol.watch b{color:#1d2023}
"""


def pulse_html(data: PulseData, meta: ReportMeta, lang: str) -> str:
    """The Commercial Pulse of one month as a self-contained HTML document."""
    p = _P(data, meta, lang)
    builders = [("e_month", _month), ("e_bridge", _bridge), ("e_customers", _customers),
                ("e_promo", _promo), ("e_watch", _watch), ("e_method", _method)]  # fmt: skip
    built = [(e, b(p)) for e, b in builders]
    built = [(e, r) for e, r in built if r is not None]
    total = len(built) + 1
    pages = [_cover(p)] + [
        _page(p, n, total, p(e), title, body) for n, (e, (title, body)) in enumerate(built, start=2)
    ]
    css = (PREMIUM_DIR / "style.css").read_text("utf-8")
    css = css.replace("{news}", _font("Newsreader-VF.ttf")).replace(
        "{inst}", _font("InstrumentSans-VF.ttf")
    )
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        f"<title>{_e(p('title'))} – {_e(meta.client_name)} – {_e(data.month)}</title>"
        f"<style>{css}{PULSE_CSS}</style></head><body>{''.join(pages)}</body></html>"
    )
