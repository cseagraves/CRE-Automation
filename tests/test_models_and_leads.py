"""Comprehensive tests for the CRE Automation models and leads modules.

Uses an in-memory SQLite database with realistic industrial CRE data
for Tulsa, OK.
"""

from datetime import date, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from cre_automation.models import (
    Activity,
    ActivityType,
    Base,
    CommApprovalStatus,
    Communication,
    CompSale,
    Contact,
    ContactType,
    Deal,
    DealStage,
    DealType,
    LeadScore,
    MarketSnapshot,
    Property,
    PropertyStatus,
    PropertyType,
    create_tables,
    get_session,
    init_db,
)
from cre_automation.leads import (
    HOT_THRESHOLD,
    WARM_THRESHOLD,
    classify_lead_score,
    compute_lead_score,
    generate_daily_follow_up_list,
    get_contacts_needing_follow_up,
    get_deals_by_stage,
    get_deals_closing_soon,
    get_hot_leads,
    get_stale_contacts,
    get_total_pipeline_value,
    get_weighted_pipeline_value,
    prioritize_leads,
    schedule_follow_up,
    score_and_update_contact,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def engine():
    """Create an in-memory SQLite engine with all tables."""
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
def populated_session(session):
    """Session populated with realistic Tulsa industrial CRE test data.

    Creates 6 contacts, 3 properties, 5 deals, activities, and
    communications -- with varied follow-up dates and contact recency.
    """
    today = date.today()

    # --- Contacts ---
    c_owner = Contact(
        first_name="Bob",
        last_name="Reynolds",
        company="Reynolds Industrial Holdings",
        contact_type=ContactType.OWNER.value,
        email="bob@reynoldsind.com",
        phone="918-555-0101",
        city="Tulsa",
        state="OK",
        zip_code="74107",
        last_contact_date=today - timedelta(days=2),
        next_follow_up=today - timedelta(days=1),  # past due
        lead_score=LeadScore.HOT.value,
        is_active=True,
    )
    c_buyer = Contact(
        first_name="Angela",
        last_name="Martinez",
        company="Midwest Logistics Partners",
        contact_type=ContactType.BUYER.value,
        email="angela@midwestlogistics.com",
        phone="918-555-0202",
        city="Tulsa",
        state="OK",
        zip_code="74116",
        last_contact_date=today - timedelta(days=5),
        next_follow_up=today,  # due today
        lead_score=LeadScore.WARM.value,
        is_active=True,
    )
    c_tenant = Contact(
        first_name="Marcus",
        last_name="Johnson",
        company="JM Fabrication LLC",
        contact_type=ContactType.TENANT.value,
        email="marcus@jmfab.com",
        phone="918-555-0303",
        city="Broken Arrow",
        state="OK",
        zip_code="74012",
        last_contact_date=today - timedelta(days=30),
        next_follow_up=today + timedelta(days=3),  # upcoming
        lead_score=LeadScore.COLD.value,
        is_active=True,
    )
    c_investor = Contact(
        first_name="Diana",
        last_name="Chen",
        company="Heartland Capital Group",
        contact_type=ContactType.INVESTOR.value,
        email="diana@heartlandcap.com",
        phone="918-555-0404",
        city="Tulsa",
        state="OK",
        zip_code="74103",
        last_contact_date=today - timedelta(days=90),
        next_follow_up=None,  # no follow-up scheduled
        lead_score=LeadScore.COLD.value,
        is_active=True,
    )
    c_developer = Contact(
        first_name="Travis",
        last_name="Whitfield",
        company="Whitfield Development Co.",
        contact_type=ContactType.DEVELOPER.value,
        email="travis@whitfielddev.com",
        phone="918-555-0505",
        city="Tulsa",
        state="OK",
        zip_code="74145",
        last_contact_date=None,  # never contacted
        next_follow_up=today + timedelta(days=30),  # far future
        lead_score=LeadScore.COLD.value,
        is_active=True,
    )
    c_inactive = Contact(
        first_name="Larry",
        last_name="Simmons",
        company="Old Industrial LLC",
        contact_type=ContactType.SELLER.value,
        email="larry@oldindustrial.com",
        phone="918-555-0606",
        city="Tulsa",
        state="OK",
        zip_code="74110",
        last_contact_date=today - timedelta(days=180),
        next_follow_up=today - timedelta(days=30),
        lead_score=LeadScore.COLD.value,
        is_active=False,
    )

    session.add_all([c_owner, c_buyer, c_tenant, c_investor, c_developer, c_inactive])
    session.flush()

    # --- Properties ---
    p_warehouse = Property(
        name="Tulsa Industrial Corridor Warehouse",
        address="4501 N Mingo Rd",
        city="Tulsa",
        state="OK",
        zip_code="74116",
        submarket="Tulsa Industrial Corridor",
        property_type=PropertyType.WAREHOUSE.value,
        status=PropertyStatus.AVAILABLE.value,
        total_sf=120000.0,
        office_sf=5000.0,
        warehouse_sf=115000.0,
        land_acres=8.5,
        clear_height=32.0,
        dock_doors=12,
        drive_in_doors=2,
        year_built=2005,
        zoning="IL",
        rail_served=True,
        sprinklered=True,
        asking_price=7200000.0,
        asking_rent_sf=4.50,
        nnn_expenses_sf=1.75,
        noi=540000.0,
        owner_id=c_owner.id,
    )
    p_distribution = Property(
        name="Broken Arrow Distribution Center",
        address="2200 W Albany St",
        city="Broken Arrow",
        state="OK",
        zip_code="74012",
        submarket="Broken Arrow",
        property_type=PropertyType.DISTRIBUTION.value,
        status=PropertyStatus.UNDER_CONTRACT.value,
        total_sf=250000.0,
        office_sf=15000.0,
        warehouse_sf=235000.0,
        land_acres=18.0,
        clear_height=36.0,
        dock_doors=30,
        drive_in_doors=4,
        year_built=2018,
        zoning="IH",
        rail_served=False,
        sprinklered=True,
        asking_price=18750000.0,
        asking_rent_sf=5.25,
        nnn_expenses_sf=2.00,
        noi=1312500.0,
        owner_id=c_owner.id,
    )
    p_manufacturing = Property(
        name="Tulsa Manufacturing Facility",
        address="8900 E Pine St",
        city="Tulsa",
        state="OK",
        zip_code="74115",
        submarket="Tulsa Industrial Corridor",
        property_type=PropertyType.MANUFACTURING.value,
        status=PropertyStatus.AVAILABLE.value,
        total_sf=80000.0,
        office_sf=10000.0,
        warehouse_sf=70000.0,
        land_acres=5.0,
        clear_height=24.0,
        dock_doors=6,
        drive_in_doors=3,
        year_built=1998,
        zoning="IM",
        power_amps=2000,
        rail_served=True,
        sprinklered=True,
        asking_price=4000000.0,
        asking_rent_sf=3.75,
        nnn_expenses_sf=1.50,
        noi=300000.0,
        owner_id=c_owner.id,
    )

    session.add_all([p_warehouse, p_distribution, p_manufacturing])
    session.flush()

    # --- Deals ---
    d_prospect = Deal(
        name="JM Fab Warehouse Lease",
        deal_type=DealType.LEASE.value,
        stage=DealStage.PROSPECT.value,
        contact_id=c_tenant.id,
        property_id=p_warehouse.id,
        deal_value=270000.0,
        commission_rate=4.0,
        lease_term_months=60,
        square_footage=50000.0,
        price_per_sf=4.50,
        expected_close_date=today + timedelta(days=90),
        probability=0.10,
    )
    d_negotiation = Deal(
        name="Midwest Logistics Acquisition",
        deal_type=DealType.SALE.value,
        stage=DealStage.NEGOTIATION.value,
        contact_id=c_buyer.id,
        property_id=p_distribution.id,
        deal_value=18750000.0,
        commission_rate=3.0,
        estimated_commission=562500.0,
        square_footage=250000.0,
        price_per_sf=75.0,
        expected_close_date=today + timedelta(days=20),
        probability=0.60,
    )
    d_closing = Deal(
        name="Reynolds Manufacturing Sale",
        deal_type=DealType.SALE.value,
        stage=DealStage.CLOSING.value,
        contact_id=c_owner.id,
        property_id=p_manufacturing.id,
        deal_value=4000000.0,
        commission_rate=5.0,
        estimated_commission=200000.0,
        square_footage=80000.0,
        price_per_sf=50.0,
        expected_close_date=today + timedelta(days=7),
        probability=0.90,
    )
    d_closed_lost = Deal(
        name="Chen Investment Package (Lost)",
        deal_type=DealType.SALE.value,
        stage=DealStage.CLOSED_LOST.value,
        contact_id=c_investor.id,
        property_id=p_warehouse.id,
        deal_value=7200000.0,
        commission_rate=3.0,
        estimated_commission=216000.0,
        expected_close_date=today - timedelta(days=30),
        probability=0.0,
    )
    d_due_diligence = Deal(
        name="Heartland Capital Portfolio Buy",
        deal_type=DealType.SALE.value,
        stage=DealStage.DUE_DILIGENCE.value,
        contact_id=c_investor.id,
        property_id=p_distribution.id,
        deal_value=18750000.0,
        commission_rate=2.5,
        estimated_commission=468750.0,
        expected_close_date=today + timedelta(days=45),
        probability=0.75,
    )

    session.add_all([d_prospect, d_negotiation, d_closing, d_closed_lost, d_due_diligence])
    session.flush()

    # --- Activities ---
    # Give c_owner many activities (high engagement)
    for i in range(12):
        session.add(Activity(
            activity_type=ActivityType.CALL.value,
            subject=f"Call with Bob Reynolds #{i+1}",
            contact_id=c_owner.id,
            activity_date=datetime.utcnow() - timedelta(days=i * 3),
        ))

    # Give c_buyer some activities
    for i in range(6):
        session.add(Activity(
            activity_type=ActivityType.MEETING.value,
            subject=f"Meeting with Angela Martinez #{i+1}",
            contact_id=c_buyer.id,
            activity_date=datetime.utcnow() - timedelta(days=i * 5),
        ))

    # Give c_tenant 1 activity
    session.add(Activity(
        activity_type=ActivityType.EMAIL.value,
        subject="Initial inquiry from JM Fabrication",
        contact_id=c_tenant.id,
        activity_date=datetime.utcnow() - timedelta(days=30),
    ))

    # Give c_investor 2 activities
    session.add(Activity(
        activity_type=ActivityType.TOUR.value,
        subject="Property tour with Diana Chen",
        contact_id=c_investor.id,
        activity_date=datetime.utcnow() - timedelta(days=90),
    ))
    session.add(Activity(
        activity_type=ActivityType.PROPOSAL_SENT.value,
        subject="Investment proposal sent to Diana Chen",
        contact_id=c_investor.id,
        activity_date=datetime.utcnow() - timedelta(days=85),
    ))

    # c_developer has 0 activities

    session.commit()

    # Stash references for easy access in tests
    session.test_data = {
        "contacts": {
            "owner": c_owner,
            "buyer": c_buyer,
            "tenant": c_tenant,
            "investor": c_investor,
            "developer": c_developer,
            "inactive": c_inactive,
        },
        "properties": {
            "warehouse": p_warehouse,
            "distribution": p_distribution,
            "manufacturing": p_manufacturing,
        },
        "deals": {
            "prospect": d_prospect,
            "negotiation": d_negotiation,
            "closing": d_closing,
            "closed_lost": d_closed_lost,
            "due_diligence": d_due_diligence,
        },
    }

    return session


# =========================================================================
# MODELS TESTS
# =========================================================================


class TestInitDb:
    """Test database initialization via init_db and create_tables."""

    def test_init_db_creates_all_tables(self):
        """init_db should create every table defined in the metadata."""
        engine = create_engine("sqlite:///:memory:", echo=False)
        create_tables(engine)
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())
        expected = {
            "contacts",
            "properties",
            "deals",
            "activities",
            "communications",
            "comp_sales",
            "market_snapshots",
        }
        assert expected.issubset(table_names)

    def test_init_db_returns_session(self, tmp_path):
        """init_db should return a usable Session."""
        db_path = str(tmp_path / "test_init.db")
        sess = init_db(db_path)
        assert sess is not None
        # Should be able to query without error
        assert sess.query(Contact).count() == 0
        sess.close()


