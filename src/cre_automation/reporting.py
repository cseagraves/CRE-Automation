"""Reporting module for CRE Automation.

Generates activity reports, pipeline summaries, and market updates
for the industrial CRE broker.
"""

from datetime import datetime, date, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from cre_automation.models import (
    Contact,
    Property,
    Deal,
    Activity,
    Communication,
    CompSale,
    MarketSnapshot,
    DealStage,
    DealType,
    PropertyStatus,
    LeadScore,
)


def get_activity_summary(
    session: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict:
    """Get a summary of all activities within a date range.

    Returns counts by activity type, total activities, and list of activities.
    """
    if end_date is None:
        end_date = date.today()
    if start_date is None:
        start_date = end_date - timedelta(days=7)

    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time())

    activities = (
        session.query(Activity)
        .filter(Activity.activity_date >= start_dt, Activity.activity_date <= end_dt)
        .order_by(Activity.activity_date.desc())
        .all()
    )

    by_type = {}
    for a in activities:
        by_type[a.activity_type] = by_type.get(a.activity_type, 0) + 1

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_activities": len(activities),
        "by_type": by_type,
        "activities": [
            {
                "date": a.activity_date.isoformat() if a.activity_date else None,
                "type": a.activity_type,
                "subject": a.subject,
                "contact_id": a.contact_id,
                "deal_id": a.deal_id,
            }
            for a in activities
        ],
    }


def get_pipeline_report(session: Session) -> dict:
    """Generate a full pipeline report with deals by stage and financial summary."""
    active_stages = [
        DealStage.PROSPECT.value,
        DealStage.INITIAL_CONTACT.value,
        DealStage.NEEDS_ANALYSIS.value,
        DealStage.PROPERTY_TOUR.value,
        DealStage.PROPOSAL.value,
        DealStage.NEGOTIATION.value,
        DealStage.UNDER_CONTRACT.value,
        DealStage.DUE_DILIGENCE.value,
        DealStage.CLOSING.value,
    ]

    deals = (
        session.query(Deal)
        .filter(Deal.stage.in_(active_stages))
        .order_by(Deal.stage)
        .all()
    )

    stages = {}
    total_value = 0.0
    weighted_value = 0.0

    for deal in deals:
        stage = deal.stage
        if stage not in stages:
            stages[stage] = {"count": 0, "value": 0.0, "weighted": 0.0, "deals": []}

        commission = deal.estimated_commission or 0
        weighted = deal.weighted_value

        stages[stage]["count"] += 1
        stages[stage]["value"] += commission
        stages[stage]["weighted"] += weighted
        stages[stage]["deals"].append(
            {
                "id": deal.id,
                "name": deal.name,
                "type": deal.deal_type,
                "commission": commission,
                "probability": deal.probability,
                "weighted": weighted,
                "expected_close": (
                    deal.expected_close_date.isoformat()
                    if deal.expected_close_date
                    else None
                ),
            }
        )

        total_value += commission
        weighted_value += weighted

    return {
        "report_date": date.today().isoformat(),
        "total_active_deals": len(deals),
        "total_pipeline_value": round(total_value, 2),
        "weighted_pipeline_value": round(weighted_value, 2),
        "by_stage": stages,
    }


def get_commission_ytd(session: Session, year: Optional[int] = None) -> dict:
    """Calculate year-to-date closed commissions and progress toward goal."""
    if year is None:
        year = date.today().year

    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)

    closed_deals = (
        session.query(Deal)
        .filter(
            Deal.stage == DealStage.CLOSED_WON.value,
            Deal.actual_close_date >= year_start,
            Deal.actual_close_date <= year_end,
        )
        .all()
    )

    total_commission = sum(d.estimated_commission or 0 for d in closed_deals)
    annual_goal = 1_000_000.0
    progress_pct = round((total_commission / annual_goal) * 100, 1) if annual_goal else 0
    remaining = max(0, annual_goal - total_commission)

    months_elapsed = max(1, (date.today() - year_start).days / 30.44)
    monthly_run_rate = total_commission / months_elapsed if months_elapsed > 0 else 0
    projected_annual = monthly_run_rate * 12

    return {
        "year": year,
        "closed_deals": len(closed_deals),
        "total_commission": round(total_commission, 2),
        "annual_goal": annual_goal,
        "progress_percent": progress_pct,
        "remaining": round(remaining, 2),
        "monthly_run_rate": round(monthly_run_rate, 2),
        "projected_annual": round(projected_annual, 2),
        "on_track": projected_annual >= annual_goal,
    }


def get_contact_health_report(session: Session) -> dict:
    """Report on contact database health - stale contacts, missing info, follow-ups."""
    contacts = session.query(Contact).filter(Contact.is_active == True).all()

    today = date.today()
    stale_30 = []
    stale_60 = []
    stale_90 = []
    overdue_followups = []
    missing_email = []
    missing_phone = []

    by_score = {"hot": 0, "warm": 0, "cold": 0}
    by_type = {}

    for c in contacts:
        # Stale contacts
        days = c.days_since_contact()
        if days is not None:
            if days >= 90:
                stale_90.append({"id": c.id, "name": c.full_name, "days": days})
            elif days >= 60:
                stale_60.append({"id": c.id, "name": c.full_name, "days": days})
            elif days >= 30:
                stale_30.append({"id": c.id, "name": c.full_name, "days": days})

        # Overdue follow-ups
        if c.next_follow_up and c.next_follow_up < today:
            overdue_followups.append(
                {
                    "id": c.id,
                    "name": c.full_name,
                    "due": c.next_follow_up.isoformat(),
                    "days_overdue": (today - c.next_follow_up).days,
                }
            )

        # Missing info
        if not c.email:
            missing_email.append({"id": c.id, "name": c.full_name})
        if not c.phone:
            missing_phone.append({"id": c.id, "name": c.full_name})

        # Score and type counts
        score = c.lead_score or "cold"
        by_score[score] = by_score.get(score, 0) + 1
        ctype = c.contact_type or "other"
        by_type[ctype] = by_type.get(ctype, 0) + 1

    return {
        "report_date": today.isoformat(),
        "total_active_contacts": len(contacts),
        "by_lead_score": by_score,
        "by_contact_type": by_type,
        "stale_30_days": stale_30,
        "stale_60_days": stale_60,
        "stale_90_days": stale_90,
        "overdue_followups": sorted(
            overdue_followups, key=lambda x: x["days_overdue"], reverse=True
        ),
        "missing_email": missing_email,
        "missing_phone": missing_phone,
    }


