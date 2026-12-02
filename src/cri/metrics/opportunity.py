"""Opportunity sizing (Phase 1, W16, ADR 0015): how much contribution can be recovered?

Three levers, each from figures the engine already computes; nothing is estimated
from outside the data:

* **Off-invoice excess** – per customer: off-invoice terms above what the customer's
  channel peers pay, as a share of net invoice EUR::

      benchmark_rate = Σ off-invoice of the peers / Σ net invoice of the peers
      excess_eur     = off-invoice − benchmark_rate × net invoice     (only if > 0)

  Peers are the other customers of the same channel. A customer without a peer gets
  no estimate (listed in ``not_estimated``), never a guessed benchmark. Differences
  below ``MATERIALITY_RATE`` (one percentage point of net invoice) are not reported:
  with few peers, small gaps are noise, not leverage.
* **Loss-making promotion types** – per mechanic × depth: when the evaluable
  promotions of the group lose contribution in total, the loss (− Σ incremental
  contribution) is the opportunity of not running that type.
* **Late pass-through** – per customer: the leakage of late list price increases.

Every lever is measured over the data period and scaled to a year by
``12 / months in the data``. The *cautious* estimate assumes half is realised
(``REALIZATION_LOW``). The levers can overlap (a customer's promotions and its
off-invoice terms), so the total is an upper bound, not a forecast.

Money is ``Decimal``; rounding to cents once, at the end.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pandas as pd

from cri.metrics.leakage import late_pass_through
from cri.metrics.promo import promo_evaluation
from cri.metrics.waterfall import price_waterfall

__all__ = [
    "LEVERS",
    "MATERIALITY_RATE",
    "REALIZATION_LOW",
    "Opportunity",
    "OpportunitySummary",
    "opportunity_sizing",
]

CENT = Decimal("0.01")
RATIO = Decimal("0.0001")
#: Smallest gap to the channel benchmark (share of net invoice) that counts as excess.
MATERIALITY_RATE = Decimal("0.01")
#: Share of the opportunity assumed to be realised in the cautious estimate.
REALIZATION_LOW = Decimal("0.5")
LEVERS: tuple[str, ...] = ("off_invoice_excess", "loss_making_promotions", "late_pass_through")


@dataclass(frozen=True)
class Opportunity:
    """One sized opportunity: the lever, its scope and the figures it rests on."""

    lever: str
    scope: str
    period_eur: Decimal
    annual_eur: Decimal
    basis: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class OpportunitySummary:
    """All opportunities of a database, with totals per lever and overall."""

    months: int
    annual_factor: Decimal
    items: list[Opportunity]
    by_lever: dict[str, Decimal]
    total_annual_eur: Decimal
    low_annual_eur: Decimal
    contribution_annual_eur: Decimal
    share_of_contribution: Decimal | None
    not_estimated: list[dict[str, str]]


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def _off_invoice(
    waterfall: pd.DataFrame, channels: dict[str, str]
) -> tuple[list[tuple[str, Decimal, dict]], list[dict[str, str]]]:
    sums = waterfall.groupby("customer_id")[["net_invoice_eur", "off_invoice_eur"]].sum()
    found, skipped = [], []
    for customer, row in sums.iterrows():
        channel = channels[customer]
        same = pd.Series(
            [channels[c] == channel and c != customer for c in sums.index], index=sums.index
        )
        peers = sums[same & (sums["net_invoice_eur"] > 0)]
        if peers.empty:
            skipped.append(
                {"lever": "off_invoice_excess", "scope": customer, "reason": "no_channel_peer"}
            )
            continue
        peer_net = sum(peers["net_invoice_eur"], Decimal(0))
        peer_off = sum(peers["off_invoice_eur"], Decimal(0))
        benchmark = peer_off / peer_net
        excess = row["off_invoice_eur"] - benchmark * row["net_invoice_eur"]
        rate = row["off_invoice_eur"] / row["net_invoice_eur"] if row["net_invoice_eur"] else None
        if excess > 0 and rate is not None and rate - benchmark >= MATERIALITY_RATE:
            found.append(
                (
                    customer,
                    excess,
                    {
                        "channel": channel,
                        "peers": sorted(peers.index),
                        "off_invoice_eur": row["off_invoice_eur"],
                        "net_invoice_eur": row["net_invoice_eur"],
                        "rate": rate.quantize(RATIO, ROUND_HALF_UP),
                        "benchmark_rate": benchmark.quantize(RATIO, ROUND_HALF_UP),
                    },
                )
            )
    return found, skipped


def _promotions(evaluation: pd.DataFrame) -> list[tuple[str, Decimal, dict]]:
    if evaluation.empty:
        return []
    ok = evaluation[evaluation["evaluable"]]
    found = []
    for (mechanic, depth), group in ok.groupby(["mechanic", "depth_pct"], sort=True):
        total = sum(group["incremental_contribution_eur"], Decimal(0))
        if total < 0:
            found.append(
                (
                    f"{mechanic}:{Decimal(str(depth))}",
                    -total,
                    {
                        "mechanic": mechanic,
                        "depth_pct": Decimal(str(depth)),
                        "promo_count": len(group),
                        "paid_off_count": int(group["paid_off"].sum()),
                        "incremental_contribution_eur": total,
                    },
                )
            )
    return found


def _pass_through(findings: pd.DataFrame) -> list[tuple[str, Decimal, dict]]:
    if findings.empty:
        return []
    found = []
    for customer, group in findings.groupby("customer_id", sort=True):
        known = [v for v in group["leakage_eur"] if v is not None and not pd.isna(v)]
        total = sum(known, Decimal(0))
        if total > 0:
            found.append(
                (
                    customer,
                    total,
                    {
                        "late_sku_count": int((group["status"] == "late").sum()),
                        "max_delay_days": int(group["delay_days"].dropna().max()),
                    },
                )
            )
    return found


def opportunity_sizing(con: duckdb.DuckDBPyConnection) -> OpportunitySummary:
    """Size the three levers on a database with a loaded core layer.

    Raises ``ValueError`` when there are no invoice lines (nothing to size).
    """
    waterfall = price_waterfall(con)
    if waterfall.empty:
        raise ValueError("No invoice lines in the core layer: there is nothing to size.")
    months = len(set(waterfall["month"]))
    factor = Decimal(12) / Decimal(months)
    channels = dict(con.execute("SELECT customer_id, channel FROM core.dim_customer").fetchall())

    off, skipped = _off_invoice(waterfall, channels)
    raw = (
        [("off_invoice_excess", s, a, b) for s, a, b in off]
        + [("loss_making_promotions", s, a, b) for s, a, b in _promotions(promo_evaluation(con))]
        + [("late_pass_through", s, a, b) for s, a, b in _pass_through(late_pass_through(con))]
    )
    items = [
        Opportunity(lever, scope, _cents(amount), _cents(amount * factor), basis)
        for lever, scope, amount, basis in raw
    ]
    by_lever = {
        lever: sum((i.annual_eur for i in items if i.lever == lever), Decimal(0))
        for lever in LEVERS
    }
    total = sum(by_lever.values(), Decimal(0))
    contribution = _cents(sum(waterfall["contribution_eur"], Decimal(0)) * factor)
    return OpportunitySummary(
        months=months,
        annual_factor=factor,
        items=sorted(items, key=lambda i: (LEVERS.index(i.lever), -i.annual_eur, i.scope)),
        by_lever=by_lever,
        total_annual_eur=total,
        low_annual_eur=_cents(total * REALIZATION_LOW),
        contribution_annual_eur=contribution,
        share_of_contribution=(
            (total / contribution).quantize(RATIO, ROUND_HALF_UP) if contribution > 0 else None
        ),
        not_estimated=skipped,
    )
