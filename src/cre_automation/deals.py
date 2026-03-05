"""Deal tracking and commission calculator for CRE industrial brokerage.

Provides deal lifecycle management, industrial CRE commission calculations,
pipeline analytics, and activity logging. Designed for an industrial broker
operating in the Tulsa, OK market.
"""

from datetime import datetime, date
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from cre_automation.models import (
    Deal,
    Contact,
    Property,
    Activity,
    DealStage,
    DealType,
    ActivityType,
)


# ---------------------------------------------------------------------------
# Stage probability mapping
# ---------------------------------------------------------------------------

STAGE_PROBABILITY: dict[DealStage, float] = {
    DealStage.PROSPECT: 0.05,
    DealStage.INITIAL_CONTACT: 0.10,
    DealStage.NEEDS_ANALYSIS: 0.20,
    DealStage.PROPERTY_TOUR: 0.30,
    DealStage.PROPOSAL: 0.50,
    DealStage.NEGOTIATION: 0.60,
    DealStage.UNDER_CONTRACT: 0.80,
    DealStage.DUE_DILIGENCE: 0.85,
    DealStage.CLOSING: 0.95,
    DealStage.CLOSED_WON: 1.00,
    DealStage.CLOSED_LOST: 0.00,
}

# Allowed forward transitions.  A deal can always move to CLOSED_LOST.
_STAGE_ORDER: list[DealStage] = [
    DealStage.PROSPECT,
    DealStage.INITIAL_CONTACT,
    DealStage.NEEDS_ANALYSIS,
    DealStage.PROPERTY_TOUR,
    DealStage.PROPOSAL,
    DealStage.NEGOTIATION,
    DealStage.UNDER_CONTRACT,
    DealStage.DUE_DILIGENCE,
    DealStage.CLOSING,
    DealStage.CLOSED_WON,
]

_STAGE_INDEX: dict[DealStage, int] = {s: i for i, s in enumerate(_STAGE_ORDER)}


# ---------------------------------------------------------------------------
# Commission calculator
# ---------------------------------------------------------------------------

def calculate_lease_commission(
    annual_rent: float,
    lease_term_years: float,
    commission_rate: float = 6.0,
) -> dict[str, float]:
    """Calculate industrial lease commission using tiered structure.

    Standard CRE industrial lease commission schedule:
        - 6% of Year 1 rent
        - 3% of Years 2-5 rent
        - 1.5% of Years 6+ rent

    The *commission_rate* parameter scales the tiers proportionally.  At the
    default 6 %, the tiers are 6 / 3 / 1.5.  At 5 %, they become 5 / 2.5 / 1.25.

    Args:
        annual_rent: Annual base rent in dollars.
        lease_term_years: Lease term in years (fractional years allowed).
        commission_rate: First-year commission percentage (default 6.0).

    Returns:
        Dictionary with ``year_1``, ``years_2_5``, ``years_6_plus``,
        ``total_commission``, and ``total_lease_value`` amounts.
    """
    scale = commission_rate / 6.0  # normalise tiers to the given base rate
    tier1_rate = 6.0 * scale / 100.0
    tier2_rate = 3.0 * scale / 100.0
    tier3_rate = 1.5 * scale / 100.0

    remaining = lease_term_years

    # Year 1
    yr1_years = min(remaining, 1.0)
    year_1 = round(annual_rent * yr1_years * tier1_rate, 2)
    remaining -= yr1_years

    # Years 2-5
    yr2_5_years = min(remaining, 4.0)
    years_2_5 = round(annual_rent * yr2_5_years * tier2_rate, 2)
    remaining -= yr2_5_years

    # Years 6+
    years_6_plus = round(annual_rent * max(remaining, 0.0) * tier3_rate, 2)

    total_commission = round(year_1 + years_2_5 + years_6_plus, 2)
    total_lease_value = round(annual_rent * lease_term_years, 2)

    return {
        "year_1": year_1,
        "years_2_5": years_2_5,
        "years_6_plus": years_6_plus,
        "total_commission": total_commission,
        "total_lease_value": total_lease_value,
    }


