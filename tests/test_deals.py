"""Comprehensive tests for the deals module.

Tests cover commission calculations, deal management, pipeline analytics,
and activity logging using an in-memory SQLite database.
"""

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
)
from cre_automation.deals import (
    calculate_lease_commission,
    calculate_sale_commission,
    apply_cooperation_split,
    estimate_deal_commission,
    create_deal,
    update_deal_stage,
    close_deal,
    get_active_deals,
    total_pipeline_value,
    weighted_pipeline_value,
    deals_by_stage,
    commission_forecast,
    ytd_closed_commission,
    annual_goal_progress,
    log_activity,
    get_deal_activities,
    get_recent_activities,
    STAGE_PROBABILITY,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def engine():
    """Create an in-memory SQLite engine and build all tables."""
    eng = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def session(engine):
    """Provide a transactional session scoped to each test."""
    Session = sessionmaker(bind=engine)
    sess = Session()
    yield sess
    sess.close()


@pytest.fixture
def sample_contact(session):
    """Create a sample industrial tenant contact in Tulsa."""
    contact = Contact(
        first_name="Mike",
        last_name="Harrison",
        company="Tulsa Industrial Supply Co.",
        contact_type=ContactType.TENANT.value,
        email="mharrison@tulsaindustrial.com",
        phone="918-555-0142",
        city="Tulsa",
        state="OK",
        zip_code="74107",
    )
    session.add(contact)
    session.commit()
    session.refresh(contact)
    return contact


@pytest.fixture
def second_contact(session):
    """Create a second contact for multi-deal scenarios."""
    contact = Contact(
        first_name="Janet",
        last_name="Reeves",
        company="CrossDock Logistics LLC",
        contact_type=ContactType.BUYER.value,
        email="jreeves@crossdock.com",
        phone="918-555-0288",
        city="Broken Arrow",
        state="OK",
        zip_code="74012",
    )
    session.add(contact)
    session.commit()
    session.refresh(contact)
    return contact


@pytest.fixture
def sample_property(session, sample_contact):
    """Create a sample industrial warehouse property."""
    prop = Property(
        name="Tulsa Port of Catoosa Warehouse A",
        address="2401 N Columbia Ave",
        city="Tulsa",
        state="OK",
        zip_code="74110",
        submarket="Tulsa Industrial Corridor",
        property_type=PropertyType.WAREHOUSE.value,
        status=PropertyStatus.AVAILABLE.value,
        total_sf=50000.0,
        warehouse_sf=45000.0,
        office_sf=5000.0,
        clear_height=28.0,
        dock_doors=6,
        drive_in_doors=2,
        year_built=2005,
        asking_price=2_000_000.0,
        asking_rent_sf=4.50,
        nnn_expenses_sf=1.25,
        owner_id=sample_contact.id,
    )
    session.add(prop)
    session.commit()
    session.refresh(prop)
    return prop


@pytest.fixture
def lease_deal(session, sample_contact, sample_property):
    """Create a lease deal in the proposal stage."""
    deal = Deal(
        name="Tulsa Industrial Supply - Warehouse A Lease",
        deal_type=DealType.LEASE.value,
        stage=DealStage.PROPOSAL.value,
        contact_id=sample_contact.id,
        property_id=sample_property.id,
        deal_value=100_000.0,
        commission_rate=6.0,
        lease_term_months=60,
        square_footage=50_000.0,
        price_per_sf=2.0,
        expected_close_date=date(date.today().year, 6, 30),
        probability=STAGE_PROBABILITY[DealStage.PROPOSAL],
        estimated_commission=18_000.0,
    )
    session.add(deal)
    session.commit()
    session.refresh(deal)
    return deal


@pytest.fixture
def sale_deal(session, second_contact, sample_property):
    """Create a sale deal in the negotiation stage."""
    deal = Deal(
        name="CrossDock Logistics - Warehouse A Purchase",
        deal_type=DealType.SALE.value,
        stage=DealStage.NEGOTIATION.value,
        contact_id=second_contact.id,
        property_id=sample_property.id,
        deal_value=2_000_000.0,
        commission_rate=4.0,
        square_footage=50_000.0,
        price_per_sf=40.0,
        expected_close_date=date(date.today().year, 9, 15),
        probability=STAGE_PROBABILITY[DealStage.NEGOTIATION],
        estimated_commission=80_000.0,
    )
    session.add(deal)
    session.commit()
    session.refresh(deal)
    return deal


@pytest.fixture
def closed_won_deal(session, sample_contact, sample_property):
    """Create a closed-won deal from earlier this year."""
    deal = Deal(
        name="Acme Manufacturing - Building B Sale",
        deal_type=DealType.SALE.value,
        stage=DealStage.CLOSED_WON.value,
        contact_id=sample_contact.id,
        property_id=sample_property.id,
        deal_value=1_500_000.0,
        commission_rate=4.0,
        estimated_commission=60_000.0,
        probability=1.0,
        actual_close_date=date(date.today().year, 2, 15),
    )
    session.add(deal)
    session.commit()
    session.refresh(deal)
    return deal


@pytest.fixture
def closed_lost_deal(session, second_contact):
    """Create a closed-lost deal."""
    deal = Deal(
        name="Riverside Cold Storage - Lost Opportunity",
        deal_type=DealType.LEASE.value,
        stage=DealStage.CLOSED_LOST.value,
        contact_id=second_contact.id,
        deal_value=120_000.0,
        estimated_commission=7_200.0,
        probability=0.0,
        actual_close_date=date(date.today().year, 1, 20),
    )
    session.add(deal)
    session.commit()
    session.refresh(deal)
    return deal


@pytest.fixture
def prospect_deal(session, second_contact):
    """Create a prospect-stage deal with a far-out expected close."""
    deal = Deal(
        name="Sand Springs Distribution Center Lease",
        deal_type=DealType.LEASE.value,
        stage=DealStage.PROSPECT.value,
        contact_id=second_contact.id,
        deal_value=200_000.0,
        commission_rate=6.0,
        lease_term_months=36,
        estimated_commission=18_000.0,
        probability=STAGE_PROBABILITY[DealStage.PROSPECT],
        expected_close_date=date(date.today().year, 12, 1),
    )
    session.add(deal)
    session.commit()
    session.refresh(deal)
    return deal


@pytest.fixture
def multiple_deals(lease_deal, sale_deal, closed_won_deal, closed_lost_deal, prospect_deal):
    """Ensure all deal fixtures are loaded for pipeline analytics tests."""
    return [lease_deal, sale_deal, closed_won_deal, closed_lost_deal, prospect_deal]


# ---------------------------------------------------------------------------
# Commission Calculator Tests
# ---------------------------------------------------------------------------

class TestCalculateLeaseCommission:

    def test_calculate_lease_commission_1_year(self):
        """1-year lease, $100,000/yr at default 6% = $6,000."""
        result = calculate_lease_commission(100_000, 1.0)
        assert result["year_1"] == 6_000.0
        assert result["years_2_5"] == 0.0
        assert result["years_6_plus"] == 0.0
        assert result["total_commission"] == 6_000.0
        assert result["total_lease_value"] == 100_000.0

    def test_calculate_lease_commission_5_year(self):
        """5-year lease: 6% yr1 ($6,000) + 3% yrs 2-5 ($12,000) = $18,000."""
        result = calculate_lease_commission(100_000, 5.0)
        assert result["year_1"] == 6_000.0
        assert result["years_2_5"] == 12_000.0
        assert result["years_6_plus"] == 0.0
        assert result["total_commission"] == 18_000.0
        assert result["total_lease_value"] == 500_000.0

    def test_calculate_lease_commission_10_year(self):
        """10-year lease with all three tiers.

        Year 1:   6% of $100,000 = $6,000
        Years 2-5: 3% of $100,000 * 4 = $12,000
        Years 6-10: 1.5% of $100,000 * 5 = $7,500
        Total = $25,500
        """
        result = calculate_lease_commission(100_000, 10.0)
        assert result["year_1"] == 6_000.0
        assert result["years_2_5"] == 12_000.0
        assert result["years_6_plus"] == 7_500.0
        assert result["total_commission"] == 25_500.0
        assert result["total_lease_value"] == 1_000_000.0

    def test_calculate_lease_commission_custom_rate(self):
        """Custom 5% rate scales tiers proportionally: 5% / 2.5% / 1.25%.

        5-year lease at $100,000/yr:
        Year 1:   5% of $100,000 = $5,000
        Years 2-5: 2.5% of $100,000 * 4 = $10,000
        Total = $15,000
        """
        result = calculate_lease_commission(100_000, 5.0, commission_rate=5.0)
        assert result["year_1"] == 5_000.0
        assert result["years_2_5"] == 10_000.0
        assert result["years_6_plus"] == 0.0
        assert result["total_commission"] == 15_000.0


class TestCalculateSaleCommission:

    def test_calculate_sale_commission(self):
        """$2,000,000 sale at default 4% = $80,000."""
        result = calculate_sale_commission(2_000_000)
        assert result["sale_price"] == 2_000_000.0
        assert result["commission_rate"] == 4.0
        assert result["total_commission"] == 80_000.0

    def test_calculate_sale_commission_custom_rate(self):
        """$2,000,000 sale at 3% = $60,000."""
        result = calculate_sale_commission(2_000_000, commission_rate=3.0)
        assert result["sale_price"] == 2_000_000.0
        assert result["commission_rate"] == 3.0
        assert result["total_commission"] == 60_000.0


class TestApplyCooperationSplit:

    def test_apply_cooperation_split_50_50(self):
        """Even 50/50 split of $80,000 = $40,000 each."""
        result = apply_cooperation_split(80_000, split_pct=50.0)
        assert result["gross_commission"] == 80_000.0
        assert result["our_share"] == 40_000.0
        assert result["coop_share"] == 40_000.0

    def test_apply_cooperation_split_60_40(self):
        """60/40 split of $80,000: our share $48,000, coop $32,000."""
        result = apply_cooperation_split(80_000, split_pct=60.0)
        assert result["gross_commission"] == 80_000.0
        assert result["our_share"] == 48_000.0
        assert result["coop_share"] == 32_000.0


class TestEstimateDealCommission:

    def test_estimate_deal_commission_lease(self, lease_deal):
        """Lease deal estimation uses tiered commission structure."""
        result = estimate_deal_commission(lease_deal)
        # 5-year lease at $100k/yr: 6000 + 12000 = 18000
        assert result["total_commission"] == 18_000.0
        assert result["representation"] == "single"
        assert result["our_share"] == 18_000.0
        assert result["coop_share"] == 0.0

    def test_estimate_deal_commission_sale(self, sale_deal):
        """Sale deal estimation uses flat rate."""
        result = estimate_deal_commission(sale_deal)
        assert result["total_commission"] == 80_000.0
        assert result["representation"] == "single"
        assert result["our_share"] == 80_000.0

    def test_estimate_deal_commission_coop(self, sale_deal):
        """Coop representation applies cooperation split."""
        result = estimate_deal_commission(
            sale_deal, representation="coop", coop_split_pct=50.0
        )
        assert result["total_commission"] == 80_000.0
        assert result["representation"] == "coop"
        assert result["our_share"] == 40_000.0
        assert result["coop_share"] == 40_000.0


# ---------------------------------------------------------------------------
# Deal Management Tests
# ---------------------------------------------------------------------------

class TestCreateDeal:

    def test_create_deal(self, session, sample_contact, sample_property):
        """Creates deal with correct defaults (prospect stage, probability)."""
        deal = create_deal(
            session,
            name="New Industrial Lease - 71st Street",
            deal_type=DealType.LEASE.value,
            contact_id=sample_contact.id,
            property_id=sample_property.id,
            notes="Initial inquiry from tenant rep.",
        )
        assert deal.id is not None
        assert deal.stage == DealStage.PROSPECT.value
        assert deal.probability == STAGE_PROBABILITY[DealStage.PROSPECT]
        assert deal.contact_id == sample_contact.id
        assert deal.property_id == sample_property.id

    def test_create_deal_auto_commission(self, session, sample_contact):
        """Auto-calculates estimated commission when deal_value is provided."""
        deal = create_deal(
            session,
            name="Sand Springs Warehouse Sale",
            deal_type=DealType.SALE.value,
            contact_id=sample_contact.id,
            deal_value=1_000_000.0,
            commission_rate=4.0,
        )
        # Sale at 4%: $1,000,000 * 0.04 = $40,000
        assert deal.estimated_commission == 40_000.0


class TestUpdateDealStage:

    def test_update_deal_stage_forward(self, session, lease_deal):
        """Valid forward transition from proposal to negotiation."""
        updated = update_deal_stage(
            session, lease_deal.id, DealStage.NEGOTIATION.value
        )
        assert updated.stage == DealStage.NEGOTIATION.value
        assert updated.probability == STAGE_PROBABILITY[DealStage.NEGOTIATION]

    def test_update_deal_stage_invalid(self, session, lease_deal):
        """Invalid backward transition (proposal -> prospect) raises ValueError."""
        with pytest.raises(ValueError, match="Invalid stage transition"):
            update_deal_stage(
                session, lease_deal.id, DealStage.PROSPECT.value
            )

    def test_update_deal_stage_from_closed(self, session, closed_won_deal):
        """Cannot transition from a closed stage."""
        with pytest.raises(ValueError, match="Invalid stage transition"):
            update_deal_stage(
                session, closed_won_deal.id, DealStage.NEGOTIATION.value
            )

    def test_update_deal_stage_to_closed_lost(self, session, lease_deal):
        """Any active stage can transition to closed_lost."""
        updated = update_deal_stage(
            session, lease_deal.id, DealStage.CLOSED_LOST.value
        )
        assert updated.stage == DealStage.CLOSED_LOST.value
        assert updated.probability == STAGE_PROBABILITY[DealStage.CLOSED_LOST]


class TestCloseDeal:

    def test_close_deal_won(self, session, lease_deal):
        """Closing as won sets actual_close_date and probability=1.0."""
        closed = close_deal(
            session,
            lease_deal.id,
            won=True,
            actual_close_date=date.today(),
            final_commission=18_500.0,
            notes="Signed lease agreement.",
        )
        assert closed.stage == DealStage.CLOSED_WON.value
        assert closed.probability == 1.0
        assert closed.actual_close_date == date.today()
        assert closed.estimated_commission == 18_500.0

    def test_close_deal_lost(self, session, sale_deal):
        """Closing as lost sets probability=0.0."""
        closed = close_deal(
            session,
            sale_deal.id,
            won=False,
            notes="Tenant chose competing property.",
        )
        assert closed.stage == DealStage.CLOSED_LOST.value
        assert closed.probability == 0.0
        assert closed.actual_close_date == date.today()


class TestGetActiveDeals:

    def test_get_active_deals(self, session, multiple_deals):
        """Only returns deals not in closed_won or closed_lost stages."""
        active = get_active_deals(session)
        active_stages = {d.stage for d in active}
        assert DealStage.CLOSED_WON.value not in active_stages
        assert DealStage.CLOSED_LOST.value not in active_stages
        # We have lease_deal (proposal), sale_deal (negotiation), prospect_deal (prospect)
        assert len(active) == 3


# ---------------------------------------------------------------------------
# Pipeline Analytics Tests
# ---------------------------------------------------------------------------

class TestPipelineAnalytics:

    def test_total_pipeline_value(self, session, multiple_deals):
        """Sum of estimated commissions for active deals only."""
        total = total_pipeline_value(session)
        # Active deals: lease_deal (18,000) + sale_deal (80,000) + prospect_deal (18,000)
        assert total == 116_000.0

    def test_weighted_pipeline_value(self, session, multiple_deals):
        """Commission * probability for active deals."""
        weighted = weighted_pipeline_value(session)
        # lease_deal: 18,000 * 0.50 = 9,000
        # sale_deal: 80,000 * 0.60 = 48,000
        # prospect_deal: 18,000 * 0.05 = 900
        expected = 9_000.0 + 48_000.0 + 900.0
        assert weighted == expected

    def test_deals_by_stage(self, session, multiple_deals):
        """Correct grouping of active deals by stage."""
        by_stage = deals_by_stage(session)
        assert DealStage.PROPOSAL.value in by_stage
        assert by_stage[DealStage.PROPOSAL.value]["count"] == 1
        assert by_stage[DealStage.PROPOSAL.value]["total_value"] == 18_000.0

        assert DealStage.NEGOTIATION.value in by_stage
        assert by_stage[DealStage.NEGOTIATION.value]["count"] == 1
        assert by_stage[DealStage.NEGOTIATION.value]["total_value"] == 80_000.0

        assert DealStage.PROSPECT.value in by_stage
        assert by_stage[DealStage.PROSPECT.value]["count"] == 1

        # Closed stages should not appear
        assert DealStage.CLOSED_WON.value not in by_stage
        assert DealStage.CLOSED_LOST.value not in by_stage

    def test_commission_forecast(self, session, multiple_deals):
        """Monthly and quarterly forecasting for active deals in current year."""
        current_year = date.today().year
        forecast = commission_forecast(session, year=current_year)

        assert "monthly" in forecast
        assert "quarterly" in forecast

        # lease_deal closes June: 18,000 * 0.50 = 9,000
        june_key = f"{current_year}-06"
        assert june_key in forecast["monthly"]
        assert forecast["monthly"][june_key] == 9_000.0

        # sale_deal closes September: 80,000 * 0.60 = 48,000
        sept_key = f"{current_year}-09"
        assert sept_key in forecast["monthly"]
        assert forecast["monthly"][sept_key] == 48_000.0

        # Q2 should contain June forecast
        q2_key = f"{current_year}-Q2"
        assert q2_key in forecast["quarterly"]
        assert forecast["quarterly"][q2_key] == 9_000.0

        # Q3 should contain September forecast
        q3_key = f"{current_year}-Q3"
        assert q3_key in forecast["quarterly"]
        assert forecast["quarterly"][q3_key] == 48_000.0

    def test_ytd_closed_commission(self, session, multiple_deals):
        """Only counts closed_won deals in current year."""
        current_year = date.today().year
        ytd = ytd_closed_commission(session, year=current_year)
        # Only closed_won_deal: $60,000 (closed_lost_deal is excluded)
        assert ytd == 60_000.0

    def test_annual_goal_progress(self, session, multiple_deals):
        """$1M goal tracking with closed and weighted pipeline."""
        current_year = date.today().year
        progress = annual_goal_progress(session, goal=1_000_000.0, year=current_year)

        assert progress["goal"] == 1_000_000.0
        assert progress["closed"] == 60_000.0
        assert progress["remaining"] == 940_000.0
        assert progress["percent_complete"] == 6.0

        # Weighted pipeline: deals closing this year
        # lease_deal: 18,000 * 0.50 = 9,000 (June)
        # sale_deal: 80,000 * 0.60 = 48,000 (September)
        # prospect_deal: 18,000 * 0.05 = 900 (December)
        assert progress["weighted_pipeline"] == 57_900.0


# ---------------------------------------------------------------------------
# Activity Logging Tests
# ---------------------------------------------------------------------------

class TestActivityLogging:

    def test_log_activity(self, session, lease_deal):
        """Creates activity linked to deal with correct attributes."""
        activity = log_activity(
            session,
            deal_id=lease_deal.id,
            activity_type=ActivityType.TOUR.value,
            subject="Property tour - Warehouse A",
            description="Walked 50,000 SF warehouse with tenant; interested in dock configuration.",
        )
        assert activity.id is not None
        assert activity.deal_id == lease_deal.id
        assert activity.contact_id == lease_deal.contact_id
        assert activity.activity_type == ActivityType.TOUR.value
        assert activity.subject == "Property tour - Warehouse A"

    def test_get_deal_activities(self, session, lease_deal):
        """Returns activities for a specific deal in reverse chronological order."""
        # Log multiple activities
        log_activity(
            session,
            deal_id=lease_deal.id,
            activity_type=ActivityType.CALL.value,
            subject="Initial discovery call",
            activity_date=datetime(2026, 1, 10, 9, 0),
        )
        log_activity(
            session,
            deal_id=lease_deal.id,
            activity_type=ActivityType.TOUR.value,
            subject="Site tour",
            activity_date=datetime(2026, 1, 15, 14, 0),
        )
        log_activity(
            session,
            deal_id=lease_deal.id,
            activity_type=ActivityType.PROPOSAL_SENT.value,
            subject="LOI submitted",
            activity_date=datetime(2026, 2, 1, 10, 0),
        )

        activities = get_deal_activities(session, lease_deal.id)
        assert len(activities) == 3
        # Newest first
        assert activities[0].subject == "LOI submitted"
        assert activities[-1].subject == "Initial discovery call"

    def test_get_recent_activities(self, session, lease_deal, sale_deal):
        """Returns recent activities across all deals."""
        log_activity(
            session,
            deal_id=lease_deal.id,
            activity_type=ActivityType.CALL.value,
            subject="Lease follow-up call",
            activity_date=datetime(2026, 2, 20, 10, 0),
        )
        log_activity(
            session,
            deal_id=sale_deal.id,
            activity_type=ActivityType.MEETING.value,
            subject="Purchase negotiation meeting",
            activity_date=datetime(2026, 2, 25, 14, 0),
        )

        recent = get_recent_activities(session, limit=10)
        assert len(recent) == 2
        # Newest first
        assert recent[0].subject == "Purchase negotiation meeting"
        assert recent[1].subject == "Lease follow-up call"
        # Activities span different deals
        deal_ids = {a.deal_id for a in recent}
        assert lease_deal.id in deal_ids
        assert sale_deal.id in deal_ids
