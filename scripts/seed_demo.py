#!/usr/bin/env python3
"""Create demo CRM data for local presentations (Tulsa industrial sample).

Run once after ``pip install -e .`` and copying ``.env.example`` → ``.env``.
Use ``--reset`` to delete the SQLite file and start clean.

Usage:
    python scripts/seed_demo.py
    python scripts/seed_demo.py --reset
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime, timedelta

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _SRC)

from cre_automation.env_support import (  # noqa: E402
    ensure_database_parent_dir,
    load_dotenv_from_project_root,
)
from cre_automation.models import (  # noqa: E402
    Activity,
    ActivityType,
    Contact,
    ContactType,
    Deal,
    DealStage,
    DealType,
    LeadScore,
    Property,
    PropertyStatus,
    PropertyType,
    init_db,
)

load_dotenv_from_project_root()


def seed(session) -> None:
    today = date.today()

    owner = Contact(
        first_name="James",
        last_name="Thornton",
        company="Thornton Industrial Holdings LLC",
        contact_type=ContactType.OWNER.value,
        email="j.thornton@example.com",
        phone="918-555-0100",
        lead_score=LeadScore.HOT.value,
        lead_source="Demo seed",
        last_contact_date=today - timedelta(days=5),
        next_follow_up=today,
        notes="Demo owner — use for AI cold outreach + property 1.",
    )
    tenant = Contact(
        first_name="Maria",
        last_name="Vasquez",
        company="Prairie Logistics LLC",
        contact_type=ContactType.TENANT.value,
        email="m.vasquez@example.com",
        phone="918-555-0200",
        lead_score=LeadScore.WARM.value,
        last_contact_date=today - timedelta(days=3),
        next_follow_up=today + timedelta(days=1),
        notes="Demo tenant — follow-up scheduled tomorrow.",
    )
    stale = Contact(
        first_name="Robert",
        last_name="Chen",
        company="Chen Manufacturing",
        contact_type=ContactType.BUYER.value,
        email="r.chen@example.com",
        lead_score=LeadScore.COLD.value,
        last_contact_date=today - timedelta(days=45),
        next_follow_up=today - timedelta(days=10),
        notes="Demo stale contact for daily report.",
    )
    session.add_all([owner, tenant, stale])
    session.flush()

    prop = Property(
        name="West Tulsa Industrial — Building A",
        address="4821 W 41st St",
        city="Tulsa",
        state="OK",
        zip_code="74107",
        submarket="West Tulsa/I-44 Corridor",
        property_type=PropertyType.WAREHOUSE.value,
        status=PropertyStatus.AVAILABLE.value,
        total_sf=85000,
        clear_height=28,
        dock_doors=12,
        year_built=2008,
        asking_price=4850000.0,
        owner_id=owner.id,
    )
    session.add(prop)
    session.flush()

    deal = Deal(
        name="Thornton — West Tulsa lease exploration",
        deal_type=DealType.LEASE.value,
        stage=DealStage.PROPERTY_TOUR.value,
        contact_id=owner.id,
        property_id=prop.id,
        deal_value=1200000.0,
        commission_rate=6.0,
        square_footage=85000,
        probability=0.45,
        expected_close_date=today + timedelta(days=60),
        notes="Demo active deal for weekly pipeline.",
    )
    session.add(deal)
    session.flush()

    session.add_all(
        [
            Activity(
                contact_id=owner.id,
                deal_id=deal.id,
                activity_type=ActivityType.CALL.value,
                subject="Initial qualification call",
                activity_date=datetime.combine(
                    today - timedelta(days=5), datetime.min.time()
                ),
            ),
            Activity(
                contact_id=owner.id,
                deal_id=deal.id,
                activity_type=ActivityType.TOUR.value,
                subject="Property tour scheduled",
                activity_date=datetime.combine(
                    today - timedelta(days=2), datetime.min.time()
                ),
            ),
        ]
    )
    session.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed demo CRM data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete the SQLite database file and recreate tables + demo data",
    )
    args = parser.parse_args()

    db_path = os.path.abspath(
        os.environ.get("CRE_DB_PATH", os.path.join(_ROOT, "data", "cre_automation.db"))
    )

    if args.reset and os.path.isfile(db_path):
        os.remove(db_path)
        print(f"Removed {db_path}")

    ensure_database_parent_dir(db_path)
    session = init_db(db_path)

    n = session.query(Contact).count()
    if n > 0 and not args.reset:
        print("Database already has contacts. Use --reset to replace with fresh demo data.")
        print("")
        print("Try:")
        print("  python scripts/daily_followups.py")
        print("  python scripts/weekly_report.py")
        print('  $env:CONTACT_ID="1"; python scripts/generate_draft.py')
        session.close()
        return 0

    seed(session)
    session.close()

    print("Demo data loaded.")
    print(f"  Database: {db_path}")
    print("  Contact #1 — James Thornton (owner, HOT, follow-up today)")
    print("  Property #1 — linked to owner (cold outreach demo)")
    print("")
    print("Next:")
    print("  python scripts/daily_followups.py")
    print("  python scripts/weekly_report.py")
    print('  $env:CONTACT_ID="1"; $env:DRAFT_TYPE="cold_outreach_owner"; python scripts/generate_draft.py')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