class TestContactModel:
    """Tests for the Contact model."""

    def test_create_contact_owner(self, session):
        c = Contact(
            first_name="Test",
            last_name="Owner",
            contact_type=ContactType.OWNER.value,
        )
        session.add(c)
        session.flush()
        assert c.id is not None
        assert c.contact_type == "owner"

    def test_create_contact_buyer(self, session):
        c = Contact(
            first_name="Test",
            last_name="Buyer",
            contact_type=ContactType.BUYER.value,
        )
        session.add(c)
        session.flush()
        assert c.contact_type == "buyer"

    def test_create_contact_tenant(self, session):
        c = Contact(
            first_name="Test",
            last_name="Tenant",
            contact_type=ContactType.TENANT.value,
        )
        session.add(c)
        session.flush()
        assert c.contact_type == "tenant"

    def test_create_contact_seller(self, session):
        c = Contact(
            first_name="Test",
            last_name="Seller",
            contact_type=ContactType.SELLER.value,
        )
        session.add(c)
        session.flush()
        assert c.contact_type == "seller"

    def test_create_contact_investor(self, session):
        c = Contact(
            first_name="Test",
            last_name="Investor",
            contact_type=ContactType.INVESTOR.value,
        )
        session.add(c)
        session.flush()
        assert c.contact_type == "investor"

    def test_create_contact_developer(self, session):
        c = Contact(
            first_name="Test",
            last_name="Developer",
            contact_type=ContactType.DEVELOPER.value,
        )
        session.add(c)
        session.flush()
        assert c.contact_type == "developer"

    def test_create_contact_other(self, session):
        c = Contact(
            first_name="Test",
            last_name="Other",
            contact_type=ContactType.OTHER.value,
        )
        session.add(c)
        session.flush()
        assert c.contact_type == "other"

    def test_full_name_property(self, session):
        c = Contact(first_name="Bob", last_name="Reynolds", contact_type=ContactType.OWNER.value)
        assert c.full_name == "Bob Reynolds"

    def test_full_name_preserves_spacing(self, session):
        c = Contact(first_name="Mary Jane", last_name="Watson", contact_type=ContactType.OTHER.value)
        assert c.full_name == "Mary Jane Watson"

    def test_days_since_contact_recent(self):
        c = Contact(
            first_name="X",
            last_name="Y",
            contact_type=ContactType.OTHER.value,
            last_contact_date=date.today() - timedelta(days=5),
        )
        assert c.days_since_contact() == 5

    def test_days_since_contact_today(self):
        c = Contact(
            first_name="X",
            last_name="Y",
            contact_type=ContactType.OTHER.value,
            last_contact_date=date.today(),
        )
        assert c.days_since_contact() == 0

    def test_days_since_contact_none(self):
        c = Contact(
            first_name="X",
            last_name="Y",
            contact_type=ContactType.OTHER.value,
            last_contact_date=None,
        )
        assert c.days_since_contact() is None

    def test_default_values(self, session):
        c = Contact(first_name="Defaults", last_name="Test", contact_type=ContactType.OTHER.value)
        session.add(c)
        session.flush()
        assert c.city == "Tulsa"
        assert c.state == "OK"
        assert c.is_active is True
        assert c.lead_score == LeadScore.COLD.value


