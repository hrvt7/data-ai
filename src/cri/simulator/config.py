"""Alpenkorn Foods simulator configuration (T06).

Every parameter of the simulation lives here, together with the seed. The same
configuration always produces byte-identical output (CLAUDE.md 4.2): all randomness
comes from the single :class:`numpy.random.Generator` created by :meth:`rng`.

The catalogue and customer list are fixed inputs (invented, not real data). Only
quantities that vary from SKU to SKU (launch dates, price noise, price increase,
COGS ratio) and the CHF rate path are drawn at random.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import numpy as np

__all__ = [
    "CATEGORIES",
    "CATEGORY_DEMAND",
    "CUSTOMERS",
    "CUSTOMER_TERMS",
    "PROMO_PROFILES",
    "RETAIL_MARKUP",
    "TRADE_TERMS",
    "CategoryDemand",
    "CategorySpec",
    "CustomerSpec",
    "CustomerTerms",
    "PackSpec",
    "PromoProfile",
    "SegmentSpec",
    "SimulatorConfig",
    "TradeTerms",
]


@dataclass(frozen=True)
class PackSpec:
    """One pack format of a category: net weight, pack type and name suffix."""

    size_g: int
    pack_type: str
    label: str  # how the size appears in the SKU name, e.g. "500g" or "6x25g"


@dataclass(frozen=True)
class SegmentSpec:
    """One segment (recipe) of a category and its price tier."""

    segment: str
    name: str
    price_tier: str


@dataclass(frozen=True)
class CategorySpec:
    """A product category; every segment is sold in every pack format."""

    category: str
    name: str
    list_price_eur_per_kg: str  # reference list price of a 500 g core-tier pack, per kg
    segments: tuple[SegmentSpec, ...]
    packs: tuple[PackSpec, ...]


@dataclass(frozen=True)
class CustomerSpec:
    """A customer of Alpenkorn Foods. Retailer names are invented (Retailer A-E)."""

    customer_id: str
    customer_name: str
    retailer_group: str
    channel: str
    country: str
    invoice_currency: str


# 4 categories x 4 segments x 3 packs = 48 SKUs.
CATEGORIES: tuple[CategorySpec, ...] = (
    CategorySpec(
        "granola",
        "Granola",
        "7.00",
        (
            SegmentSpec("classic", "Classic", "core"),
            SegmentSpec("nut", "Nut", "core"),
            SegmentSpec("chocolate", "Chocolate", "core"),
            SegmentSpec("protein", "Protein", "premium"),
        ),
        (PackSpec(350, "bag", "350g"), PackSpec(500, "bag", "500g"), PackSpec(750, "bag", "750g")),
    ),
    CategorySpec(
        "muesli",
        "Muesli",
        "4.80",
        (
            SegmentSpec("classic", "Classic", "value"),
            SegmentSpec("fruit", "Fruit", "core"),
            SegmentSpec("crunchy", "Crunchy", "core"),
            SegmentSpec("organic", "Organic", "premium"),
        ),
        (PackSpec(500, "box", "500g"), PackSpec(750, "box", "750g"), PackSpec(1000, "bag", "1kg")),
    ),
    CategorySpec(
        "cereal_bar",
        "Oat Bar",
        "11.00",
        (
            SegmentSpec("oat", "Oat", "value"),
            SegmentSpec("nut", "Nut", "core"),
            SegmentSpec("fruit", "Fruit", "core"),
            SegmentSpec("protein", "Protein", "premium"),
        ),
        (
            PackSpec(40, "single", "40g"),
            PackSpec(150, "multipack", "6x25g"),
            PackSpec(300, "multipack", "12x25g"),
        ),
    ),
    CategorySpec(
        "porridge",
        "Porridge",
        "6.20",
        (
            SegmentSpec("plain", "Plain", "value"),
            SegmentSpec("fruit", "Fruit", "core"),
            SegmentSpec("chocolate", "Chocolate", "core"),
            SegmentSpec("protein", "Protein", "premium"),
        ),
        (
            PackSpec(65, "cup", "65g"),
            PackSpec(400, "multipack", "8x50g"),
            PackSpec(500, "box", "500g"),
        ),
    ),
)

CUSTOMERS: tuple[CustomerSpec, ...] = (
    CustomerSpec("C01", "Retailer A", "Retailer A", "grocery", "AT", "EUR"),
    CustomerSpec("C02", "Retailer B", "Retailer B", "grocery", "AT", "EUR"),
    CustomerSpec("C03", "Retailer C", "Retailer C", "discount", "AT", "EUR"),
    CustomerSpec("C04", "Retailer D", "Retailer D", "discount", "AT", "EUR"),
    CustomerSpec("C05", "Retailer E", "Retailer E", "drugstore", "AT", "EUR"),
    CustomerSpec("C06", "Wholesaler W", "Wholesaler W", "wholesale", "AT", "EUR"),
    CustomerSpec("C07", "Export Customer CH", "Export Customer CH", "export", "CH", "CHF"),
    CustomerSpec("C08", "Export Customer DE", "Export Customer DE", "export", "DE", "EUR"),
)


@dataclass(frozen=True)
class CustomerTerms:
    """Ordering pattern and commercial terms of one customer (T07).

    - ``size``: demand scale relative to the largest customer.
    - ``order_weekday``: 0 = Monday; a public holiday moves the order to the next day.
    - ``assortment_share``: probability that a SKU is listed at this customer.
    - ``price_discount_pct``: negotiated customer price = list price x (1 - this).
    - ``on_invoice_discount_pct``: discount printed on the invoice, on regular lines.
    - ``pass_through_delay_weeks``: a list price change takes effect this many weeks
      later for this customer; until then the previous list price is invoiced.
    """

    customer_id: str
    size: float
    order_weekday: int
    assortment_share: float
    price_discount_pct: str
    on_invoice_discount_pct: str
    pass_through_delay_weeks: int


CUSTOMER_TERMS: tuple[CustomerTerms, ...] = (
    CustomerTerms("C01", 1.00, 0, 0.95, "0.00", "0.030", 0),
    CustomerTerms("C02", 0.80, 1, 0.90, "0.00", "0.025", 4),
    CustomerTerms("C03", 0.90, 0, 0.55, "0.04", "0.000", 8),
    CustomerTerms("C04", 0.70, 2, 0.50, "0.03", "0.000", 6),
    CustomerTerms("C05", 0.35, 3, 0.45, "0.00", "0.020", 0),
    CustomerTerms("C06", 0.40, 1, 0.75, "0.05", "0.040", 2),
    CustomerTerms("C07", 0.25, 2, 0.30, "0.00", "0.000", 0),
    CustomerTerms("C08", 0.30, 3, 0.35, "0.02", "0.020", 3),
)


@dataclass(frozen=True)
class PromoProfile:
    """Promotion habits of a retailer (T08).

    ``mechanics`` lists (mechanic, depth, weight); one is drawn per promotion.
    """

    customer_id: str
    promos_per_sku_per_year: float
    mechanics: tuple[tuple[str, str, float], ...]


# Only retailers run promotions; wholesale and export customers do not.
PROMO_PROFILES: tuple[PromoProfile, ...] = (
    PromoProfile(
        "C01", 3.0, (("pct_off", "0.20", 0.6), ("pct_off", "0.25", 0.2), ("display", "0.00", 0.2))
    ),
    PromoProfile("C02", 2.5, (("pct_off", "0.20", 0.7), ("display", "0.00", 0.3))),
    PromoProfile("C03", 4.0, (("pct_off", "0.30", 0.6), ("pct_off", "0.35", 0.4))),
    PromoProfile("C04", 4.5, (("pct_off", "0.35", 0.7), ("pct_off", "0.40", 0.3))),
    PromoProfile("C05", 3.0, (("multibuy", "0.3333", 0.7), ("pct_off", "0.20", 0.3))),
)


@dataclass(frozen=True)
class TradeTerms:
    """Yearly off-invoice terms of a customer (T08), as a share of net invoice value,
    plus a listing fee for every SKU newly listed during the period."""

    customer_id: str
    annual_bonus_pct: str
    payment_discount_pct: str
    marketing_support_pct: str
    listing_fee: str  # in the customer's invoice currency


# Retailer D buys the brand with a very rich terms package and the deepest promotions:
# after COGS and terms it is the customer with negative contribution (a T08 truth).
TRADE_TERMS: tuple[TradeTerms, ...] = (
    TradeTerms("C01", "0.030", "0.020", "0.010", "2500.00"),
    TradeTerms("C02", "0.035", "0.020", "0.010", "2000.00"),
    TradeTerms("C03", "0.060", "0.030", "0.020", "3000.00"),
    TradeTerms("C04", "0.200", "0.030", "0.120", "4000.00"),
    TradeTerms("C05", "0.040", "0.020", "0.015", "1500.00"),
    TradeTerms("C06", "0.020", "0.020", "0.000", "0.00"),
    TradeTerms("C07", "0.000", "0.020", "0.000", "0.00"),
    TradeTerms("C08", "0.020", "0.020", "0.000", "0.00"),
)

# Retail margin on top of the retailer's purchase price, before 10 % Austrian food VAT.
RETAIL_MARKUP: dict[str, float] = {"grocery": 1.35, "discount": 1.25, "drugstore": 1.40}


@dataclass(frozen=True)
class CategoryDemand:
    """Weekly demand drivers of a category (T07)."""

    category: str
    base_units_per_week: float  # mean units per SKU and week at the largest customer
    season_amplitude: float  # 0.2 = +-20 % around the yearly mean
    season_peak_week: int  # ISO week of the seasonal peak
    case_size: int  # units per case; orders are whole cases


CATEGORY_DEMAND: tuple[CategoryDemand, ...] = (
    CategoryDemand("granola", 1200.0, 0.08, 2, 8),
    CategoryDemand("muesli", 1000.0, 0.12, 3, 6),
    CategoryDemand("cereal_bar", 1600.0, 0.10, 36, 12),
    CategoryDemand("porridge", 900.0, 0.35, 3, 6),
)


@dataclass(frozen=True)
class SimulatorConfig:
    """All parameters of one simulation run. Change a value, get a different world."""

    seed: int = 42
    company: str = "Alpenkorn Foods"
    brand: str = "Alpenkorn"
    # Simulation period: whole ISO weeks, Monday to Sunday.
    start_date: date = date(2024, 12, 2)
    weeks: int = 104
    # Products launched before the period start between these dates.
    first_launch: date = date(2019, 1, 7)
    # Some SKUs are launched during the period, some are delisted (1-based week numbers).
    late_launch_skus: int = 4
    late_launch_week: int = 30
    delisted_skus: int = 2
    delist_week: int = 80
    # List price: size factor = (size_g / 500) ** -elasticity, then random noise.
    size_price_elasticity: float = 0.15
    tier_multiplier: dict[str, float] = field(
        default_factory=lambda: {"value": 0.85, "core": 1.0, "premium": 1.30}
    )
    price_noise: float = 0.05  # list price varies +-5 % around the formula
    # General list price increase on the Monday of this week (1-based).
    price_increase_week: int = 60
    price_increase_min: float = 0.03
    price_increase_max: float = 0.08
    # COGS: share of the first list price, and a yearly cost change.
    cogs_ratio_min: float = 0.55
    cogs_ratio_max: float = 0.68
    cogs_change_date: date = date(2026, 1, 1)
    cogs_inflation_min: float = 0.02
    cogs_inflation_max: float = 0.06
    # Fixed monthly CHF rate (EUR per 1 CHF): random walk from this value.
    chf_eur_start: float = 1.05
    chf_monthly_volatility: float = 0.01
    fx_rate_source: str = "synthetic: simulator monthly rate (not ECB)"
    # Demand model (T07): mean units = base x customer size x pack factor x noise
    #   x season x (effective list price / first list price) ** -price_elasticity
    #   x (1 + promo_uplift_per_depth x promo depth).
    pack_velocity: tuple[float, float, float] = (1.1, 1.0, 0.6)  # small, medium, large pack
    demand_noise_sigma: float = 0.4  # log-normal spread of base demand between pairs
    price_elasticity: float = 1.8
    promo_uplift_per_depth: float = 5.0  # 20 % off -> twice the volume
    first_invoice_number: int = 100001
    # Promotions, credit notes, terms and sell-out (T08).
    promo_min_gap_weeks: int = 6  # weeks between two promotions of the same SKU at a customer
    display_uplift: float = 1.3  # a display without price cut still sells 30 % more
    display_fee: str = "600.00"  # marketing support per display promotion, EUR
    credit_note_rate: float = 0.01  # share of invoice lines with a return
    credit_note_delay_days: tuple[int, int] = (7, 28)
    first_credit_note_number: int = 900001
    vat_rate: str = "0.10"
    # Deliberate defects in the dirty copy (T09).
    defects_per_type: int = 3
    cogs_gap_days: int = 28
    # Fixed "import time" written to the lineage columns, so output is reproducible.
    generated_at: datetime = datetime(2026, 11, 30, 6, 0, 0)

    def __post_init__(self) -> None:
        """Reject parameter combinations that cannot produce a consistent world."""
        if self.start_date.weekday() != 0:
            raise ValueError("start_date must be a Monday")
        if self.weeks < 2:
            raise ValueError("weeks must be at least 2")
        for name in ("late_launch_week", "delist_week", "price_increase_week"):
            if not 2 <= getattr(self, name) <= self.weeks:
                raise ValueError(f"{name} must be between 2 and weeks")
        if self.first_launch >= self.start_date:
            raise ValueError("first_launch must be before start_date")
        sku_count = sum(len(c.segments) * len(c.packs) for c in CATEGORIES)
        if self.late_launch_skus + self.delisted_skus > sku_count:
            raise ValueError("too many late-launched and delisted SKUs")
        if not 0 <= self.price_increase_min <= self.price_increase_max:
            raise ValueError("price increase range is invalid")
        if not 0 < self.cogs_ratio_min <= self.cogs_ratio_max < 1:
            raise ValueError("COGS ratio range must be inside (0, 1)")

    @property
    def end_date(self) -> date:
        """Last day (Sunday) of the simulation period."""
        return self.start_date + timedelta(days=7 * self.weeks - 1)

    def week_start(self, week: int) -> date:
        """Monday of the given 1-based simulation week."""
        return self.start_date + timedelta(days=7 * (week - 1))

    def rng(self) -> np.random.Generator:
        """The single random source of a run (CLAUDE.md 4.2)."""
        return np.random.default_rng(self.seed)