def get_listing_inventory(session: Session) -> dict:
    """Report on current property listing inventory."""
    available = (
        session.query(Property)
        .filter(Property.status == PropertyStatus.AVAILABLE.value)
        .all()
    )
    under_contract = (
        session.query(Property)
        .filter(Property.status == PropertyStatus.UNDER_CONTRACT.value)
        .all()
    )

    def _prop_summary(p):
        return {
            "id": p.id,
            "name": p.name,
            "address": p.address,
            "type": p.property_type,
            "total_sf": p.total_sf,
            "asking_price": p.asking_price,
            "asking_rent_sf": p.asking_rent_sf,
            "price_per_sf": p.price_per_sf,
            "days_on_market": (
                (date.today() - p.listing_date).days if p.listing_date else None
            ),
        }

    return {
        "report_date": date.today().isoformat(),
        "available_count": len(available),
        "under_contract_count": len(under_contract),
        "available_listings": [_prop_summary(p) for p in available],
        "under_contract_listings": [_prop_summary(p) for p in under_contract],
        "total_available_sf": sum(p.total_sf or 0 for p in available),
    }


def generate_weekly_report(session: Session) -> dict:
    """Generate a comprehensive weekly report combining all report types."""
    today = date.today()
    week_start = today - timedelta(days=7)

    return {
        "report_type": "weekly",
        "report_date": today.isoformat(),
        "period": f"{week_start.isoformat()} to {today.isoformat()}",
        "activity_summary": get_activity_summary(session, week_start, today),
        "pipeline": get_pipeline_report(session),
        "ytd_commission": get_commission_ytd(session),
        "contact_health": get_contact_health_report(session),
        "listings": get_listing_inventory(session),
    }


def format_report_text(report: dict) -> str:
    """Format a weekly report dict into readable plain text."""
    lines = []
    lines.append("=" * 60)
    lines.append("CRE AUTOMATION - WEEKLY BROKER REPORT")
    lines.append(f"Period: {report.get('period', 'N/A')}")
    lines.append("=" * 60)

    # Activity Summary
    activity = report.get("activity_summary", {})
    lines.append(f"\nACTIVITY SUMMARY ({activity.get('total_activities', 0)} total)")
    lines.append("-" * 40)
    for atype, count in activity.get("by_type", {}).items():
        lines.append(f"  {atype}: {count}")

    # Pipeline
    pipeline = report.get("pipeline", {})
    lines.append(f"\nPIPELINE ({pipeline.get('total_active_deals', 0)} active deals)")
    lines.append("-" * 40)
    lines.append(
        f"  Total Value: ${pipeline.get('total_pipeline_value', 0):,.2f}"
    )
    lines.append(
        f"  Weighted Value: ${pipeline.get('weighted_pipeline_value', 0):,.2f}"
    )
    for stage, data in pipeline.get("by_stage", {}).items():
        lines.append(f"  {stage}: {data['count']} deals (${data['value']:,.2f})")

    # YTD Commission
    ytd = report.get("ytd_commission", {})
    lines.append(f"\nYTD COMMISSION PROGRESS")
    lines.append("-" * 40)
    lines.append(f"  Closed: ${ytd.get('total_commission', 0):,.2f}")
    lines.append(f"  Goal: ${ytd.get('annual_goal', 0):,.2f}")
    lines.append(f"  Progress: {ytd.get('progress_percent', 0)}%")
    lines.append(f"  Monthly Run Rate: ${ytd.get('monthly_run_rate', 0):,.2f}")
    lines.append(f"  Projected Annual: ${ytd.get('projected_annual', 0):,.2f}")
    status = "ON TRACK" if ytd.get("on_track") else "BEHIND PACE"
    lines.append(f"  Status: {status}")

    # Contact Health
    health = report.get("contact_health", {})
    overdue = health.get("overdue_followups", [])
    lines.append(f"\nCONTACT HEALTH")
    lines.append("-" * 40)
    lines.append(f"  Total Active: {health.get('total_active_contacts', 0)}")
    lines.append(f"  Overdue Follow-ups: {len(overdue)}")
    for fu in overdue[:5]:
        lines.append(f"    - {fu['name']} ({fu['days_overdue']} days overdue)")
    lines.append(f"  Stale 30d: {len(health.get('stale_30_days', []))}")
    lines.append(f"  Stale 60d: {len(health.get('stale_60_days', []))}")
    lines.append(f"  Stale 90d: {len(health.get('stale_90_days', []))}")

    # Listings
    listings = report.get("listings", {})
    lines.append(f"\nLISTING INVENTORY")
    lines.append("-" * 40)
    lines.append(f"  Available: {listings.get('available_count', 0)}")
    lines.append(f"  Under Contract: {listings.get('under_contract_count', 0)}")
    lines.append(
        f"  Total Available SF: {listings.get('total_available_sf', 0):,.0f}"
    )

    lines.append("\n" + "=" * 60)
    return "\n".join(lines)