class TestPropertyModel:
    """Tests for the Property model."""

    def test_create_warehouse(self, populated_session):
        p = populated_session.test_data["properties"]["warehouse"]
        assert p.id is not None
        assert p.property_type == PropertyType.WAREHOUSE.value
        assert p.total_sf == 120000.0

    def test_create_distribution(self, populated_session):
        p = populated_session.test_data["properties"]["distribution"]
        assert p.property_type == PropertyType.DISTRIBUTION.value
        assert p.dock_doors == 30

    def test_create_manufacturing(self, populated_session):
        p = populated_session.test_data["properties"]["manufacturing"]
        assert p.property_type == PropertyType.MANUFACTURING.value
        assert p.power_amps == 2000

    def test_price_per_sf(self, populated_session):
        p = populated_session.test_data["properties"]["warehouse"]
        expected = round(7200000.0 / 120000.0, 2)
        assert p.price_per_sf == expected  # 60.0

    def test_price_per_sf_no_price(self, session):
        p = Property(
            name="Empty",
            address="123 Main",
            property_type=PropertyType.WAREHOUSE.value,
            total_sf=50000.0,
            asking_price=None,
        )
        assert p.price_per_sf is None

    def test_price_per_sf_zero_sf(self, session):
        p = Property(
            name="Zero SF",
            address="123 Main",
            property_type=PropertyType.WAREHOUSE.value,
            total_sf=0,
            asking_price=1000000.0,
        )
        assert p.price_per_sf is None

    def test_calculate_cap_rate(self, populated_session):
        p = populated_session.test_data["properties"]["warehouse"]
        expected = round((540000.0 / 7200000.0) * 100, 2)  # 7.5
        assert p.calculate_cap_rate() == expected

    def test_calculate_cap_rate_no_noi(self, session):
        p = Property(
            name="No NOI",
            address="123 Main",
            property_type=PropertyType.WAREHOUSE.value,
            asking_price=5000000.0,
            noi=None,
        )
        assert p.calculate_cap_rate() is None

    def test_calculate_cap_rate_zero_price(self, session):
        p = Property(
            name="Zero Price",
            address="123 Main",
            property_type=PropertyType.WAREHOUSE.value,
            asking_price=0,
            noi=100000.0,
        )
        assert p.calculate_cap_rate() is None

    def test_gross_rent(self, populated_session):
        p = populated_session.test_data["properties"]["warehouse"]
        expected = round(4.50 + 1.75, 2)  # 6.25
        assert p.gross_rent == expected

    def test_gross_rent_no_expenses(self, session):
        p = Property(
            name="No NNN",
            address="123 Main",
            property_type=PropertyType.WAREHOUSE.value,
            asking_rent_sf=5.00,
            nnn_expenses_sf=None,
        )
        assert p.gross_rent is None

    def test_gross_rent_no_rent(self, session):
        p = Property(
            name="No Rent",
            address="123 Main",
            property_type=PropertyType.WAREHOUSE.value,
            asking_rent_sf=None,
            nnn_expenses_sf=2.00,
        )
        assert p.gross_rent is None


