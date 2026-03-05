"""Market research, comparable analysis, and valuation module.

Provides comp analysis, property valuation helpers, and market trend
analysis for industrial CRE brokerage in Tulsa, OK.
"""

from datetime import date
from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from cre_automation.models import (
    CompSale,
    MarketSnapshot,
    Property,
    PropertyStatus,
    PropertyType,
)


# ---------------------------------------------------------------------------
# Tulsa Industrial Submarkets
# ---------------------------------------------------------------------------

TULSA_SUBMARKETS: list[str] = [
    "Tulsa CBD",
    "Broken Arrow",
    "Sand Springs",
    "Jenks/South Tulsa",
    "West Tulsa/I-44 Corridor",
    "North Tulsa/Turley",
    "East Tulsa/I-44 East",
    "Catoosa/Port of Catoosa",
]


# ---------------------------------------------------------------------------
# Comp Analysis
# ---------------------------------------------------------------------------

def find_comparable_sales(
    session: Session,
    *,
    property_type: Optional[str] = None,
    submarket: Optional[str] = None,
    min_sf: Optional[float] = None,
    max_sf: Optional[float] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    comp_type: str = "sale",
    limit: int = 50,
) -> list[CompSale]:
    """Find comparable sales or leases matching the given criteria.

    Args:
        session: SQLAlchemy database session.
        property_type: Filter by PropertyType value (e.g. ``"warehouse"``).
        submarket: Filter by submarket name.
        min_sf: Minimum building square footage.
        max_sf: Maximum building square footage.
        start_date: Earliest comp date (inclusive).
        end_date: Latest comp date (inclusive).
        comp_type: ``"sale"`` or ``"lease"``.
        limit: Maximum number of results to return.

    Returns:
        List of matching :class:`CompSale` records ordered by date descending.
    """
    query = session.query(CompSale).filter(CompSale.comp_type == comp_type)

    if property_type is not None:
        query = query.filter(CompSale.property_type == property_type)
    if submarket is not None:
        query = query.filter(CompSale.submarket == submarket)
    if min_sf is not None:
        query = query.filter(CompSale.building_sf >= min_sf)
    if max_sf is not None:
        query = query.filter(CompSale.building_sf <= max_sf)
    if start_date is not None:
        query = query.filter(CompSale.comp_date >= start_date)
    if end_date is not None:
        query = query.filter(CompSale.comp_date <= end_date)

    return query.order_by(desc(CompSale.comp_date)).limit(limit).all()


