"""Comprehensive pytest tests for communications and market_research modules.

Uses in-memory SQLite databases and realistic Tulsa industrial CRE fixtures.
"""

import os
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from cre_automation.models import (
    Base,
    Contact,
    Communication,
    CompSale,
    Deal,
    MarketSnapshot,
    Property,
    CommApprovalStatus,
    ContactType,
    DealStage,
    DealType,
    PropertyStatus,
    PropertyType,
)
from cre_automation.communications import (
    DEFAULT_BROKER_NAME,
    EMAIL_TEMPLATES,
    _parse_ai_response,
    approve_communication,
    generate_ai_draft,
    get_communications_for_contact,
    get_llm_api_key,
    get_pending_communications,
    get_recent_communications,
    get_template,
    get_template_names,
    mark_as_sent,
    reject_communication,
    render_template,
)
from cre_automation.market_research import (
    TULSA_SUBMARKETS,
    calc_avg_cap_rate,
    calc_avg_lease_rate_per_sf,
    calc_avg_sale_price_per_sf,
    calculate_annual_rent,
    calculate_noi,
    calculate_rent_growth_rate,
    calculate_vacancy_trend,
    compare_snapshots,
    estimate_value_comp_approach,
    estimate_value_income_approach,
    find_comparable_sales,
    generate_comp_report,
    get_latest_snapshot,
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
def owner_contact(session):
    """A Tulsa industrial property owner."""
    contact = Contact(
        first_name="James",
        last_name="Thornton",
        company="Thornton Industrial Holdings",
        contact_type=ContactType.OWNER.value,
        email="james@thornton-ind.com",
        phone="918-555-0101",
        city="Tulsa",
        state="OK",
        zip_code="74107",
        lead_score="warm",
    )
    session.add(contact)
    session.flush()
    return contact


@pytest.fixture
def investor_contact(session):
    """An investor looking at the Tulsa market."""
    contact = Contact(
        first_name="Maria",
        last_name="Rodriguez",
        company="Southwest Capital Partners",
        contact_type=ContactType.INVESTOR.value,
        email="maria@swcapital.com",
        phone="918-555-0202",
        city="Tulsa",
        state="OK",
        zip_code="74103",
        lead_score="hot",
    )
    session.add(contact)
    session.flush()
    return contact


@pytest.fixture
def warehouse_property(session, owner_contact):
    """A warehouse in the West Tulsa / I-44 Corridor submarket."""
    prop = Property(
        name="Westport Distribution Center",
        address="4520 W 41st St",
        city="Tulsa",
        state="OK",
        zip_code="74107",
        submarket="West Tulsa/I-44 Corridor",
        property_type=PropertyType.WAREHOUSE.value,
        status=PropertyStatus.AVAILABLE.value,
        total_sf=85000,
        warehouse_sf=78000,
        office_sf=7000,
        land_acres=5.2,
        clear_height=28,
        dock_doors=12,
        drive_in_doors=2,
        year_built=2005,
        asking_price=6800000,
        asking_rent_sf=5.25,
        nnn_expenses_sf=1.75,
        cap_rate=7.2,
        noi=489600,
        owner_id=owner_contact.id,
    )
    session.add(prop)
    session.flush()
    return prop


@pytest.fixture
def sale_deal(session, investor_contact, warehouse_property):
    """An active sale deal under negotiation."""
    deal = Deal(
        name="Westport DC - Rodriguez Acquisition",
        deal_type=DealType.SALE.value,
        stage=DealStage.NEGOTIATION.value,
        contact_id=investor_contact.id,
        property_id=warehouse_property.id,
        deal_value=6500000,
        commission_rate=4.0,
        probability=0.65,
    )
    session.add(deal)
    session.flush()
    return deal


@pytest.fixture
def sale_comps(session):
    """Comparable industrial sale transactions in Tulsa."""
    comps_data = [
        CompSale(
            comp_type="sale",
            comp_date=date(2025, 9, 15),
            sale_price=5200000,
            sale_price_sf=65.00,
            cap_rate=7.5,
            building_sf=80000,
            property_type=PropertyType.WAREHOUSE.value,
            submarket="West Tulsa/I-44 Corridor",
            property_class="B",
            source="CoStar",
        ),
        CompSale(
            comp_type="sale",
            comp_date=date(2025, 7, 1),
            sale_price=3900000,
            sale_price_sf=60.00,
            cap_rate=7.8,
            building_sf=65000,
            property_type=PropertyType.WAREHOUSE.value,
            submarket="West Tulsa/I-44 Corridor",
            property_class="B",
            source="CoStar",
        ),
        CompSale(
            comp_type="sale",
            comp_date=date(2025, 11, 20),
            sale_price=9500000,
            sale_price_sf=72.50,
            cap_rate=6.9,
            building_sf=131034,
            property_type=PropertyType.DISTRIBUTION.value,
            submarket="Catoosa/Port of Catoosa",
            property_class="A",
            source="CoStar",
        ),
        CompSale(
            comp_type="sale",
            comp_date=date(2024, 12, 10),
            sale_price=2100000,
            sale_price_sf=52.50,
            cap_rate=8.2,
            building_sf=40000,
            property_type=PropertyType.WAREHOUSE.value,
            submarket="West Tulsa/I-44 Corridor",
            property_class="C",
            source="LoopNet",
        ),
    ]
    session.add_all(comps_data)
    session.flush()
    return comps_data


@pytest.fixture
def lease_comps(session):
    """Comparable industrial lease transactions in Tulsa."""
    comps_data = [
        CompSale(
            comp_type="lease",
            comp_date=date(2025, 10, 1),
            lease_rate_sf=5.50,
            lease_type="NNN",
            lease_term_months=60,
            tenant_name="Prairie Logistics LLC",
            building_sf=72000,
            property_type=PropertyType.WAREHOUSE.value,
            submarket="West Tulsa/I-44 Corridor",
            property_class="B",
            source="CoStar",
        ),
        CompSale(
            comp_type="lease",
            comp_date=date(2025, 8, 15),
            lease_rate_sf=4.75,
            lease_type="NNN",
            lease_term_months=36,
            tenant_name="Heartland Manufacturing Inc",
            building_sf=55000,
            property_type=PropertyType.WAREHOUSE.value,
            submarket="West Tulsa/I-44 Corridor",
            property_class="B",
            source="CoStar",
        ),
        CompSale(
            comp_type="lease",
            comp_date=date(2025, 6, 1),
            lease_rate_sf=6.25,
            lease_type="NNN",
            lease_term_months=84,
            tenant_name="CrossAmerica Distribution",
            building_sf=120000,
            property_type=PropertyType.DISTRIBUTION.value,
            submarket="Catoosa/Port of Catoosa",
            property_class="A",
            source="CoStar",
        ),
    ]
    session.add_all(comps_data)
    session.flush()
    return comps_data


@pytest.fixture
def market_snapshots(session):
    """Quarterly market snapshots for the West Tulsa submarket."""
    snapshots = [
        MarketSnapshot(
            snapshot_date=date(2025, 1, 1),
            submarket="West Tulsa/I-44 Corridor",
            property_type=PropertyType.WAREHOUSE.value,
            total_inventory_sf=8500000,
            vacancy_rate=6.2,
            avg_asking_rent_sf=4.80,
            avg_sale_price_sf=58.00,
            absorption_sf=120000,
            new_construction_sf=50000,
            avg_cap_rate=7.8,
            source="CBRE Research",
        ),
        MarketSnapshot(
            snapshot_date=date(2025, 4, 1),
            submarket="West Tulsa/I-44 Corridor",
            property_type=PropertyType.WAREHOUSE.value,
            total_inventory_sf=8550000,
            vacancy_rate=5.8,
            avg_asking_rent_sf=4.95,
            avg_sale_price_sf=60.50,
            absorption_sf=145000,
            new_construction_sf=75000,
            avg_cap_rate=7.6,
            source="CBRE Research",
        ),
        MarketSnapshot(
            snapshot_date=date(2025, 7, 1),
            submarket="West Tulsa/I-44 Corridor",
            property_type=PropertyType.WAREHOUSE.value,
            total_inventory_sf=8625000,
            vacancy_rate=5.4,
            avg_asking_rent_sf=5.10,
            avg_sale_price_sf=62.00,
            absorption_sf=160000,
            new_construction_sf=80000,
            avg_cap_rate=7.4,
            source="CBRE Research",
        ),
        MarketSnapshot(
            snapshot_date=date(2025, 10, 1),
            submarket="West Tulsa/I-44 Corridor",
            property_type=PropertyType.WAREHOUSE.value,
            total_inventory_sf=8700000,
            vacancy_rate=5.1,
            avg_asking_rent_sf=5.25,
            avg_sale_price_sf=64.00,
            absorption_sf=175000,
            new_construction_sf=90000,
            avg_cap_rate=7.2,
            source="CBRE Research",
        ),
    ]
    session.add_all(snapshots)
    session.flush()
    return snapshots


@pytest.fixture
def pending_comms(session, owner_contact, investor_contact):
    """A mix of communications at different approval stages."""
    comms = [
        Communication(
            contact_id=owner_contact.id,
            subject="Interest in Your Property at 4520 W 41st St",
            body="Dear James Thornton, ...",
            comm_type="email",
            ai_generated=True,
            approval_status=CommApprovalStatus.PENDING_REVIEW.value,
        ),
        Communication(
            contact_id=investor_contact.id,
            subject="Tulsa Industrial Market Update",
            body="Dear Maria Rodriguez, ...",
            comm_type="email",
            ai_generated=True,
            approval_status=CommApprovalStatus.PENDING_REVIEW.value,
        ),
        Communication(
            contact_id=owner_contact.id,
            subject="Follow-up on listing proposal",
            body="Dear James, ...",
            comm_type="email",
            ai_generated=False,
            approval_status=CommApprovalStatus.APPROVED.value,
            approved_by="Your Name",
            approved_at=datetime.utcnow(),
        ),
        Communication(
            contact_id=investor_contact.id,
            subject="Old message",
            body="Dear Maria, ...",
            comm_type="email",
            ai_generated=False,
            approval_status=CommApprovalStatus.SENT.value,
            sent_at=datetime.utcnow(),
        ),
    ]
    session.add_all(comms)
    session.flush()
    return comms


# ---------------------------------------------------------------------------
# Communications Tests
# ---------------------------------------------------------------------------


class TestGetTemplateNames:
    def test_get_template_names(self):
        names = get_template_names()
        assert isinstance(names, list)
        assert len(names) == len(EMAIL_TEMPLATES)
        assert "cold_outreach_owner" in names
        assert "follow_up_tour" in names
        assert "listing_proposal" in names
        assert "market_update_investor" in names
        assert "lease_renewal_reminder" in names
        assert "new_listing_announcement" in names
        assert "thank_you_closing" in names


class TestGetTemplate:
    def test_get_template(self):
        template = get_template("cold_outreach_owner")
        assert template is not None
        assert "subject" in template
        assert "body" in template
        assert "{property_address}" in template["subject"]
        assert "{contact_name}" in template["body"]

    def test_get_template_not_found(self):
        result = get_template("nonexistent_template_xyz")
        assert result is None


class TestRenderTemplate:
    def test_render_template(self):
        result = render_template(
            "cold_outreach_owner",
            contact_name="James Thornton",
            property_address="4520 W 41st St, Tulsa, OK",
            broker_name="John Smith",
        )
        assert result is not None
        assert "James Thornton" in result["body"]
        assert "4520 W 41st St, Tulsa, OK" in result["subject"]
        assert "4520 W 41st St, Tulsa, OK" in result["body"]
        assert "John Smith" in result["body"]
        # Placeholders should be filled, not present as {key}
        assert "{contact_name}" not in result["body"]
        assert "{property_address}" not in result["body"]

    def test_render_template_missing_values(self):
        result = render_template(
            "cold_outreach_owner",
            contact_name="James Thornton",
            # property_address intentionally omitted
        )
        assert result is not None
        # Missing placeholder left as {property_address}
        assert "{property_address}" in result["subject"]
        assert "{property_address}" in result["body"]
        # Provided placeholder should still be filled
        assert "James Thornton" in result["body"]

    def test_render_template_with_broker_name(self):
        """Default broker name is used when not explicitly provided."""
        result = render_template(
            "cold_outreach_owner",
            contact_name="James Thornton",
            property_address="4520 W 41st St, Tulsa, OK",
        )
        assert result is not None
        assert DEFAULT_BROKER_NAME in result["body"]

    def test_render_template_invalid_name(self):
        result = render_template("does_not_exist")
        assert result is None


class TestParseAiResponse:
    def test_parse_ai_response(self):
        text = (
            "Subject: Interest in Your Industrial Property\n"
            "\n"
            "Dear Mr. Thornton,\n\n"
            "I am reaching out regarding your warehouse..."
        )
        parsed = _parse_ai_response(text)
        assert parsed["subject"] == "Interest in Your Industrial Property"
        assert "Dear Mr. Thornton" in parsed["body"]
        assert "Subject:" not in parsed["body"]

    def test_parse_ai_response_no_subject(self):
        text = (
            "Dear Mr. Thornton,\n\n"
            "I am reaching out regarding your warehouse on W 41st St..."
        )
        parsed = _parse_ai_response(text)
        assert parsed["subject"] == "CRE Communication"
        assert "Dear Mr. Thornton" in parsed["body"]


def _clear_llm_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure no LLM key is visible (OpenRouter preferred, OpenAI legacy)."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


class TestGetLlmApiKey:
    def test_prefers_openrouter_over_openai(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
        monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-test")
        assert get_llm_api_key() == "sk-or-test"

    def test_falls_back_to_openai_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
        monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-legacy")
        assert get_llm_api_key() == "sk-openai-legacy"

    def test_returns_none_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _clear_llm_api_keys(monkeypatch)
        assert get_llm_api_key() is None

    def test_strips_whitespace(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENROUTER_API_KEY", "  sk-or  ")
        assert get_llm_api_key() == "sk-or"

    def test_whitespace_only_treated_as_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENROUTER_API_KEY", "   \t  ")
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        assert get_llm_api_key() is None


class TestGenerateAiDraft:
    def test_generate_ai_draft_no_api_key(
        self, session, owner_contact, warehouse_property, monkeypatch
    ):
        """Without LLM API keys, falls back to template rendering."""
        _clear_llm_api_keys(monkeypatch)
        comm = generate_ai_draft(
            session,
            template_name="cold_outreach_owner",
            contact=owner_contact,
            property=warehouse_property,
            broker_name="Sarah Miller",
        )
        assert comm is not None
        assert comm.ai_generated is False
        assert "James Thornton" in comm.body
        assert "Sarah Miller" in comm.body

    def test_generate_ai_draft_saves_communication(
        self, session, owner_contact, warehouse_property, monkeypatch
    ):
        """The draft is persisted and has an id after flush."""
        _clear_llm_api_keys(monkeypatch)
        comm = generate_ai_draft(
            session,
            template_name="cold_outreach_owner",
            contact=owner_contact,
            property=warehouse_property,
        )
        assert comm.id is not None
        # Verify it was actually saved to the database
        fetched = session.query(Communication).get(comm.id)
        assert fetched is not None
        assert fetched.contact_id == owner_contact.id

    def test_generate_ai_draft_pending_review(
        self, session, investor_contact, monkeypatch
    ):
        """Status is pending_review on creation."""
        _clear_llm_api_keys(monkeypatch)
        comm = generate_ai_draft(
            session,
            template_name="market_update_investor",
            contact=investor_contact,
        )
        assert comm.approval_status == CommApprovalStatus.PENDING_REVIEW.value


class TestPendingCommunications:
    def test_get_pending_communications(self, session, pending_comms):
        pending = get_pending_communications(session)
        assert len(pending) == 2
        for comm in pending:
            assert comm.approval_status == CommApprovalStatus.PENDING_REVIEW.value


class TestApproveCommunication:
    def test_approve_communication(self, session, pending_comms):
        # pending_comms[0] is pending_review
        comm_id = pending_comms[0].id
        result = approve_communication(session, comm_id, approved_by="Sarah Miller")
        assert result is not None
        assert result.approval_status == CommApprovalStatus.APPROVED.value
        assert result.approved_by == "Sarah Miller"
        assert result.approved_at is not None

    def test_approve_nonexistent(self, session):
        result = approve_communication(session, 999999)
        assert result is None


class TestRejectCommunication:
    def test_reject_communication(self, session, pending_comms):
        comm_id = pending_comms[0].id
        original_body = pending_comms[0].body
        feedback = "Tone is too formal, make it more conversational."
        result = reject_communication(session, comm_id, feedback=feedback)
        assert result is not None
        assert result.approval_status == CommApprovalStatus.REJECTED.value
        assert "REJECTION FEEDBACK" in result.body
        assert feedback in result.body
        # Original body content should still be present
        assert original_body in result.body

    def test_reject_nonexistent(self, session):
        result = reject_communication(session, 999999)
        assert result is None


class TestMarkAsSent:
    def test_mark_as_sent(self, session, pending_comms):
        # pending_comms[2] is approved
        comm_id = pending_comms[2].id
        result = mark_as_sent(session, comm_id)
        assert result is not None
        assert result.approval_status == CommApprovalStatus.SENT.value
        assert result.sent_at is not None

    def test_mark_as_sent_not_approved(self, session, pending_comms):
        # pending_comms[0] is pending_review -- cannot be marked as sent
        comm_id = pending_comms[0].id
        result = mark_as_sent(session, comm_id)
        assert result is None


class TestCommunicationHistory:
    def test_get_communications_for_contact(
        self, session, owner_contact, pending_comms
    ):
        comms = get_communications_for_contact(session, owner_contact.id)
        # owner_contact has 2 comms in the fixture
        assert len(comms) == 2
        for c in comms:
            assert c.contact_id == owner_contact.id

    def test_get_communications_for_contact_empty(self, session):
        comms = get_communications_for_contact(session, 999999)
        assert comms == []

    def test_get_recent_communications(self, session, pending_comms):
        recent = get_recent_communications(session, limit=3)
        assert len(recent) <= 3
        # Should be ordered by created_at descending
        for i in range(len(recent) - 1):
            assert recent[i].created_at >= recent[i + 1].created_at

    def test_get_recent_communications_default(self, session, pending_comms):
        recent = get_recent_communications(session)
        assert len(recent) == 4  # All fixture comms


# ---------------------------------------------------------------------------
# Market Research Tests
# ---------------------------------------------------------------------------


class TestTulsaSubmarkets:
    def test_tulsa_submarkets(self):
        assert isinstance(TULSA_SUBMARKETS, list)
        assert len(TULSA_SUBMARKETS) >= 8
        assert "Tulsa CBD" in TULSA_SUBMARKETS
        assert "Broken Arrow" in TULSA_SUBMARKETS
        assert "Catoosa/Port of Catoosa" in TULSA_SUBMARKETS
        assert "West Tulsa/I-44 Corridor" in TULSA_SUBMARKETS
        assert "Sand Springs" in TULSA_SUBMARKETS


class TestFindComparableSales:
    def test_find_comparable_sales(self, session, sale_comps):
        results = find_comparable_sales(
            session,
            property_type=PropertyType.WAREHOUSE.value,
            submarket="West Tulsa/I-44 Corridor",
            min_sf=50000,
            max_sf=100000,
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
        )
        # Should match: 80000 SF (Sept) and 65000 SF (July).
        # The 40000 SF comp is too small and also from 2024.
        assert len(results) == 2
        for comp in results:
            assert comp.comp_type == "sale"
            assert comp.property_type == PropertyType.WAREHOUSE.value
            assert comp.submarket == "West Tulsa/I-44 Corridor"
            assert 50000 <= comp.building_sf <= 100000

    def test_find_comparable_sales_date_filter(self, session, sale_comps):
        """Date range excludes the 2024 comp."""
        results = find_comparable_sales(
            session,
            submarket="West Tulsa/I-44 Corridor",
            start_date=date(2025, 1, 1),
        )
        assert all(r.comp_date >= date(2025, 1, 1) for r in results)

    def test_find_comparable_sales_no_match(self, session, sale_comps):
        results = find_comparable_sales(
            session,
            property_type=PropertyType.FLEX.value,
        )
        assert results == []


class TestCalcAvgSalePricePerSf:
    def test_calc_avg_sale_price_per_sf(self, sale_comps):
        # sale_comps[0]=65.00, [1]=60.00, [2]=72.50, [3]=52.50
        avg = calc_avg_sale_price_per_sf(sale_comps)
        expected = round((65.00 + 60.00 + 72.50 + 52.50) / 4, 2)
        assert avg == expected

    def test_calc_avg_sale_price_per_sf_empty(self):
        assert calc_avg_sale_price_per_sf([]) is None


class TestCalcAvgLeaseRatePerSf:
    def test_calc_avg_lease_rate_per_sf(self, lease_comps):
        # 5.50, 4.75, 6.25
        avg = calc_avg_lease_rate_per_sf(lease_comps)
        expected = round((5.50 + 4.75 + 6.25) / 3, 2)
        assert avg == expected

    def test_calc_avg_lease_rate_per_sf_empty(self):
        assert calc_avg_lease_rate_per_sf([]) is None


class TestCalcAvgCapRate:
    def test_calc_avg_cap_rate(self, sale_comps):
        # 7.5, 7.8, 6.9, 8.2
        avg = calc_avg_cap_rate(sale_comps)
        expected = round((7.5 + 7.8 + 6.9 + 8.2) / 4, 2)
        assert avg == expected

    def test_calc_avg_cap_rate_empty(self):
        assert calc_avg_cap_rate([]) is None


class TestGenerateCompReport:
    def test_generate_comp_report(self, session, sale_comps, lease_comps):
        report = generate_comp_report(
            session,
            property_type=PropertyType.WAREHOUSE.value,
            submarket="West Tulsa/I-44 Corridor",
        )
        expected_keys = {
            "sale_comps_count",
            "avg_sale_price_sf",
            "avg_cap_rate",
            "min_sale_price_sf",
            "max_sale_price_sf",
            "lease_comps_count",
            "avg_lease_rate_sf",
            "min_lease_rate_sf",
            "max_lease_rate_sf",
            "filters",
        }
        assert expected_keys == set(report.keys())
        # 3 warehouse sales in West Tulsa submarket
        assert report["sale_comps_count"] == 3
        # 2 warehouse leases in West Tulsa submarket
        assert report["lease_comps_count"] == 2
        assert report["avg_sale_price_sf"] is not None
        assert report["avg_lease_rate_sf"] is not None


class TestEstimateValueIncomeApproach:
    def test_estimate_value_income_approach(self):
        # NOI = 489,600, cap_rate = 7.2% => value = 489600 / 0.072
        value = estimate_value_income_approach(489600, 7.2)
        expected = round(489600 / 0.072, 2)
        assert value == expected

    def test_estimate_value_income_approach_zero_cap(self):
        assert estimate_value_income_approach(489600, 0) is None

    def test_estimate_value_income_approach_negative_cap(self):
        assert estimate_value_income_approach(489600, -5.0) is None


class TestEstimateValueCompApproach:
    def test_estimate_value_comp_approach(self):
        # avg_price=62.50/SF * 85000 SF
        value = estimate_value_comp_approach(62.50, 85000)
        expected = round(62.50 * 85000, 2)
        assert value == expected

    def test_estimate_value_comp_approach_invalid(self):
        assert estimate_value_comp_approach(0, 85000) is None
        assert estimate_value_comp_approach(62.50, 0) is None
        assert estimate_value_comp_approach(None, 85000) is None


class TestCalculateAnnualRent:
    def test_calculate_annual_rent(self):
        # 85000 SF * $5.25/SF = $446,250
        rent = calculate_annual_rent(85000, 5.25)
        expected = round(85000 * 5.25, 2)
        assert rent == expected

    def test_calculate_annual_rent_invalid(self):
        assert calculate_annual_rent(0, 5.25) is None
        assert calculate_annual_rent(85000, 0) is None
        assert calculate_annual_rent(None, 5.25) is None


class TestCalculateNoi:
    def test_calculate_noi(self):
        # annual_rent = 446250, expense_ratio = 0.35 => NOI = 446250 * 0.65
        noi = calculate_noi(446250, expense_ratio=0.35)
        expected = round(446250 * 0.65, 2)
        assert noi == expected

    def test_calculate_noi_invalid_ratio(self):
        # expense_ratio >= 1 should return None
        assert calculate_noi(446250, expense_ratio=1.0) is None
        assert calculate_noi(446250, expense_ratio=1.5) is None

    def test_calculate_noi_negative_ratio(self):
        assert calculate_noi(446250, expense_ratio=-0.1) is None

    def test_calculate_noi_zero_rent(self):
        assert calculate_noi(0, expense_ratio=0.35) is None


class TestCompareSnapshots:
    def test_compare_snapshots(self, market_snapshots):
        earlier = market_snapshots[0]  # Q1 2025
        later = market_snapshots[3]    # Q4 2025
        result = compare_snapshots(earlier, later)

        assert result["earlier_date"] == date(2025, 1, 1)
        assert result["later_date"] == date(2025, 10, 1)
        assert result["submarket"] == "West Tulsa/I-44 Corridor"

        # vacancy_rate: 5.1 - 6.2 = -1.1
        assert result["vacancy_rate_change_pct_pts"] == round(5.1 - 6.2, 2)

        # avg_rent: 5.25 - 4.80 = 0.45
        assert result["avg_rent_change"] == round(5.25 - 4.80, 2)

        # avg_rent pct: ((5.25 - 4.80) / 4.80) * 100
        assert result["avg_rent_change_pct"] == round(((5.25 - 4.80) / 4.80) * 100, 2)

        # avg_sale_price: 64.00 - 58.00 = 6.00
        assert result["avg_sale_price_change"] == round(64.00 - 58.00, 2)

        # avg_cap_rate change: 7.2 - 7.8 = -0.6
        assert result["avg_cap_rate_change_pct_pts"] == round(7.2 - 7.8, 2)

        # absorption: 175000 - 120000 = 55000
        assert result["absorption_change"] == round(175000 - 120000, 2)


class TestGetLatestSnapshot:
    def test_get_latest_snapshot(self, session, market_snapshots):
        latest = get_latest_snapshot(
            session,
            submarket="West Tulsa/I-44 Corridor",
            property_type=PropertyType.WAREHOUSE.value,
        )
        assert latest is not None
        assert latest.snapshot_date == date(2025, 10, 1)
        assert latest.vacancy_rate == 5.1

    def test_get_latest_snapshot_no_match(self, session, market_snapshots):
        result = get_latest_snapshot(session, submarket="Nonexistent Submarket")
        assert result is None


class TestCalculateVacancyTrend:
    def test_calculate_vacancy_trend(self, session, market_snapshots):
        trend = calculate_vacancy_trend(
            session,
            submarket="West Tulsa/I-44 Corridor",
            property_type=PropertyType.WAREHOUSE.value,
        )
        assert len(trend) == 4
        # Should be chronological (oldest first)
        assert trend[0]["date"] == date(2025, 1, 1)
        assert trend[-1]["date"] == date(2025, 10, 1)
        # Vacancy rates should be decreasing in this dataset
        assert trend[0]["vacancy_rate"] == 6.2
        assert trend[-1]["vacancy_rate"] == 5.1

    def test_calculate_vacancy_trend_limit(self, session, market_snapshots):
        trend = calculate_vacancy_trend(
            session,
            submarket="West Tulsa/I-44 Corridor",
            limit=2,
        )
        assert len(trend) == 2
        # The 2 most recent, returned in chronological order
        assert trend[0]["date"] == date(2025, 7, 1)
        assert trend[1]["date"] == date(2025, 10, 1)


class TestCalculateRentGrowthRate:
    def test_calculate_rent_growth_rate(self, session, market_snapshots):
        growth = calculate_rent_growth_rate(
            session,
            submarket="West Tulsa/I-44 Corridor",
            property_type=PropertyType.WAREHOUSE.value,
        )
        assert growth is not None
        # Two most recent: Q4(5.25) and Q3(5.10), 92 days apart
        # raw_growth = (5.25 - 5.10) / 5.10
        # annualised = raw_growth * (365 / 92)
        raw = (5.25 - 5.10) / 5.10
        day_diff = (date(2025, 10, 1) - date(2025, 7, 1)).days
        expected = round(raw * (365 / day_diff) * 100, 2)
        assert growth == expected

    def test_calculate_rent_growth_rate_insufficient_data(self, session):
        """Returns None when fewer than 2 snapshots exist."""
        snapshot = MarketSnapshot(
            snapshot_date=date(2025, 10, 1),
            submarket="Sand Springs",
            property_type=PropertyType.WAREHOUSE.value,
            avg_asking_rent_sf=5.00,
        )
        session.add(snapshot)
        session.flush()

        result = calculate_rent_growth_rate(
            session,
            submarket="Sand Springs",
            property_type=PropertyType.WAREHOUSE.value,
        )
        assert result is None