class TestDealModel:
    """Tests for the Deal model."""

    def test_create_deal(self, populated_session):
        d = populated_session.test_data["deals"]["negotiation"]
        assert d.id is not None
        assert d.deal_type == DealType.SALE.value
        assert d.stage == DealStage.NEGOTIATION.value

    def test_calculate_commission(self, populated_session):
        d = populated_session.test_data["deals"]["negotiation"]
        expected = round(18750000.0 * (3.0 / 100), 2)  # 562500.0
        assert d.calculate_commission() == expected

    def test_calculate_commission_no_value(self, session):
        d = Deal(
            name="No value",
            deal_type=DealType.LEASE.value,
            stage=DealStage.PROSPECT.value,
            deal_value=None,
            commission_rate=5.0,
        )
        assert d.calculate_commission() is None

    def test_calculate_commission_no_rate(self, session):
        d = Deal(
            name="No rate",
            deal_type=DealType.LEASE.value,
            stage=DealStage.PROSPECT.value,
            deal_value=1000000.0,
            commission_rate=None,
        )
        assert d.calculate_commission() is None

    def test_weighted_value_with_estimated(self, populated_session):
        d = populated_session.test_data["deals"]["closing"]
        # estimated_commission=200000, probability=0.90
        expected = round(200000.0 * 0.90, 2)  # 180000.0
        assert d.weighted_value == expected

    def test_weighted_value_falls_back_to_calculated(self, session):
        d = Deal(
            name="Fallback",
            deal_type=DealType.SALE.value,
            stage=DealStage.PROPOSAL.value,
            deal_value=2000000.0,
            commission_rate=4.0,
            estimated_commission=None,
            probability=0.50,
        )
        # calculate_commission = 2000000 * 0.04 = 80000
        expected = round(80000.0 * 0.50, 2)  # 40000.0
        assert d.weighted_value == expected

    def test_weighted_value_zero_probability(self, session):
        d = Deal(
            name="Zero prob",
            deal_type=DealType.SALE.value,
            stage=DealStage.PROSPECT.value,
            deal_value=5000000.0,
            commission_rate=3.0,
            estimated_commission=150000.0,
            probability=0.0,
        )
        assert d.weighted_value == 0.0

    def test_weighted_value_no_commission_data(self, session):
        d = Deal(
            name="Nothing",
            deal_type=DealType.SALE.value,
            stage=DealStage.PROSPECT.value,
            deal_value=None,
            commission_rate=None,
            estimated_commission=None,
            probability=0.5,
        )
        assert d.weighted_value == 0.0


