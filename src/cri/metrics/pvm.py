"""Price–volume–mix (PVM) bridge between two periods (Phase 1, W11).

Explains the change in **net invoice revenue** (``net_invoice_eur``) from a base period
to a current period. An *item* is one customer × SKU by default (customer mix counts
as mix), or one SKU (``by=("sku_id",)``). Per item, units ``Q`` and net price per unit
``P = net_invoice_eur / units`` in each period. ``Q`` and ``P`` of the base are ``Q0``,
``P0``; of the current period ``Q1``, ``P1``; totals over continuing items ``Q0ᵀ``, ``Q1ᵀ``;
base share ``s0ᵢ = Q0ᵢ / Q0ᵀ``; average base price ``P̄0 = Σ Q0ᵢP0ᵢ / Q0ᵀ``.

    price       = Σ Q1ᵢ (P1ᵢ − P0ᵢ)                     continuing items
    volume      = (Q1ᵀ − Q0ᵀ) × P̄0                       continuing items
    mix         = Σ (Q1ᵢ − Q1ᵀ s0ᵢ) × P0ᵢ                continuing items
    new         = current revenue of items absent in the base
    lost        = − base revenue of items absent in the current period
    not_bridged = revenue change of items whose units are zero or negative in a period
                  (returns exceed sales): no unit price exists, so it is shown, not split

``price + volume + mix`` equals the revenue change of the continuing items exactly, so
all six components add up to the total change. An item is *continuing* when its units
are positive in both periods. Per item the same split holds:
``volumeᵢ = (Q1ᵀ − Q0ᵀ) s0ᵢ P0ᵢ`` and ``mixᵢ = (Q1ᵢ − Q1ᵀ s0ᵢ) P0ᵢ``, so the item rows add
up to the totals.

Money is computed with ``Decimal``. Rounding happens once, at the end: each component
is rounded half-up to cents, and the few cents of rounding difference against the
rounded total change go to the component with the largest absolute value, so the
reported components add up exactly to the reported total (CLAUDE.md 4.3).

The method is the usual RGM bridge; its choices (item grain, net invoice revenue,
separate new / lost / not-bridged buckets) are documented in ``docs/metrics.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext

import pandas as pd

__all__ = ["COMPONENTS", "PvmResult", "pvm"]

CENT = Decimal("0.01")
COMPONENTS: tuple[str, ...] = ("price", "volume", "mix", "new", "lost", "not_bridged")


@dataclass(frozen=True)
class PvmResult:
    """A PVM bridge: rounded components and the per-item detail (exact Decimals)."""

    base: tuple[str, str]
    current: tuple[str, str]
    by: tuple[str, ...]
    base_revenue_eur: Decimal
    current_revenue_eur: Decimal
    change_eur: Decimal
    components: dict[str, Decimal]
    items: pd.DataFrame


def _months(frame: pd.DataFrame, period: tuple[str, str]) -> pd.DataFrame:
    first, last = period
    if first > last:
        raise ValueError(f"Hibás időszak: {first} későbbi, mint {last}.")
    return frame[(frame["month"] >= first) & (frame["month"] <= last)]


def _sum(frame: pd.DataFrame, by: tuple[str, ...]) -> dict[tuple, tuple[Decimal, Decimal]]:
    out: dict[tuple, tuple[Decimal, Decimal]] = {}
    for row in frame[[*by, "units", "net_invoice_eur"]].itertuples(index=False):
        key = tuple(row[: len(by)])
        units, net = out.get(key, (Decimal(0), Decimal(0)))
        out[key] = (units + Decimal(int(row[-2])), net + Decimal(row[-1]))
    return out


def _round_to_total(parts: dict[str, Decimal], total: Decimal) -> dict[str, Decimal]:
    rounded = {k: v.quantize(CENT, ROUND_HALF_UP) for k, v in parts.items()}
    residual = total - sum(rounded.values(), Decimal(0))
    if residual:
        largest = max(rounded, key=lambda k: (abs(parts[k]), k))
        rounded[largest] += residual
    return rounded


def pvm(
    waterfall: pd.DataFrame,
    base: tuple[str, str],
    current: tuple[str, str],
    by: tuple[str, ...] = ("customer_id", "sku_id"),
) -> PvmResult:
    """Bridge net invoice revenue from ``base`` to ``current`` (inclusive ``YYYY-MM`` ranges).

    ``waterfall`` is the output of :func:`cri.metrics.waterfall.price_waterfall`.
    Raises ``ValueError`` when a period has no sales, so an empty comparison is never
    reported as a zero change.
    """
    if base[1] >= current[0] and current[1] >= base[0]:
        raise ValueError("Az alap- és az összevetett időszak nem fedheti egymást.")
    before, after = _months(waterfall, base), _months(waterfall, current)
    for name, frame, period in (("Az alap", before, base), ("Az összevetett", after, current)):
        if frame.empty:
            raise ValueError(f"{name} időszakban ({period[0]}–{period[1]}) nincs értékesítés.")
    q0p0, q1p1 = _sum(before, by), _sum(after, by)

    with localcontext() as ctx:
        ctx.prec = 40
        continuing = sorted(
            k for k in q0p0.keys() & q1p1.keys() if q0p0[k][0] > 0 and q1p1[k][0] > 0
        )
        q0_total = sum((q0p0[k][0] for k in continuing), Decimal(0))
        q1_total = sum((q1p1[k][0] for k in continuing), Decimal(0))

        rows = []
        parts = dict.fromkeys(COMPONENTS, Decimal(0))
        for key in sorted(q0p0.keys() | q1p1.keys()):
            q0, r0 = q0p0.get(key, (Decimal(0), Decimal(0)))
            q1, r1 = q1p1.get(key, (Decimal(0), Decimal(0)))
            item = dict.fromkeys(COMPONENTS, Decimal(0))
            if key in continuing:
                p0, p1 = r0 / q0, r1 / q1
                s0 = q0 / q0_total
                item["price"] = q1 * (p1 - p0)
                item["volume"] = (q1_total - q0_total) * s0 * p0
                item["mix"] = (q1 - q1_total * s0) * p0
            elif key not in q1p1 and q0 > 0:
                item["lost"] = -r0
            elif key not in q0p0 and q1 > 0:
                item["new"] = r1
            else:  # zero or negative units in a period: no unit price to split by
                item["not_bridged"] = r1 - r0
            rows.append(dict(zip(by, key, strict=True)) | {
                "base_units": int(q0),
                "current_units": int(q1),
                "base_revenue_eur": r0,
                "current_revenue_eur": r1,
                "change_eur": r1 - r0,
                **{f"{name}_eur": item[name] for name in COMPONENTS},
            })  # fmt: skip
            for name in COMPONENTS:
                parts[name] += item[name]

    base_rev = sum((v[1] for v in q0p0.values()), Decimal(0))
    cur_rev = sum((v[1] for v in q1p1.values()), Decimal(0))
    change = (cur_rev - base_rev).quantize(CENT, ROUND_HALF_UP)
    return PvmResult(
        base=base,
        current=current,
        by=by,
        base_revenue_eur=base_rev.quantize(CENT, ROUND_HALF_UP),
        current_revenue_eur=cur_rev.quantize(CENT, ROUND_HALF_UP),
        change_eur=change,
        components=_round_to_total(parts, change),
        items=pd.DataFrame(rows),
    )