def calculate_sale_commission(
    sale_price: float,
    commission_rate: float = 4.0,
) -> dict[str, float]:
    """Calculate sale commission for an industrial property.

    Args:
        sale_price: Total sale price in dollars.
        commission_rate: Commission percentage (default 4.0 for industrial).

    Returns:
        Dictionary with ``sale_price``, ``commission_rate``, and
        ``total_commission``.
    """
    total = round(sale_price * (commission_rate / 100.0), 2)
    return {
        "sale_price": sale_price,
        "commission_rate": commission_rate,
        "total_commission": total,
    }


def apply_cooperation_split(
    total_commission: float,
    split_pct: float = 50.0,
) -> dict[str, float]:
    """Split a commission with a cooperating broker.

    Args:
        total_commission: Gross commission before split.
        split_pct: Percentage retained by our side (default 50.0).

    Returns:
        Dictionary with ``gross_commission``, ``our_share``, and
        ``coop_share``.
    """
    our_share = round(total_commission * (split_pct / 100.0), 2)
    coop_share = round(total_commission - our_share, 2)
    return {
        "gross_commission": total_commission,
        "our_share": our_share,
        "coop_share": coop_share,
    }


def estimate_deal_commission(
    deal: Deal,
    representation: str = "single",
    coop_split_pct: float = 50.0,
) -> dict[str, float]:
    """Estimate commission for a deal based on its type and financials.

    Args:
        deal: The Deal object.
        representation: ``"single"`` (one side), ``"dual"`` (both sides),
            or ``"coop"`` (cooperating broker split).
        coop_split_pct: Our share when *representation* is ``"coop"``.

    Returns:
        Commission breakdown dictionary.
    """
    if deal.deal_type in (DealType.LEASE.value, DealType.SUBLEASE.value):
        annual_rent = (deal.deal_value or 0.0)
        term_years = (deal.lease_term_months or 12) / 12.0
        rate = deal.commission_rate or 6.0
        result = calculate_lease_commission(annual_rent, term_years, rate)
    else:
        price = deal.deal_value or 0.0
        rate = deal.commission_rate or 4.0
        result = calculate_sale_commission(price, rate)

    gross = result["total_commission"]

    if representation == "dual":
        result["representation"] = "dual"
        result["our_share"] = gross
        result["coop_share"] = 0.0
    elif representation == "coop":
        split = apply_cooperation_split(gross, coop_split_pct)
        result.update(split)
        result["representation"] = "coop"
    else:
        result["representation"] = "single"
        result["our_share"] = gross
        result["coop_share"] = 0.0

    return result


# ---------------------------------------------------------------------------
# Deal management
# ---------------------------------------------------------------------------

def create_deal(
    session: Session,
    name: str,
    deal_type: str,
    contact_id: int,
    property_id: Optional[int] = None,
    deal_value: Optional[float] = None,
    commission_rate: Optional[float] = None,
    lease_term_months: Optional[int] = None,
    square_footage: Optional[float] = None,
    price_per_sf: Optional[float] = None,
    expected_close_date: Optional[date] = None,
    notes: Optional[str] = None,
    stage: str = DealStage.PROSPECT.value,
) -> Deal:
    """Create a new deal and persist it.

    The deal starts at the given *stage* (default ``prospect``) and its
    probability is set from the stage probability map.  If enough financial
    data is provided, the estimated commission is calculated automatically.

    Args:
        session: SQLAlchemy session.
        name: Short name / description of the deal.
        deal_type: One of the ``DealType`` values.
        contact_id: FK to the primary contact.
        property_id: FK to the property (optional at prospect stage).
        deal_value: Total deal value (annual rent for leases, price for sales).
        commission_rate: Override commission percentage.
        lease_term_months: Lease term in months (lease deals).
        square_footage: Square footage involved.
        price_per_sf: Price or rent per square foot.
        expected_close_date: Anticipated close date.
        notes: Free-form notes.
        stage: Starting stage (default ``prospect``).

    Returns:
        The newly created ``Deal`` instance.
    """
    deal_stage = DealStage(stage)
    probability = STAGE_PROBABILITY.get(deal_stage, 0.05)

    deal = Deal(
        name=name,
        deal_type=deal_type,
        stage=stage,
        contact_id=contact_id,
        property_id=property_id,
        deal_value=deal_value,
        commission_rate=commission_rate,
        lease_term_months=lease_term_months,
        square_footage=square_footage,
        price_per_sf=price_per_sf,
        expected_close_date=expected_close_date,
        notes=notes,
        probability=probability,
    )

    # Auto-calculate estimated commission when possible
    if deal_value:
        info = estimate_deal_commission(deal)
        deal.estimated_commission = info["total_commission"]

    session.add(deal)
    session.commit()
    session.refresh(deal)
    return deal