class TestModelRelationships:
    """Test relationships between models."""

    def test_contact_has_deals(self, populated_session):
        c = populated_session.test_data["contacts"]["owner"]
        assert len(c.deals) >= 1
        assert any(d.name == "Reynolds Manufacturing Sale" for d in c.deals)

    def test_contact_has_activities(self, populated_session):
        c = populated_session.test_data["contacts"]["owner"]
        assert len(c.activities) == 12

    def test_contact_owns_properties(self, populated_session):
        c = populated_session.test_data["contacts"]["owner"]
        assert len(c.owned_properties) == 3

    def test_property_has_owner(self, populated_session):
        p = populated_session.test_data["properties"]["warehouse"]
        assert p.owner is not None
        assert p.owner.last_name == "Reynolds"

    def test_deal_has_contact(self, populated_session):
        d = populated_session.test_data["deals"]["negotiation"]
        assert d.contact is not None
        assert d.contact.last_name == "Martinez"

    def test_deal_has_property(self, populated_session):
        d = populated_session.test_data["deals"]["negotiation"]
        assert d.prop is not None
        assert d.prop.name == "Broken Arrow Distribution Center"

    def test_activity_belongs_to_contact(self, populated_session):
        c = populated_session.test_data["contacts"]["buyer"]
        for a in c.activities:
            assert a.contact_id == c.id

    def test_property_has_deals(self, populated_session):
        p = populated_session.test_data["properties"]["warehouse"]
        assert len(p.deals) >= 1


# =========================================================================
# LEADS TESTS
# =========================================================================


class TestComputeLeadScore:
    """Tests for compute_lead_score."""

    def test_high_score_recent_contact_many_activities_advanced_stage(self, populated_session):
        """Owner: contacted 2 days ago, 12 activities, closing deal."""
        c = populated_session.test_data["contacts"]["owner"]
        score = compute_lead_score(c, populated_session)
        # Recency: 25 (<=3 days), Activities: 20 (>=10), Deal stage: closing=95*0.30=28.5->29, Contact type: owner=20
        # Total: 25 + 20 + 29 + 20 = 94 -> capped at 94
        assert score >= 70  # should be HOT

    def test_moderate_score_buyer_with_activities(self, populated_session):
        """Buyer: contacted 5 days ago, 6 activities, negotiation stage."""
        c = populated_session.test_data["contacts"]["buyer"]
        score = compute_lead_score(c, populated_session)
        # Recency: 20 (<=7 days), Activities: 15 (>=5), Deal stage: negotiation=60*0.30=18, Contact type: buyer=20
        # Total: 20 + 15 + 18 + 20 = 73
        assert score >= WARM_THRESHOLD

    def test_low_score_no_contact_no_activities(self, populated_session):
        """Developer: never contacted, 0 activities, no deals."""
        c = populated_session.test_data["contacts"]["developer"]
        score = compute_lead_score(c, populated_session)
        # Recency: 0, Activities: 0, Deals: 0, Contact type: developer=14
        assert score == 14
        assert score < WARM_THRESHOLD

    def test_stale_contact_with_old_deal(self, populated_session):
        """Investor: contacted 90 days ago, 2 activities, one closed-lost + one due_diligence."""
        c = populated_session.test_data["contacts"]["investor"]
        score = compute_lead_score(c, populated_session)
        # Recency: 0 (>60 days), Activities: 10 (>=2), Deal stage: due_diligence=85*0.30=25.5->26, Contact type: investor=15
        # Total: 0 + 10 + 26 + 15 = 51
        assert WARM_THRESHOLD <= score < HOT_THRESHOLD

    def test_tenant_with_prospect_deal(self, populated_session):
        """Tenant: contacted 30 days ago, 1 activity, prospect stage deal."""
        c = populated_session.test_data["contacts"]["tenant"]
        score = compute_lead_score(c, populated_session)
        # Recency: 10 (<=30 days), Activities: 5 (==1), Deal: prospect=5*0.30=1.5->2, Contact: tenant=12
        # Total: 10 + 5 + 2 + 12 = 29
        assert score < WARM_THRESHOLD

    def test_score_capped_at_100(self, populated_session):
        """Score should never exceed 100."""
        c = populated_session.test_data["contacts"]["owner"]
        score = compute_lead_score(c, populated_session)
        assert score <= 100


