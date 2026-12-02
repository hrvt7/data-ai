"""The figures Claude may use, formatted exactly as the report prints them.

Each fact is a short label and a formatted value. The text Claude writes may contain a
number only if it occurs in these values (:mod:`cri.ai.check`); names of customers and
products are listed separately, because they can contain digits ("750g").
"""

from __future__ import annotations

from decimal import Decimal

from cri.report.premium.content import PremiumData
from cri.report.texts import texts

__all__ = ["PAGE_KEYS", "report_facts"]

#: Report pages Claude writes a title and a note for.
PAGE_KEYS: tuple[str, ...] = (
    "exec", "waterfall", "customers", "band", "promo", "pass", "pvm", "plan", "focus",
)  # fmt: skip


def report_facts(data: PremiumData, lang: str) -> dict:
    """Facts of the report in ``lang``: ``{"pages": [...], "names": [...], "facts": {...}}``."""
    t = texts(lang)
    r, o = data.report, data.opportunity
    facts: dict[str, dict[str, str]] = {}

    def money(v: Decimal) -> str:
        return t.money(v)

    tot = r.totals
    facts["period"] = {
        "period": t.period(r.data.first_month, r.data.last_month),
        "months": str(o.months),
        "invoice_lines": t.integer(r.data.invoice_lines),
        "customers": t.integer(r.data.customer_count),
        "skus": t.integer(r.data.sku_count),
    }
    facts["waterfall"] = {
        s.measure: f"{money(s.amount_eur)} ({t.pct(s.share_of_list)} of list revenue)"
        for s in r.waterfall
    }
    facts["opportunity"] = {
        "total_per_year": f"{money(o.total_annual_eur)} = {t.money_m(o.total_annual_eur)}",
        "cautious_per_year": f"{money(o.low_annual_eur)} = {t.money_m(o.low_annual_eur)}",
        "realisation_assumed_in_cautious": t.pct(Decimal("0.5")),
        "share_of_annual_contribution": t.pct(o.share_of_contribution),
        **{f"lever_{k}_per_year": money(v) for k, v in o.by_lever.items()},
        **{
            f"{i.lever}:{data.customer_names.get(i.scope, i.scope)}": (
                f"{money(i.annual_eur)} per year"
                + (
                    f"; rate {t.pct(i.basis['rate'])} vs channel peers "
                    f"{t.pct(i.basis['benchmark_rate'])}"
                    if i.lever == "off_invoice_excess"
                    else ""
                )
            )
            for i in o.items
        },
    }
    facts["customers"] = {
        c.name: (
            f"net invoice {money(c.net_invoice_eur)}; contribution {money(c.contribution_eur)}; "
            f"margin {t.pct(c.contribution_margin)}; discount rate {t.pct(c.discount_rate)}; "
            f"off-invoice rate {t.pct(c.off_invoice_rate)}; channel {c.channel}"
        )
        for c in r.customers
    }
    facts["customers"]["average_margin"] = t.pct(
        tot["contribution_eur"] / tot["net_invoice_eur"] if tot["net_invoice_eur"] else None
    )
    if data.band:
        facts["price_band"] = {
            "sku": data.band_sku,
            **{
                b.customer_name: (
                    f"net-net {t._digits(b.net_net_per_unit, 2)} € per unit; "
                    f"list {t._digits(b.list_per_unit, 2)} € per unit; "
                    f"pays {t.pct(b.net_net_per_unit / b.list_per_unit)} of list"
                )
                for b in data.band
            },
        }
    if r.promotions:
        facts["promotions"] = {
            f"{p.mechanic} {t.pct(p.depth_pct)}": (
                f"depth {t.pct(p.depth_pct)}; {p.promo_count} promotions; "
                f"{p.paid_off_count} of {p.evaluable_count} paid off; median uplift "
                f"{t.factor(p.median_uplift)}; incremental contribution "
                f"{t.money(p.incremental_contribution_eur, signed=True)}; price investment "
                f"{money(p.investment_eur)}; fees {money(p.fee_eur)}"
            )
            for p in r.promotions
        }
        pt = r.promo_totals
        facts["promotions"]["all"] = (
            f"{t.integer(pt['paid_off_count'])} of {t.integer(pt['evaluable_count'])} paid off; "
            f"incremental contribution {t.money(pt['incremental_contribution_eur'], signed=True)}"
        )
    if r.pass_through:
        facts["pass_through"] = {
            f"{p.customer_name} {t.date(p.increase_date)}": (
                f"increase on {t.date(p.increase_date)}; "
                f"delay {p.delay_days if p.delay_days is not None else '–'} days; "
                f"leakage {money(p.leakage_eur)}"
            )
            for p in r.pass_through
        }
        facts["pass_through"]["total"] = money(r.pass_through_totals["leakage_eur"])
    if r.pvm is not None:
        v = r.pvm
        change_share = (
            t.pct(v.change_eur / v.base_revenue_eur, signed=True) if v.base_revenue_eur else "–"
        )
        facts["pvm"] = {
            "base": f"{t.period(*v.base)}: {money(v.base_revenue_eur)}",
            "current": f"{t.period(*v.current)}: {money(v.current_revenue_eur)}",
            "change": f"{t.money(v.change_eur, signed=True)} ({change_share})",
            **{k: t.money(val, signed=True) for k, val in v.components.items()},
            **{
                f"top {n}": (
                    f"{i.customer_name} · {i.sku_name}: {t.money(i.change_eur, signed=True)}"
                )
                for n, i in enumerate(v.top_items[:6], start=1)
            },
        }
    if data.focus is not None:
        f = data.focus
        facts["focus_customer"] = {
            "name": f.name,
            "margin": t.pct(f.margin),
            "off_invoice_rate": t.pct(f.off_invoice_rate),
            "channel_peers_rate": t.pct(f.benchmark_rate),
            "off_invoice": money(f.steps["off_invoice_eur"]),
            "contribution": money(f.steps["contribution_eur"]),
            "promotions": (
                f"{f.promo['paid_off_count']} of {f.promo['evaluable_count']} paid off"
                if f.promo
                else "–"
            ),
            "price_increase_delay_days": str(f.pass_delay_days or "–"),
        }
    names = sorted(
        {c.name for c in r.customers}
        | ({data.band_sku} if data.band_sku else set())
        | ({i.sku_name for i in r.pvm.top_items} if r.pvm else set())
    )
    pages = [p for p in PAGE_KEYS if p != "band" or data.band]
    if data.focus is None:
        pages.remove("focus")
    return {"lang": lang, "pages": pages, "names": names, "facts": facts}