def _validate_stage_transition(current: DealStage, target: DealStage) -> bool:
    """Return True if *target* is a valid next stage from *current*.

    Rules:
        - Any stage can move to CLOSED_LOST.
        - Terminal stages (CLOSED_WON, CLOSED_LOST) cannot transition further.
        - Otherwise the target must be later in the pipeline than current.
    """
    if current in (DealStage.CLOSED_WON, DealStage.CLOSED_LOST):
        return False
    if target == DealStage.CLOSED_LOST:
        return True
    cur_idx = _STAGE_INDEX.get(current)
    tgt_idx = _STAGE_INDEX.get(target)
    if cur_idx is None or tgt_idx is None:
        return False
    return tgt_idx > cur_idx


def update_deal_stage(
    session: Session,
    deal_id: int,
    new_stage: str,
    notes: Optional[str] = None,
) -> Deal:
    """Advance (or close) a deal to a new stage.

    Validates that the transition is allowed and updates the deal's
    probability to match the new stage.  An activity record is created
    to keep an audit trail.

    Args:
        session: SQLAlchemy session.
        deal_id: Primary key of the deal.
        new_stage: Target ``DealStage`` value string.
        notes: Optional note to attach to the stage-change activity.

    Returns:
        The updated ``Deal``.

    Raises:
        ValueError: If the deal is not found or the transition is invalid.
    """
    deal = session.query(Deal).filter(Deal.id == deal_id).first()
    if deal is None:
        raise ValueError(f"Deal {deal_id} not found.")

    current = DealStage(deal.stage)
    target = DealStage(new_stage)

    if not _validate_stage_transition(current, target):
        raise ValueError(
            f"Invalid stage transition: {current.value} -> {target.value}"
        )

    old_stage = deal.stage
    deal.stage = target.value
    deal.probability = STAGE_PROBABILITY.get(target, deal.probability)
    deal.updated_at = datetime.utcnow()

    # Log the stage change as an activity
    activity = Activity(
        activity_type=ActivityType.NOTE.value,
        subject=f"Stage changed: {old_stage} -> {target.value}",
        description=notes,
        deal_id=deal.id,
        contact_id=deal.contact_id,
    )
    session.add(activity)
    session.commit()
    session.refresh(deal)
    return deal


def close_deal(
    session: Session,
    deal_id: int,
    won: bool,
    actual_close_date: Optional[date] = None,
    final_commission: Optional[float] = None,
    notes: Optional[str] = None,
) -> Deal:
    """Close a deal as won or lost.

    Convenience wrapper around :func:`update_deal_stage` that also records
    the actual close date and final commission amount.

    Args:
        session: SQLAlchemy session.
        deal_id: Primary key of the deal.
        won: ``True`` for closed-won, ``False`` for closed-lost.
        actual_close_date: Date the deal closed (defaults to today).
        final_commission: Confirmed commission amount (won deals).
        notes: Closing notes.

    Returns:
        The updated ``Deal``.
    """
    target = DealStage.CLOSED_WON.value if won else DealStage.CLOSED_LOST.value
    deal = update_deal_stage(session, deal_id, target, notes=notes)

    deal.actual_close_date = actual_close_date or date.today()
    if final_commission is not None:
        deal.estimated_commission = final_commission
    if won:
        deal.probability = 1.0
    else:
        deal.probability = 0.0

    session.commit()
    session.refresh(deal)
    return deal