class TestClassifyLeadScore:
    """Tests for classify_lead_score thresholds."""

    def test_hot_at_threshold(self):
        assert classify_lead_score(HOT_THRESHOLD) == LeadScore.HOT

    def test_hot_above_threshold(self):
        assert classify_lead_score(100) == LeadScore.HOT

    def test_warm_at_threshold(self):
        assert classify_lead_score(WARM_THRESHOLD) == LeadScore.WARM

    def test_warm_just_below_hot(self):
        assert classify_lead_score(HOT_THRESHOLD - 1) == LeadScore.WARM

    def test_cold_below_warm(self):
        assert classify_lead_score(WARM_THRESHOLD - 1) == LeadScore.COLD

    def test_cold_zero(self):
        assert classify_lead_score(0) == LeadScore.COLD


class TestScoreAndUpdateContact:
    """Tests for score_and_update_contact."""

    def test_persists_lead_score(self, populated_session):
        c = populated_session.test_data["contacts"]["owner"]
        numeric = score_and_update_contact(c, populated_session)
        populated_session.commit()

        refreshed = populated_session.get(Contact, c.id)
        expected_class = classify_lead_score(numeric).value
        assert refreshed.lead_score == expected_class

    def test_returns_numeric_score(self, populated_session):
        c = populated_session.test_data["contacts"]["buyer"]
        numeric = score_and_update_contact(c, populated_session)
        assert isinstance(numeric, int)
        assert 0 <= numeric <= 100


class TestGetContactsNeedingFollowUp:
    """Tests for get_contacts_needing_follow_up."""

    def test_includes_past_due(self, populated_session):
        results = get_contacts_needing_follow_up(populated_session)
        names = [c.full_name for c in results]
        # c_owner follow-up is yesterday (past due)
        assert "Bob Reynolds" in names

    def test_includes_today(self, populated_session):
        results = get_contacts_needing_follow_up(populated_session)
        names = [c.full_name for c in results]
        # c_buyer follow-up is today
        assert "Angela Martinez" in names

    def test_includes_upcoming_within_window(self, populated_session):
        results = get_contacts_needing_follow_up(populated_session, days_ahead=7)
        names = [c.full_name for c in results]
        # c_tenant follow-up is 3 days from now
        assert "Marcus Johnson" in names

    def test_excludes_far_future(self, populated_session):
        results = get_contacts_needing_follow_up(populated_session, days_ahead=7)
        names = [c.full_name for c in results]
        # c_developer follow-up is 30 days out
        assert "Travis Whitfield" not in names

    def test_excludes_inactive(self, populated_session):
        results = get_contacts_needing_follow_up(populated_session)
        names = [c.full_name for c in results]
        assert "Larry Simmons" not in names

    def test_excludes_no_follow_up(self, populated_session):
        results = get_contacts_needing_follow_up(populated_session)
        names = [c.full_name for c in results]
        # c_investor has no follow-up
        assert "Diana Chen" not in names

    def test_exclude_past_due_flag(self, populated_session):
        results = get_contacts_needing_follow_up(
            populated_session, include_past_due=False, days_ahead=7
        )
        names = [c.full_name for c in results]
        # Past-due owner should be excluded
        assert "Bob Reynolds" not in names
        # Today and upcoming should still appear
        assert "Angela Martinez" in names

    def test_ordered_by_follow_up_date(self, populated_session):
        results = get_contacts_needing_follow_up(populated_session, days_ahead=7)
        dates = [c.next_follow_up for c in results]
        assert dates == sorted(dates)


class TestGetStaleContacts:
    """Tests for get_stale_contacts."""

    def test_returns_old_contacts(self, populated_session):
        results = get_stale_contacts(populated_session, threshold_days=30)
        names = [c.full_name for c in results]
        # c_investor: 90 days ago
        assert "Diana Chen" in names

    def test_includes_never_contacted(self, populated_session):
        results = get_stale_contacts(populated_session, threshold_days=30)
        names = [c.full_name for c in results]
        # c_developer: never contacted
        assert "Travis Whitfield" in names

    def test_excludes_recently_contacted(self, populated_session):
        results = get_stale_contacts(populated_session, threshold_days=30)
        names = [c.full_name for c in results]
        # c_owner: 2 days ago, c_buyer: 5 days ago
        assert "Bob Reynolds" not in names
        assert "Angela Martinez" not in names

    def test_excludes_inactive(self, populated_session):
        results = get_stale_contacts(populated_session, threshold_days=30)
        names = [c.full_name for c in results]
        assert "Larry Simmons" not in names

    def test_boundary_exactly_at_threshold(self, populated_session):
        # c_tenant was contacted exactly 30 days ago; threshold_days=30
        # cutoff = today - 30 => last_contact_date == cutoff => included
        results = get_stale_contacts(populated_session, threshold_days=30)
        names = [c.full_name for c in results]
        assert "Marcus Johnson" in names


