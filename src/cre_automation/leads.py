"""Lead management module for CRE Automation.

Scoring, follow-up tracking, pipeline analysis, and lead prioritization
for industrial brokerage in Tulsa, OK.
"""

from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from cre_automation.models import (
    Contact,
    Deal,
    Activity,
    DealStage,
    LeadScore,
    ContactType,
    ActivityType,
    get_session,
    init_db,
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Deal stages ordered by progression, mapped to a numeric weight (0-100).
STAGE_WEIGHT: dict[str, int] = {
    DealStage.PROSPECT.value: 5,
    DealStage.INITIAL_CONTACT.value: 10,
    DealStage.NEEDS_ANALYSIS.value: 20,
    DealStage.PROPERTY_TOUR.value: 30,
    DealStage.PROPOSAL.value: 45,
    DealStage.NEGOTIATION.value: 60,
    DealStage.UNDER_CONTRACT.value: 75,
    DealStage.DUE_DILIGENCE.value: 85,
    DealStage.CLOSING.value: 95,
    DealStage.CLOSED_WON.value: 100,
    DealStage.CLOSED_LOST.value: 0,
}

# Contact types most relevant to industrial brokerage score higher.
CONTACT_TYPE_WEIGHT: dict[str, int] = {
    ContactType.OWNER.value: 20,
    ContactType.BUYER.value: 20,
    ContactType.SELLER.value: 18,
    ContactType.INVESTOR.value: 15,
    ContactType.TENANT.value: 12,
    ContactType.DEVELOPER.value: 14,
    ContactType.OTHER.value: 5,
}

# Default thresholds (days).
STALE_THRESHOLD_DAYS: int = 30
FOLLOW_UP_SOON_DAYS: int = 7

# Score boundaries for LeadScore classification.
HOT_THRESHOLD: int = 70
WARM_THRESHOLD: int = 40


# ---------------------------------------------------------------------------
# Lead Scoring
# ---------------------------------------------------------------------------

def compute_lead_score(contact: Contact, session: Session) -> int:
    """Return a numeric score (0-100) for a contact.

    Factors:
        - Recency of last contact (max 25 pts)
        - Number of activities (max 25 pts)
        - Best active deal-stage progression (max 30 pts)
        - Contact type relevance for industrial (max 20 pts)
    """
    score = 0

    # --- Recency (25 pts) ---
    days = contact.days_since_contact()
    if days is not None:
        if days <= 3:
            score += 25
        elif days <= 7:
            score += 20
        elif days <= 14:
            score += 15
        elif days <= 30:
            score += 10
        elif days <= 60:
            score += 5
        # > 60 days -> 0 recency points
    # No contact date at all -> 0

    # --- Activity volume (25 pts) ---
    activity_count: int = (
        session.query(func.count(Activity.id))
        .filter(Activity.contact_id == contact.id)
        .scalar()
    ) or 0

    if activity_count >= 20:
        score += 25
    elif activity_count >= 10:
        score += 20
    elif activity_count >= 5:
        score += 15
    elif activity_count >= 2:
        score += 10
    elif activity_count == 1:
        score += 5

    # --- Deal-stage progression (30 pts) ---
    # Use the most advanced *active* deal (not closed-lost).
    deals = (
        session.query(Deal)
        .filter(
            Deal.contact_id == contact.id,
            Deal.stage != DealStage.CLOSED_LOST.value,
        )
        .all()
    )
    if deals:
        best_stage_weight = max(STAGE_WEIGHT.get(d.stage, 0) for d in deals)
        score += round(best_stage_weight * 0.30)

    # --- Contact type (20 pts) ---
    score += CONTACT_TYPE_WEIGHT.get(contact.contact_type, 5)

    return min(score, 100)


def classify_lead_score(numeric_score: int) -> LeadScore:
    """Map a numeric score to a LeadScore enum."""
    if numeric_score >= HOT_THRESHOLD:
        return LeadScore.HOT
    elif numeric_score >= WARM_THRESHOLD:
        return LeadScore.WARM
    return LeadScore.COLD


def score_and_update_contact(contact: Contact, session: Session) -> int:
    """Compute the lead score, persist the classification, and return the numeric score."""
    numeric = compute_lead_score(contact, session)
    contact.lead_score = classify_lead_score(numeric).value
    session.add(contact)
    session.flush()
    return numeric


def score_all_contacts(session: Session) -> list[tuple[Contact, int]]:
    """Re-score every active contact. Returns a list of (contact, numeric_score) pairs."""
    contacts = session.query(Contact).filter(Contact.is_active.is_(True)).all()
    results: list[tuple[Contact, int]] = []
    for c in contacts:
        numeric = score_and_update_contact(c, session)
        results.append((c, numeric))
    session.commit()
    return results


# ---------------------------------------------------------------------------
# Follow-up Management
# ---------------------------------------------------------------------------

def get_contacts_needing_follow_up(
    session: Session, *, include_past_due: bool = True, days_ahead: int = FOLLOW_UP_SOON_DAYS
) -> list[Contact]:
    """Return active contacts whose next_follow_up is today, upcoming, or past due.

    Args:
        session: SQLAlchemy session.
        include_past_due: Also return contacts whose follow-up date has passed.
        days_ahead: How many days into the future to look.
    """
    today = date.today()
    cutoff = today + timedelta(days=days_ahead)

    query = session.query(Contact).filter(
        Contact.is_active.is_(True),
        Contact.next_follow_up.isnot(None),
    )

    if include_past_due:
        query = query.filter(Contact.next_follow_up <= cutoff)
    else:
        query = query.filter(
            Contact.next_follow_up >= today,
            Contact.next_follow_up <= cutoff,
        )

    return query.order_by(Contact.next_follow_up).all()


def get_stale_contacts(
    session: Session, *, threshold_days: int = STALE_THRESHOLD_DAYS
) -> list[Contact]:
    """Return active contacts with no activity in *threshold_days* or more.

    Contacts with no ``last_contact_date`` at all are included.
    """
    cutoff = date.today() - timedelta(days=threshold_days)
    return (
        session.query(Contact)
        .filter(
            Contact.is_active.is_(True),
            (Contact.last_contact_date <= cutoff) | (Contact.last_contact_date.is_(None)),
        )
        .order_by(Contact.last_contact_date.asc().nullsfirst())
        .all()
    )


def schedule_follow_up(
    contact: Contact,
    session: Session,
    follow_up_date: date,
    *,
    note: Optional[str] = None,
) -> Activity:
    """Set a follow-up date on the contact and optionally log a scheduling activity.

    Returns the created Activity record.
    """
    contact.next_follow_up = follow_up_date
    session.add(contact)

    activity = Activity(
        activity_type=ActivityType.FOLLOW_UP.value,
        subject=f"Follow-up scheduled for {follow_up_date.isoformat()}",
        description=note or "",
        contact_id=contact.id,
        activity_date=datetime.utcnow(),
    )
    session.add(activity)
    session.flush()
    return activity


def generate_daily_follow_up_list(session: Session) -> list[dict]:
    """Build today's follow-up task list.

    Returns a list of dicts with contact info, deal context, and lead score --
    sorted by priority (hot leads first, then by follow-up date).
    """
    today = date.today()
    contacts = (
        session.query(Contact)
        .filter(
            Contact.is_active.is_(True),
            Contact.next_follow_up <= today,
        )
        .all()
    )

    tasks: list[dict] = []
    for c in contacts:
        numeric_score = compute_lead_score(c, session)

        # Grab the most relevant active deal for context.
        active_deal = (
            session.query(Deal)
            .filter(
                Deal.contact_id == c.id,
                Deal.stage.notin_([DealStage.CLOSED_WON.value, DealStage.CLOSED_LOST.value]),
            )
            .order_by(Deal.expected_close_date.asc().nullslast())
            .first()
        )

        tasks.append(
            {
                "contact_id": c.id,
                "name": c.full_name,
                "company": c.company,
                "phone": c.phone,
                "email": c.email,
                "contact_type": c.contact_type,
                "follow_up_date": c.next_follow_up,
                "days_overdue": (today - c.next_follow_up).days if c.next_follow_up else 0,
                "lead_score": numeric_score,
                "lead_class": classify_lead_score(numeric_score).value,
                "deal_name": active_deal.name if active_deal else None,
                "deal_stage": active_deal.stage if active_deal else None,
                "deal_value": active_deal.deal_value if active_deal else None,
            }
        )

    # Sort: highest score first, then most overdue.
    tasks.sort(key=lambda t: (-t["lead_score"], -t["days_overdue"]))
    return tasks


# ---------------------------------------------------------------------------
# Pipeline Summary
# ---------------------------------------------------------------------------

def get_deals_by_stage(session: Session) -> dict[str, list[Deal]]:
    """Return a dict mapping each DealStage value to its list of deals."""
    deals = session.query(Deal).all()
    by_stage: dict[str, list[Deal]] = {}
    for d in deals:
        by_stage.setdefault(d.stage, []).append(d)
    return by_stage


def get_total_pipeline_value(session: Session) -> float:
    """Sum of deal_value for all active (non-closed) deals."""
    closed = {DealStage.CLOSED_WON.value, DealStage.CLOSED_LOST.value}
    result = (
        session.query(func.coalesce(func.sum(Deal.deal_value), 0.0))
        .filter(Deal.stage.notin_(closed))
        .scalar()
    )
    return float(result)


def get_weighted_pipeline_value(session: Session) -> float:
    """Sum of (estimated_commission * probability) for all active deals.

    Falls back to calculated commission when estimated_commission is not set.
    """
    closed = {DealStage.CLOSED_WON.value, DealStage.CLOSED_LOST.value}
    deals = session.query(Deal).filter(Deal.stage.notin_(closed)).all()
    total = 0.0
    for d in deals:
        total += d.weighted_value
    return round(total, 2)


def get_deals_closing_soon(
    session: Session, *, days: int = 30
) -> list[Deal]:
    """Return active deals with an expected close date within *days* from today."""
    today = date.today()
    cutoff = today + timedelta(days=days)
    closed = {DealStage.CLOSED_WON.value, DealStage.CLOSED_LOST.value}
    return (
        session.query(Deal)
        .filter(
            Deal.stage.notin_(closed),
            Deal.expected_close_date.isnot(None),
            Deal.expected_close_date >= today,
            Deal.expected_close_date <= cutoff,
        )
        .order_by(Deal.expected_close_date)
        .all()
    )


def get_pipeline_summary(session: Session) -> dict:
    """One-call snapshot of the pipeline for dashboard display.

    Returns a dict with stage counts, total value, weighted value, and
    deals closing in 30/60/90 days.
    """
    stage_deals = get_deals_by_stage(session)
    stage_counts = {stage: len(deals) for stage, deals in stage_deals.items()}

    return {
        "stage_counts": stage_counts,
        "total_pipeline_value": get_total_pipeline_value(session),
        "weighted_pipeline_value": get_weighted_pipeline_value(session),
        "deals_closing_30": len(get_deals_closing_soon(session, days=30)),
        "deals_closing_60": len(get_deals_closing_soon(session, days=60)),
        "deals_closing_90": len(get_deals_closing_soon(session, days=90)),
    }


# ---------------------------------------------------------------------------
# Lead Assignment & Prioritization
# ---------------------------------------------------------------------------

def prioritize_leads(session: Session) -> list[dict]:
    """Rank all active contacts by a blended priority of lead score and deal value.

    Returns a sorted list (highest priority first) of dicts containing the
    contact, numeric score, and top deal value.
    """
    contacts = session.query(Contact).filter(Contact.is_active.is_(True)).all()
    ranked: list[dict] = []

    for c in contacts:
        numeric_score = compute_lead_score(c, session)

        top_deal_value: float = (
            session.query(func.coalesce(func.max(Deal.deal_value), 0.0))
            .filter(
                Deal.contact_id == c.id,
                Deal.stage.notin_([DealStage.CLOSED_WON.value, DealStage.CLOSED_LOST.value]),
            )
            .scalar()
        ) or 0.0

        # Blended priority: score * 1000 + normalized deal value.
        # Using score as primary and deal value as tiebreaker.
        priority = numeric_score * 1000 + min(top_deal_value / 1000, 999)

        ranked.append(
            {
                "contact": c,
                "score": numeric_score,
                "lead_class": classify_lead_score(numeric_score).value,
                "top_deal_value": top_deal_value,
                "priority": round(priority, 2),
            }
        )

    ranked.sort(key=lambda r: -r["priority"])
    return ranked


def get_hot_leads(session: Session) -> list[dict]:
    """Return contacts classified as HOT that have upcoming or overdue follow-ups.

    These are the leads that need immediate broker attention today.
    """
    today = date.today()
    contacts = (
        session.query(Contact)
        .filter(
            Contact.is_active.is_(True),
            Contact.lead_score == LeadScore.HOT.value,
        )
        .all()
    )

    hot: list[dict] = []
    for c in contacts:
        numeric_score = compute_lead_score(c, session)

        active_deal = (
            session.query(Deal)
            .filter(
                Deal.contact_id == c.id,
                Deal.stage.notin_([DealStage.CLOSED_WON.value, DealStage.CLOSED_LOST.value]),
            )
            .order_by(Deal.deal_value.desc().nullslast())
            .first()
        )

        needs_action = (
            c.next_follow_up is not None and c.next_follow_up <= today
        )

        hot.append(
            {
                "contact": c,
                "score": numeric_score,
                "needs_action_today": needs_action,
                "follow_up_date": c.next_follow_up,
                "deal_name": active_deal.name if active_deal else None,
                "deal_stage": active_deal.stage if active_deal else None,
                "deal_value": active_deal.deal_value if active_deal else None,
            }
        )

    # Contacts needing action today bubble to the top.
    hot.sort(key=lambda h: (not h["needs_action_today"], -h["score"]))
    return hot
