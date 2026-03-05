"""Tests for the reporting module."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from cre_automation.models import (
    Base,
    Contact,
    Property,
    Deal,
    Activity,
    ContactType,
    PropertyType,
    PropertyStatus,
    DealStage,
    DealType,
    ActivityType,
    LeadScore,
)
from cre_automation.reporting import (
    get_activity_summary,
    get_pipeline_report,
    get_commission_ytd,
    get_contact_health_report,
    get_listing_inventory,
    generate_weekly_report,
    format_report_text,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()

    today = date.today()

    # Contacts
    c1 = Contact(
        first_name="John",
        last_name="Smith",
        company="Smith Industries",
        contact_type=ContactType.OWNER.value,
        email="john@smith.com",
        phone="918-555-0001",
        lead_score=LeadScore.HOT.value,
        last_contact_date=today - timedelta(days=2),
        next_follow_up=today - timedelta(days=1),  # overdue
        is_active=True,
    )
    c2 = Contact(
        first_name="Jane",
        last_name="Doe",
        company="Doe Logistics",
        contact_type=ContactType.BUYER.value,
        lead_score=LeadScore.WARM.value,
        last_contact_date=today - timedelta(days=45),
        is_active=True,
    )
    c3 = Contact(
        first_name="Bob",
        last_name="Wilson",
        company="Wilson Mfg",
        contact_type=ContactType.TENANT.value,
        lead_score=LeadScore.COLD.value,
        last_contact_date=today - timedelta(days=100),
        is_active=True,
    )
    c4 = Contact(
        first_name="Alice",
        last_name="Brown",
        contact_type=ContactType.OTHER.value,
        is_active=True,
    )
    s.add_all([c1, c2, c3, c4])
    s.flush()

    # Properties
    p1 = Property(
        name="Industrial Park A",
        address="123 Industrial Blvd",
        property_type=PropertyType.WAREHOUSE.value,
        status=PropertyStatus.AVAILABLE.value,
        total_sf=50000,
        asking_price=2500000,
        asking_rent_sf=5.50,
        nnn_expenses_sf=2.00,
        noi=200000,
        listing_date=today - timedelta(days=30),
        owner_id=c1.id,
    )
    p2 = Property(
        name="Distribution Center B",
        address="456 Logistics Way",
        property_type=PropertyType.DISTRIBUTION.value,
        status=PropertyStatus.UNDER_CONTRACT.value,
        total_sf=100000,
        asking_price=5000000,
        listing_date=today - timedelta(days=60),
    )
    s.add_all([p1, p2])
    s.flush()

    # Deals
    d1 = Deal(
        name="Smith Warehouse Sale",
        deal_type=DealType.SALE.value,
        stage=DealStage.NEGOTIATION.value,
        contact_id=c1.id,
        property_id=p1.id,
        deal_value=2500000,
        commission_rate=4.0,
        estimated_commission=100000,
        probability=0.6,
        expected_close_date=today + timedelta(days=20),
    )
    d2 = Deal(
        name="Doe Logistics Lease",
        deal_type=DealType.LEASE.value,
        stage=DealStage.PROPOSAL.value,
        contact_id=c2.id,
        deal_value=500000,
        estimated_commission=30000,
        probability=0.5,
        expected_close_date=today + timedelta(days=45),
    )
    d3 = Deal(
        name="Closed Sale Q1",
        deal_type=DealType.SALE.value,
        stage=DealStage.CLOSED_WON.value,
        contact_id=c1.id,
        deal_value=3000000,
        estimated_commission=120000,
        probability=1.0,
        actual_close_date=date(today.year, 1, 15),
    )
    s.add_all([d1, d2, d3])
    s.flush()

    # Activities
    a1 = Activity(
        activity_type=ActivityType.CALL.value,
        subject="Cold call to Smith",
        contact_id=c1.id,
        deal_id=d1.id,
        activity_date=datetime.now() - timedelta(days=1),
    )
    a2 = Activity(
        activity_type=ActivityType.TOUR.value,
        subject="Property tour with Doe",
        contact_id=c2.id,
        deal_id=d2.id,
        activity_date=datetime.now() - timedelta(days=3),
    )
    a3 = Activity(
        activity_type=ActivityType.EMAIL.value,
        subject="Follow-up email",
        contact_id=c1.id,
        activity_date=datetime.now() - timedelta(days=10),
    )
    s.add_all([a1, a2, a3])
    s.commit()

    yield s
    s.close()


class TestActivitySummary:
    def test_all_activities_in_range(self, session):
        result = get_activity_summary(
            session,
            start_date=date.today() - timedelta(days=30),
            end_date=date.today(),
        )
        assert result["total_activities"] == 3
        assert "call" in result["by_type"]
        assert "tour" in result["by_type"]

    def test_narrow_date_range(self, session):
        result = get_activity_summary(
            session,
            start_date=date.today() - timedelta(days=2),
            end_date=date.today(),
        )
        assert result["total_activities"] >= 1

    def test_no_activities(self, session):
        result = get_activity_summary(
            session,
            start_date=date(2020, 1, 1),
            end_date=date(2020, 1, 2),
        )
        assert result["total_activities"] == 0

    def test_default_date_range(self, session):
        result = get_activity_summary(session)
        assert "start_date" in result
        assert "end_date" in result


class TestPipelineReport:
    def test_pipeline_report_structure(self, session):
        result = get_pipeline_report(session)
        assert "total_active_deals" in result
        assert "total_pipeline_value" in result
        assert "weighted_pipeline_value" in result
        assert "by_stage" in result

    def test_active_deals_count(self, session):
        result = get_pipeline_report(session)
        assert result["total_active_deals"] == 2  # d1 and d2 (d3 is closed)

    def test_pipeline_value(self, session):
        result = get_pipeline_report(session)
        assert result["total_pipeline_value"] == 130000.0  # 100k + 30k

    def test_weighted_value(self, session):
        result = get_pipeline_report(session)
        # 100000*0.6 + 30000*0.5 = 60000 + 15000 = 75000
        assert result["weighted_pipeline_value"] == 75000.0

    def test_closed_deals_excluded(self, session):
        result = get_pipeline_report(session)
        stages = result["by_stage"]
        assert DealStage.CLOSED_WON.value not in stages


class TestCommissionYTD:
    def test_ytd_commission(self, session):
        result = get_commission_ytd(session)
        assert result["total_commission"] == 120000.0
        assert result["closed_deals"] == 1

    def test_annual_goal(self, session):
        result = get_commission_ytd(session)
        assert result["annual_goal"] == 1000000.0
        assert result["progress_percent"] == 12.0

    def test_remaining(self, session):
        result = get_commission_ytd(session)
        assert result["remaining"] == 880000.0

    def test_wrong_year(self, session):
        result = get_commission_ytd(session, year=2020)
        assert result["total_commission"] == 0
        assert result["closed_deals"] == 0


class TestContactHealthReport:
    def test_total_contacts(self, session):
        result = get_contact_health_report(session)
        assert result["total_active_contacts"] == 4

    def test_stale_contacts(self, session):
        result = get_contact_health_report(session)
        # c2 is 45 days, c3 is 100 days
        assert len(result["stale_30_days"]) >= 1  # c2 at 45 days
        assert len(result["stale_90_days"]) >= 1  # c3 at 100 days

    def test_overdue_followups(self, session):
        result = get_contact_health_report(session)
        assert len(result["overdue_followups"]) >= 1

    def test_by_lead_score(self, session):
        result = get_contact_health_report(session)
        assert result["by_lead_score"]["hot"] >= 1


class TestListingInventory:
    def test_available_count(self, session):
        result = get_listing_inventory(session)
        assert result["available_count"] == 1

    def test_under_contract_count(self, session):
        result = get_listing_inventory(session)
        assert result["under_contract_count"] == 1

    def test_total_available_sf(self, session):
        result = get_listing_inventory(session)
        assert result["total_available_sf"] == 50000

    def test_listing_details(self, session):
        result = get_listing_inventory(session)
        listing = result["available_listings"][0]
        assert listing["name"] == "Industrial Park A"
        assert listing["total_sf"] == 50000


class TestWeeklyReport:
    def test_weekly_report_structure(self, session):
        result = generate_weekly_report(session)
        assert result["report_type"] == "weekly"
        assert "activity_summary" in result
        assert "pipeline" in result
        assert "ytd_commission" in result
        assert "contact_health" in result
        assert "listings" in result

    def test_format_report_text(self, session):
        report = generate_weekly_report(session)
        text = format_report_text(report)
        assert "CRE AUTOMATION" in text
        assert "ACTIVITY SUMMARY" in text
        assert "PIPELINE" in text
        assert "YTD COMMISSION" in text
        assert "CONTACT HEALTH" in text
        assert "LISTING INVENTORY" in text

    def test_format_report_contains_numbers(self, session):
        report = generate_weekly_report(session)
        text = format_report_text(report)
        assert "$" in text  # Should contain dollar amounts