class TestScheduleFollowUp:
    """Tests for schedule_follow_up."""

    def test_sets_follow_up_date(self, populated_session):
        c = populated_session.test_data["contacts"]["developer"]
        target_date = date.today() + timedelta(days=5)
        schedule_follow_up(c, populated_session, target_date)
        populated_session.commit()

        refreshed = populated_session.get(Contact, c.id)
        assert refreshed.next_follow_up == target_date

    def test_creates_activity(self, populated_session):
        c = populated_session.test_data["contacts"]["developer"]
        target_date = date.today() + timedelta(days=5)
        activity = schedule_follow_up(c, populated_session, target_date, note="Check on land deal")
        populated_session.commit()

        assert activity.id is not None
        assert activity.activity_type == ActivityType.FOLLOW_UP.value
        assert "Check on land deal" in activity.description
        assert target_date.isoformat() in activity.subject

    def test_returns_activity(self, populated_session):
        c = populated_session.test_data["contacts"]["investor"]
        target_date = date.today() + timedelta(days=10)
        result = schedule_follow_up(c, populated_session, target_date)
        assert isinstance(result, Activity)


class TestGenerateDailyFollowUpList:
    """Tests for generate_daily_follow_up_list."""

    def test_returns_list_of_dicts(self, populated_session):
        tasks = generate_daily_follow_up_list(populated_session)
        assert isinstance(tasks, list)
        for t in tasks:
            assert isinstance(t, dict)

    def test_includes_contacts_with_today_or_past_follow_ups(self, populated_session):
        tasks = generate_daily_follow_up_list(populated_session)
        names = [t["name"] for t in tasks]
        # c_owner: past due, c_buyer: today
        assert "Bob Reynolds" in names
        assert "Angela Martinez" in names

    def test_excludes_future_follow_ups(self, populated_session):
        tasks = generate_daily_follow_up_list(populated_session)
        names = [t["name"] for t in tasks]
        assert "Marcus Johnson" not in names
        assert "Travis Whitfield" not in names

    def test_sorted_by_score_descending(self, populated_session):
        tasks = generate_daily_follow_up_list(populated_session)
        if len(tasks) >= 2:
            scores = [t["lead_score"] for t in tasks]
            # Primary sort is by score descending
            for i in range(len(scores) - 1):
                assert scores[i] >= scores[i + 1] or (
                    scores[i] == scores[i + 1]
                )

    def test_dict_keys(self, populated_session):
        tasks = generate_daily_follow_up_list(populated_session)
        if tasks:
            expected_keys = {
                "contact_id",
                "name",
                "company",
                "phone",
                "email",
                "contact_type",
                "follow_up_date",
                "days_overdue",
                "lead_score",
                "lead_class",
                "deal_name",
                "deal_stage",
                "deal_value",
            }
            assert expected_keys == set(tasks[0].keys())

    def test_days_overdue_calculated(self, populated_session):
        tasks = generate_daily_follow_up_list(populated_session)
        owner_task = next((t for t in tasks if t["name"] == "Bob Reynolds"), None)
        assert owner_task is not None
        assert owner_task["days_overdue"] == 1  # follow-up was yesterday


class TestGetDealsByStage:
    """Tests for get_deals_by_stage."""

    def test_returns_dict(self, populated_session):
        result = get_deals_by_stage(populated_session)
        assert isinstance(result, dict)

    def test_stages_present(self, populated_session):
        result = get_deals_by_stage(populated_session)
        assert DealStage.PROSPECT.value in result
        assert DealStage.NEGOTIATION.value in result
        assert DealStage.CLOSING.value in result
        assert DealStage.CLOSED_LOST.value in result
        assert DealStage.DUE_DILIGENCE.value in result

    def test_correct_counts(self, populated_session):
        result = get_deals_by_stage(populated_session)
        assert len(result[DealStage.CLOSING.value]) == 1
        assert len(result[DealStage.CLOSED_LOST.value]) == 1


class TestGetTotalPipelineValue:
    """Tests for get_total_pipeline_value."""

    def test_excludes_closed_deals(self, populated_session):
        total = get_total_pipeline_value(populated_session)
        # Active deals: prospect(270k) + negotiation(18.75M) + closing(4M) + due_diligence(18.75M)
        expected = 270000.0 + 18750000.0 + 4000000.0 + 18750000.0
        assert total == pytest.approx(expected)

    def test_excludes_closed_lost(self, populated_session):
        total = get_total_pipeline_value(populated_session)
        # closed_lost deal was 7.2M -- should NOT be in total
        assert total < 7200000.0 + 18750000.0 + 4000000.0 + 18750000.0 + 270000.0 + 7200000.0

    def test_returns_float(self, populated_session):
        assert isinstance(get_total_pipeline_value(populated_session), float)


class TestGetWeightedPipelineValue:
    """Tests for get_weighted_pipeline_value."""

    def test_calculation(self, populated_session):
        weighted = get_weighted_pipeline_value(populated_session)
        # prospect: est_commission=None -> calc=270000*0.04=10800 * 0.10 = 1080
        # negotiation: est_commission=562500 * 0.60 = 337500
        # closing: est_commission=200000 * 0.90 = 180000
        # due_diligence: est_commission=468750 * 0.75 = 351562.5
        expected = round(1080.0 + 337500.0 + 180000.0 + 351562.5, 2)
        assert weighted == pytest.approx(expected)

    def test_returns_float(self, populated_session):
        assert isinstance(get_weighted_pipeline_value(populated_session), float)