def calc_avg_sale_price_per_sf(comps: list[CompSale]) -> Optional[float]:
    """Return the average sale price per SF across the provided comps.

    Only comps with a non-null ``sale_price_sf`` are considered.
    Returns ``None`` when no valid data points exist.
    """
    values = [c.sale_price_sf for c in comps if c.sale_price_sf is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def calc_avg_lease_rate_per_sf(comps: list[CompSale]) -> Optional[float]:
    """Return the average lease rate per SF (annual) across the provided comps.

    Only comps with a non-null ``lease_rate_sf`` are considered.
    Returns ``None`` when no valid data points exist.
    """
    values = [c.lease_rate_sf for c in comps if c.lease_rate_sf is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def calc_avg_cap_rate(comps: list[CompSale]) -> Optional[float]:
    """Return the average cap rate (as a percentage) across the provided comps.

    Only comps with a non-null ``cap_rate`` are considered.
    Returns ``None`` when no valid data points exist.
    """
    values = [c.cap_rate for c in comps if c.cap_rate is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def generate_comp_report(
    session: Session,
    *,
    property_type: Optional[str] = None,
    submarket: Optional[str] = None,
    min_sf: Optional[float] = None,
    max_sf: Optional[float] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict:
    """Generate a summary report of comparable sales and leases.

    Queries the database for matching comps and returns a dictionary
    containing sale-side and lease-side statistics.

    Returns:
        A dict with keys:
        - ``sale_comps_count``
        - ``avg_sale_price_sf``
        - ``avg_cap_rate``
        - ``min_sale_price_sf`` / ``max_sale_price_sf``
        - ``lease_comps_count``
        - ``avg_lease_rate_sf``
        - ``min_lease_rate_sf`` / ``max_lease_rate_sf``
        - ``filters`` echoing the criteria used
    """
    filter_kwargs = dict(
        property_type=property_type,
        submarket=submarket,
        min_sf=min_sf,
        max_sf=max_sf,
        start_date=start_date,
        end_date=end_date,
    )

    sale_comps = find_comparable_sales(session, comp_type="sale", **filter_kwargs)
    lease_comps = find_comparable_sales(session, comp_type="lease", **filter_kwargs)

    sale_prices = [c.sale_price_sf for c in sale_comps if c.sale_price_sf is not None]
    lease_rates = [c.lease_rate_sf for c in lease_comps if c.lease_rate_sf is not None]

    report: dict = {
        "sale_comps_count": len(sale_comps),
        "avg_sale_price_sf": calc_avg_sale_price_per_sf(sale_comps),
        "avg_cap_rate": calc_avg_cap_rate(sale_comps),
        "min_sale_price_sf": round(min(sale_prices), 2) if sale_prices else None,
        "max_sale_price_sf": round(max(sale_prices), 2) if sale_prices else None,
        "lease_comps_count": len(lease_comps),
        "avg_lease_rate_sf": calc_avg_lease_rate_per_sf(lease_comps),
        "min_lease_rate_sf": round(min(lease_rates), 2) if lease_rates else None,
        "max_lease_rate_sf": round(max(lease_rates), 2) if lease_rates else None,
        "filters": filter_kwargs,
    }
    return report


# ---------------------------------------------------------------------------
# Property Valuation Helpers
# ---------------------------------------------------------------------------

def estimate_value_income_approach(noi: float, cap_rate: float) -> Optional[float]:
    """Estimate property value using the income capitalization approach.

    Args:
        noi: Annual Net Operating Income in dollars.
        cap_rate: Capitalization rate as a percentage (e.g. 7.5 for 7.5%).

    Returns:
        Estimated value in dollars, or ``None`` if cap_rate is zero/invalid.
    """
    if cap_rate is None or cap_rate <= 0:
        return None
    return round(noi / (cap_rate / 100), 2)


def estimate_value_comp_approach(
    avg_price_per_sf: float,
    building_sf: float,
) -> Optional[float]:
    """Estimate property value using the comparable-sales approach.

    Multiplies the average sale price per SF (from comps) by the subject
    property's building square footage.

    Args:
        avg_price_per_sf: Market-derived price per SF from comparable sales.
        building_sf: Subject property total square footage.

    Returns:
        Estimated value in dollars, or ``None`` if inputs are invalid.
    """
    if avg_price_per_sf is None or building_sf is None:
        return None
    if avg_price_per_sf <= 0 or building_sf <= 0:
        return None
    return round(avg_price_per_sf * building_sf, 2)


def calculate_annual_rent(
    building_sf: float,
    rent_per_sf: float,
) -> Optional[float]:
    """Calculate total annual rent for a property.

    Args:
        building_sf: Leasable square footage.
        rent_per_sf: Annual rent per square foot.

    Returns:
        Annual rent in dollars.
    """
    if building_sf is None or rent_per_sf is None:
        return None
    if building_sf <= 0 or rent_per_sf <= 0:
        return None
    return round(building_sf * rent_per_sf, 2)


def calculate_noi(
    annual_rent: float,
    expense_ratio: float = 0.35,
) -> Optional[float]:
    """Calculate Net Operating Income from gross rent and an expense ratio.

    Args:
        annual_rent: Total annual rental income in dollars.
        expense_ratio: Operating expenses as a fraction of gross rent
            (e.g. 0.35 means 35% of rent goes to expenses).  Defaults to
            0.35 which is a reasonable starting point for Tulsa industrial.

    Returns:
        NOI in dollars.
    """
    if annual_rent is None or annual_rent <= 0:
        return None
    if expense_ratio < 0 or expense_ratio >= 1:
        return None
    return round(annual_rent * (1 - expense_ratio), 2)


# ---------------------------------------------------------------------------
# Market Trend Analysis
# ---------------------------------------------------------------------------

def compare_snapshots(
    earlier: MarketSnapshot,
    later: MarketSnapshot,
) -> dict:
    """Compare two market snapshots and compute changes.

    Both snapshots should be for the same submarket and property type.

    Returns:
        A dict summarising absolute and percentage changes for key metrics.
    """

    def _pct_change(old: Optional[float], new: Optional[float]) -> Optional[float]:
        if old is None or new is None or old == 0:
            return None
        return round(((new - old) / abs(old)) * 100, 2)

    def _abs_change(old: Optional[float], new: Optional[float]) -> Optional[float]:
        if old is None or new is None:
            return None
        return round(new - old, 2)

    return {
        "earlier_date": earlier.snapshot_date,
        "later_date": later.snapshot_date,
        "submarket": later.submarket,
        "property_type": later.property_type,
        "vacancy_rate_change_pct_pts": _abs_change(
            earlier.vacancy_rate, later.vacancy_rate
        ),
        "avg_rent_change": _abs_change(
            earlier.avg_asking_rent_sf, later.avg_asking_rent_sf
        ),
        "avg_rent_change_pct": _pct_change(
            earlier.avg_asking_rent_sf, later.avg_asking_rent_sf
        ),
        "avg_sale_price_change": _abs_change(
            earlier.avg_sale_price_sf, later.avg_sale_price_sf
        ),
        "avg_sale_price_change_pct": _pct_change(
            earlier.avg_sale_price_sf, later.avg_sale_price_sf
        ),
        "avg_cap_rate_change_pct_pts": _abs_change(
            earlier.avg_cap_rate, later.avg_cap_rate
        ),
        "absorption_change": _abs_change(
            earlier.absorption_sf, later.absorption_sf
        ),
        "new_construction_change": _abs_change(
            earlier.new_construction_sf, later.new_construction_sf
        ),
    }


def get_latest_snapshot(
    session: Session,
    submarket: str,
    property_type: Optional[str] = None,
) -> Optional[MarketSnapshot]:
    """Return the most recent market snapshot for a submarket.

    Args:
        session: SQLAlchemy database session.
        submarket: Submarket name to filter on.
        property_type: Optionally restrict to a specific property type.

    Returns:
        The latest :class:`MarketSnapshot` or ``None`` if none exist.
    """
    query = session.query(MarketSnapshot).filter(
        MarketSnapshot.submarket == submarket
    )
    if property_type is not None:
        query = query.filter(MarketSnapshot.property_type == property_type)

    return query.order_by(desc(MarketSnapshot.snapshot_date)).first()


def calculate_vacancy_trend(
    session: Session,
    submarket: str,
    property_type: Optional[str] = None,
    limit: int = 12,
) -> list[dict]:
    """Return vacancy rate over time for a submarket.

    Args:
        session: SQLAlchemy database session.
        submarket: Submarket name.
        property_type: Optionally restrict to a specific property type.
        limit: Maximum number of snapshots to return (most recent first).

    Returns:
        A list of dicts with ``date`` and ``vacancy_rate`` keys, ordered
        from oldest to newest so the result is ready for charting.
    """
    query = session.query(MarketSnapshot).filter(
        MarketSnapshot.submarket == submarket,
        MarketSnapshot.vacancy_rate.isnot(None),
    )
    if property_type is not None:
        query = query.filter(MarketSnapshot.property_type == property_type)

    snapshots = (
        query.order_by(desc(MarketSnapshot.snapshot_date)).limit(limit).all()
    )
    # Reverse so oldest is first for chronological ordering.
    snapshots.reverse()

    return [
        {"date": s.snapshot_date, "vacancy_rate": s.vacancy_rate}
        for s in snapshots
    ]


def calculate_rent_growth_rate(
    session: Session,
    submarket: str,
    property_type: Optional[str] = None,
) -> Optional[float]:
    """Calculate annualised rent growth between the two most recent snapshots.

    Uses the two latest snapshots that have ``avg_asking_rent_sf`` populated.
    Growth is expressed as a percentage (e.g. 3.5 means 3.5% growth).

    Args:
        session: SQLAlchemy database session.
        submarket: Submarket name.
        property_type: Optionally restrict to a specific property type.

    Returns:
        Rent growth as a percentage, or ``None`` if insufficient data.
    """
    query = session.query(MarketSnapshot).filter(
        MarketSnapshot.submarket == submarket,
        MarketSnapshot.avg_asking_rent_sf.isnot(None),
    )
    if property_type is not None:
        query = query.filter(MarketSnapshot.property_type == property_type)

    recent = query.order_by(desc(MarketSnapshot.snapshot_date)).limit(2).all()

    if len(recent) < 2:
        return None

    later = recent[0]
    earlier = recent[1]

    if earlier.avg_asking_rent_sf is None or earlier.avg_asking_rent_sf == 0:
        return None

    day_diff = (later.snapshot_date - earlier.snapshot_date).days
    if day_diff <= 0:
        return None

    raw_growth = (
        (later.avg_asking_rent_sf - earlier.avg_asking_rent_sf)
        / earlier.avg_asking_rent_sf
    )
    # Annualise: scale the growth to a full 365-day period.
    annualised = raw_growth * (365 / day_diff)
    return round(annualised * 100, 2)