def get_active_deals(session: Session) -> list[Deal]:
    """Return all deals that are not closed (won or lost).

    Args:
        session: SQLAlchemy session.

    Returns:
        List of active ``Deal`` objects ordered by expected close date.
    """
    return (
        session.query(Deal)
        .filter(
            Deal.stage.notin_([
                DealStage.CLOSED_WON.value,
                DealStage.CLOSED_LOST.value,
            ])
        )
        .order_by(Deal.expected_close_date.asc().nullslast())
        .all()
    )


# ---------------------------------------------------------------------------
# Pipeline analytics
# ---------------------------------------------------------------------------

def total_pipeline_value(session: Session) -> float:
    """Sum of estimated commissions across all active deals.

    Args:
        session: SQLAlchemy session.

    Returns:
        Total estimated commission dollars in the pipeline.
    """
    result = (
        session.query(func.coalesce(func.sum(Deal.estimated_commission), 0.0))
        .filter(
            Deal.stage.notin_([
                DealStage.CLOSED_WON.value,
                DealStage.CLOSED_LOST.value,
            ])
        )
        .scalar()
    )
    return round(float(result), 2)


def weighted_pipeline_value(session: Session) -> float:
    """Probability-weighted pipeline value.

    Each deal's estimated commission is multiplied by its probability, then
    summed.

    Args:
        session: SQLAlchemy session.

    Returns:
        Weighted commission dollars.
    """
    deals = get_active_deals(session)
    total = sum(
        (d.estimated_commission or 0.0) * (d.probability or 0.0)
        for d in deals
    )
    return round(total, 2)


def deals_by_stage(session: Session) -> dict[str, dict]:
    """Group active deals by stage with counts and total values.

    Args:
        session: SQLAlchemy session.

    Returns:
        Dictionary keyed by stage name, each containing ``count`` and
        ``total_value``.
    """
    deals = get_active_deals(session)
    stages: dict[str, dict] = {}
    for d in deals:
        entry = stages.setdefault(d.stage, {"count": 0, "total_value": 0.0})
        entry["count"] += 1
        entry["total_value"] = round(
            entry["total_value"] + (d.estimated_commission or 0.0), 2
        )
    return stages


def commission_forecast(
    session: Session,
    year: Optional[int] = None,
) -> dict[str, dict[str, float]]:
    """Forecast commissions by month and quarter for active deals.

    Uses each deal's expected close date and weighted commission
    (estimated commission * probability).

    Args:
        session: SQLAlchemy session.
        year: Calendar year to forecast (defaults to current year).

    Returns:
        Dictionary with ``monthly`` and ``quarterly`` sub-dicts mapping
        period labels to forecast dollar amounts.
    """
    year = year or date.today().year
    deals = get_active_deals(session)

    monthly: dict[str, float] = {}
    quarterly: dict[str, float] = {}

    for d in deals:
        if d.expected_close_date is None:
            continue
        if d.expected_close_date.year != year:
            continue

        weighted = (d.estimated_commission or 0.0) * (d.probability or 0.0)
        month_key = d.expected_close_date.strftime("%Y-%m")
        quarter_num = (d.expected_close_date.month - 1) // 3 + 1
        quarter_key = f"{year}-Q{quarter_num}"

        monthly[month_key] = round(monthly.get(month_key, 0.0) + weighted, 2)
        quarterly[quarter_key] = round(
            quarterly.get(quarter_key, 0.0) + weighted, 2
        )

    return {"monthly": monthly, "quarterly": quarterly}