class TestGetDealsClosingSoon:
    """Tests for get_deals_closing_soon."""

    def test_within_30_days(self, populated_session):
        deals = get_deals_closing_soon(populated_session, days=30)
        names = [d.name for d in deals]
        # closing: 7 days, negotiation: 20 days
        assert "Reynolds Manufacturing Sale" in names
        assert "Midwest Logistics Acquisition" in names

    def test_excludes_far_out(self, populated_session):
        deals = get_deals_closing_soon(populated_session, days=10)
        names = [d.name for d in deals]
        # negotiation at 20 days should be excluded
        assert "Midwest Logistics Acquisition" not in names

    def test_excludes_closed_deals(self, populated_session):
        deals = get_deals_closing_soon(populated_session, days=365)
        names = [d.name for d in deals]
        assert "Chen Investment Package (Lost)" not in names

    def test_excludes_past_close_dates(self, populated_session):
        deals = get_deals_closing_soon(populated_session, days=30)
        names = [d.name for d in deals]
        # closed_lost has a past close date
        assert "Chen Investment Package (Lost)" not in names

    def test_ordered_by_close_date(self, populated_session):
        deals = get_deals_closing_soon(populated_session, days=60)
        dates = [d.expected_close_date for d in deals]
        assert dates == sorted(dates)


class TestPrioritizeLeads:
    """Tests for prioritize_leads."""

    def test_returns_sorted_list(self, populated_session):
        ranked = prioritize_leads(populated_session)
        assert isinstance(ranked, list)
        assert len(ranked) >= 5  # 5 active contacts

    def test_highest_score_first(self, populated_session):
        ranked = prioritize_leads(populated_session)
        priorities = [r["priority"] for r in ranked]
        assert priorities == sorted(priorities, reverse=True)

    def test_excludes_inactive(self, populated_session):
        ranked = prioritize_leads(populated_session)
        contact_names = [r["contact"].full_name for r in ranked]
        assert "Larry Simmons" not in contact_names

    def test_dict_has_expected_keys(self, populated_session):
        ranked = prioritize_leads(populated_session)
        for item in ranked:
            assert "contact" in item
            assert "score" in item
            assert "lead_class" in item
            assert "top_deal_value" in item
            assert "priority" in item

    def test_owner_ranks_high(self, populated_session):
        ranked = prioritize_leads(populated_session)
        # Owner has recent contact, many activities, closing deal -- should be near top
        top_names = [r["contact"].full_name for r in ranked[:2]]
        assert "Bob Reynolds" in top_names


class TestGetHotLeads:
    """Tests for get_hot_leads."""

    def test_returns_only_hot_contacts(self, populated_session):
        # First, score and update all contacts so lead_score reflects current data
        score_and_update_contact(
            populated_session.test_data["contacts"]["owner"], populated_session
        )
        populated_session.commit()

        hot = get_hot_leads(populated_session)
        for item in hot:
            assert item["contact"].lead_score == LeadScore.HOT.value

    def test_needs_action_today_flag(self, populated_session):
        # Ensure owner is marked HOT in DB
        c = populated_session.test_data["contacts"]["owner"]
        score_and_update_contact(c, populated_session)
        populated_session.commit()

        hot = get_hot_leads(populated_session)
        owner_item = next((h for h in hot if h["contact"].id == c.id), None)
        assert owner_item is not None
        # Owner's follow-up was yesterday -> needs_action_today = True
        assert owner_item["needs_action_today"] is True

    def test_action_today_sorted_first(self, populated_session):
        # Score owner to be HOT
        c_owner = populated_session.test_data["contacts"]["owner"]
        score_and_update_contact(c_owner, populated_session)
        populated_session.commit()

        hot = get_hot_leads(populated_session)
        if len(hot) >= 2:
            # Contacts needing action today should come before those that don't
            action_flags = [h["needs_action_today"] for h in hot]
            # Once we see False, we should not see True again
            seen_false = False
            for flag in action_flags:
                if not flag:
                    seen_false = True
                if seen_false:
                    assert not flag

    def test_dict_has_expected_keys(self, populated_session):
        c_owner = populated_session.test_data["contacts"]["owner"]
        score_and_update_contact(c_owner, populated_session)
        populated_session.commit()

        hot = get_hot_leads(populated_session)
        if hot:
            expected_keys = {
                "contact",
                "score",
                "needs_action_today",
                "follow_up_date",
                "deal_name",
                "deal_stage",
                "deal_value",
            }
            assert expected_keys == set(hot[0].keys())

    def test_includes_deal_context(self, populated_session):
        c_owner = populated_session.test_data["contacts"]["owner"]
        score_and_update_contact(c_owner, populated_session)
        populated_session.commit()

        hot = get_hot_leads(populated_session)
        owner_item = next((h for h in hot if h["contact"].id == c_owner.id), None)
        assert owner_item is not None
        assert owner_item["deal_name"] is not None
        assert owner_item["deal_value"] is not None