def ytd_closed_commission(
    session: Session,
    year: Optional[int] = None,
) -> float:
    """Year-to-date total commission from closed-won deals.

    Args:
        session: SQLAlchemy session.
        year: Calendar year (defaults to current year).

    Returns:
        Total closed commission dollars for the year.
    """
    year = year or date.today().year
    start = date(year, 1, 1)
    end = date(year, 12, 31)

    result = (
        session.query(func.coalesce(func.sum(Deal.estimated_commission), 0.0))
        .filter(
            Deal.stage == DealStage.CLOSED_WON.value,
            Deal.actual_close_date >= start,
            Deal.actual_close_date <= end,
        )
        .scalar()
    )
    return round(float(result), 2)


def annual_goal_progress(
    session: Session,
    goal: float = 1_000_000.0,
    year: Optional[int] = None,
) -> dict[str, float]:
    """Track progress toward an annual commission goal.

    Args:
        session: SQLAlchemy session.
        goal: Annual commission target in dollars (default $1,000,000).
        year: Calendar year (defaults to current year).

    Returns:
        Dictionary with ``goal``, ``closed``, ``remaining``,
        ``percent_complete``, and ``weighted_pipeline`` (expected from
        active deals closing this year).
    """
    year = year or date.today().year
    closed = ytd_closed_commission(session, year)
    remaining = round(max(goal - closed, 0.0), 2)
    pct = round((closed / goal) * 100, 2) if goal > 0 else 0.0

    # Weighted pipeline for deals expected to close this year
    deals = get_active_deals(session)
    wp = sum(
        (d.estimated_commission or 0.0) * (d.probability or 0.0)
        for d in deals
        if d.expected_close_date and d.expected_close_date.year == year
    )

    return {
        "goal": goal,
        "closed": closed,
        "remaining": remaining,
        "percent_complete": pct,
        "weighted_pipeline": round(wp, 2),
    }


# ---------------------------------------------------------------------------
# Deal activity logging
# ---------------------------------------------------------------------------

def log_activity(
    session: Session,
    deal_id: int,
    activity_type: str,
    subject: str,
    description: Optional[str] = None,
    contact_id: Optional[int] = None,
    activity_date: Optional[datetime] = None,
) -> Activity:
    """Log an activity against a deal.

    If *contact_id* is not provided, the deal's primary contact is used.

    Args:
        session: SQLAlchemy session.
        deal_id: FK to the deal.
        activity_type: One of ``ActivityType`` values.
        subject: Short summary of the activity.
        description: Detailed notes.
        contact_id: Override contact (defaults to deal's contact).
        activity_date: When the activity occurred (defaults to now).

    Returns:
        The newly created ``Activity``.

    Raises:
        ValueError: If the deal is not found.
    """
    deal = session.query(Deal).filter(Deal.id == deal_id).first()
    if deal is None:
        raise ValueError(f"Deal {deal_id} not found.")

    activity = Activity(
        activity_type=activity_type,
        subject=subject,
        description=description,
        activity_date=activity_date or datetime.utcnow(),
        deal_id=deal_id,
        contact_id=contact_id or deal.contact_id,
    )
    session.add(activity)
    session.commit()
    session.refresh(activity)
    return activity


def get_deal_activities(
    session: Session,
    deal_id: int,
    limit: Optional[int] = None,
) -> list[Activity]:
    """Return activity history for a specific deal, newest first.

    Args:
        session: SQLAlchemy session.
        deal_id: Primary key of the deal.
        limit: Max number of activities to return.

    Returns:
        List of ``Activity`` objects.
    """
    query = (
        session.query(Activity)
        .filter(Activity.deal_id == deal_id)
        .order_by(Activity.activity_date.desc())
    )
    if limit:
        query = query.limit(limit)
    return query.all()


def get_recent_activities(
    session: Session,
    limit: int = 25,
) -> list[Activity]:
    """Return recent activities across all deals.

    Args:
        session: SQLAlchemy session.
        limit: Maximum number of activities to return (default 25).

    Returns:
        List of ``Activity`` objects, newest first.
    """
    return (
        session.query(Activity)
        .filter(Activity.deal_id.isnot(None))
        .order_by(Activity.activity_date.desc())
        .limit(limit)
        .all()
    )
