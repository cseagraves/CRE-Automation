"""SQLAlchemy models for the CRE Automation system.

Core entities: Contacts, Properties, Deals, Activities, Communications.
Designed for industrial CRE brokerage in Tulsa, OK.
"""

from datetime import datetime, date
from typing import Optional

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Text,
    DateTime,
    Date,
    Boolean,
    ForeignKey,
    Enum,
    create_engine,
)
from sqlalchemy.orm import declarative_base, relationship, Session, sessionmaker
import enum

Base = declarative_base()


# --- Enums ---

class ContactType(str, enum.Enum):
    OWNER = "owner"
    TENANT = "tenant"
    BUYER = "buyer"
    SELLER = "seller"
    INVESTOR = "investor"
    DEVELOPER = "developer"
    OTHER = "other"


class PropertyType(str, enum.Enum):
    WAREHOUSE = "warehouse"
    DISTRIBUTION = "distribution"
    MANUFACTURING = "manufacturing"
    FLEX = "flex"
    COLD_STORAGE = "cold_storage"
    DATA_CENTER = "data_center"
    LAND = "land"
    OTHER = "other"


class PropertyStatus(str, enum.Enum):
    AVAILABLE = "available"
    UNDER_CONTRACT = "under_contract"
    LEASED = "leased"
    SOLD = "sold"
    OFF_MARKET = "off_market"


class DealStage(str, enum.Enum):
    PROSPECT = "prospect"
    INITIAL_CONTACT = "initial_contact"
    NEEDS_ANALYSIS = "needs_analysis"
    PROPERTY_TOUR = "property_tour"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    UNDER_CONTRACT = "under_contract"
    DUE_DILIGENCE = "due_diligence"
    CLOSING = "closing"
    CLOSED_WON = "closed_won"
    CLOSED_LOST = "closed_lost"


class DealType(str, enum.Enum):
    LEASE = "lease"
    SALE = "sale"
    SUBLEASE = "sublease"
    LAND_SALE = "land_sale"


class ActivityType(str, enum.Enum):
    CALL = "call"
    EMAIL = "email"
    MEETING = "meeting"
    TOUR = "tour"
    PROPOSAL_SENT = "proposal_sent"
    FOLLOW_UP = "follow_up"
    NOTE = "note"


class LeadScore(str, enum.Enum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


class CommApprovalStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    SENT = "sent"
    REJECTED = "rejected"


# --- Models ---

class Contact(Base):
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    company = Column(String(200))
    contact_type = Column(String(20), nullable=False, default=ContactType.OTHER.value)
    email = Column(String(200))
    phone = Column(String(20))
    address = Column(Text)
    city = Column(String(100), default="Tulsa")
    state = Column(String(2), default="OK")
    zip_code = Column(String(10))
    lead_score = Column(String(10), default=LeadScore.COLD.value)
    lead_source = Column(String(100))
    notes = Column(Text)
    last_contact_date = Column(Date)
    next_follow_up = Column(Date)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    # Relationships
    deals = relationship("Deal", back_populates="contact")
    activities = relationship("Activity", back_populates="contact")
    communications = relationship("Communication", back_populates="contact")
    owned_properties = relationship("Property", back_populates="owner")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def days_since_contact(self) -> Optional[int]:
        if self.last_contact_date:
            return (date.today() - self.last_contact_date).days
        return None


class Property(Base):
    __tablename__ = "properties"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    address = Column(Text, nullable=False)
    city = Column(String(100), default="Tulsa")
    state = Column(String(2), default="OK")
    zip_code = Column(String(10))
    submarket = Column(String(100))  # e.g., "Tulsa Industrial Corridor", "Broken Arrow"

    property_type = Column(String(30), nullable=False, default=PropertyType.WAREHOUSE.value)
    status = Column(String(20), default=PropertyStatus.AVAILABLE.value)

    # Size & specs
    total_sf = Column(Float)  # Total square footage
    office_sf = Column(Float)  # Office portion
    warehouse_sf = Column(Float)  # Warehouse portion
    land_acres = Column(Float)
    clear_height = Column(Float)  # Ceiling clear height in feet
    dock_doors = Column(Integer)
    drive_in_doors = Column(Integer)
    year_built = Column(Integer)
    zoning = Column(String(50))
    power_amps = Column(Integer)  # Electrical service
    rail_served = Column(Boolean, default=False)
    sprinklered = Column(Boolean, default=False)

    # Financial
    asking_price = Column(Float)  # For sale
    asking_rent_sf = Column(Float)  # Per SF per year for lease
    nnn_expenses_sf = Column(Float)  # NNN expenses per SF
    tax_amount = Column(Float)
    noi = Column(Float)  # Net Operating Income
    cap_rate = Column(Float)

    # Ownership
    owner_id = Column(Integer, ForeignKey("contacts.id"))

    notes = Column(Text)
    listing_date = Column(Date)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    owner = relationship("Contact", back_populates="owned_properties")
    deals = relationship("Deal", back_populates="prop")
    comps = relationship("CompSale", back_populates="property")

    @property
    def price_per_sf(self) -> Optional[float]:
        if self.asking_price and self.total_sf and self.total_sf > 0:
            return round(self.asking_price / self.total_sf, 2)
        return None

    def calculate_cap_rate(self) -> Optional[float]:
        if self.noi and self.asking_price and self.asking_price > 0:
            return round((self.noi / self.asking_price) * 100, 2)
        return None

    @property
    def gross_rent(self) -> Optional[float]:
        if self.asking_rent_sf and self.nnn_expenses_sf:
            return round(self.asking_rent_sf + self.nnn_expenses_sf, 2)
        return None


class Deal(Base):
    __tablename__ = "deals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    deal_type = Column(String(20), nullable=False, default=DealType.LEASE.value)
    stage = Column(String(30), nullable=False, default=DealStage.PROSPECT.value)

    contact_id = Column(Integer, ForeignKey("contacts.id"))
    property_id = Column(Integer, ForeignKey("properties.id"))

    # Financial
    deal_value = Column(Float)  # Total deal value
    commission_rate = Column(Float)  # Commission percentage
    estimated_commission = Column(Float)
    lease_term_months = Column(Integer)
    square_footage = Column(Float)  # SF involved in deal
    price_per_sf = Column(Float)

    # Dates
    expected_close_date = Column(Date)
    actual_close_date = Column(Date)

    # Probability & notes
    probability = Column(Float, default=0.1)  # 0-1 probability of closing
    notes = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    contact = relationship("Contact", back_populates="deals")
    prop = relationship("Property", back_populates="deals")
    activities = relationship("Activity", back_populates="deal")

    def calculate_commission(self) -> Optional[float]:
        if self.deal_value and self.commission_rate:
            return round(self.deal_value * (self.commission_rate / 100), 2)
        return None

    @property
    def weighted_value(self) -> float:
        commission = self.estimated_commission or self.calculate_commission() or 0
        return round(commission * (self.probability or 0), 2)


class Activity(Base):
    __tablename__ = "activities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    activity_type = Column(String(20), nullable=False)
    subject = Column(String(200), nullable=False)
    description = Column(Text)
    activity_date = Column(DateTime, default=datetime.utcnow)

    contact_id = Column(Integer, ForeignKey("contacts.id"))
    deal_id = Column(Integer, ForeignKey("deals.id"))

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    contact = relationship("Contact", back_populates="activities")
    deal = relationship("Deal", back_populates="activities")


class Communication(Base):
    __tablename__ = "communications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    contact_id = Column(Integer, ForeignKey("contacts.id"), nullable=False)

    subject = Column(String(300))
    body = Column(Text, nullable=False)
    comm_type = Column(String(20), default="email")  # email, letter, text

    # AI-generated with human-in-the-loop
    ai_generated = Column(Boolean, default=False)
    ai_model = Column(String(128))
    ai_prompt = Column(Text)
    approval_status = Column(
        String(20), default=CommApprovalStatus.DRAFT.value
    )
    approved_by = Column(String(100))
    approved_at = Column(DateTime)

    sent_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    contact = relationship("Contact", back_populates="communications")


class CompSale(Base):
    """Comparable sales/leases for market analysis."""

    __tablename__ = "comp_sales"

    id = Column(Integer, primary_key=True, autoincrement=True)
    property_id = Column(Integer, ForeignKey("properties.id"))

    comp_type = Column(String(10), nullable=False)  # "sale" or "lease"
    comp_date = Column(Date, nullable=False)

    # Sale comps
    sale_price = Column(Float)
    sale_price_sf = Column(Float)
    cap_rate = Column(Float)

    # Lease comps
    lease_rate_sf = Column(Float)  # Per SF per year
    lease_type = Column(String(20))  # NNN, Gross, Modified Gross
    lease_term_months = Column(Integer)
    tenant_name = Column(String(200))

    # Property details at time of comp
    building_sf = Column(Float)
    property_type = Column(String(30))
    property_class = Column(String(1))  # A, B, C
    submarket = Column(String(100))

    source = Column(String(200))
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    property = relationship("Property", back_populates="comps")


class MarketSnapshot(Base):
    """Periodic market data snapshots for trend analysis."""

    __tablename__ = "market_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_date = Column(Date, nullable=False)
    submarket = Column(String(100), default="Tulsa Metro")

    property_type = Column(String(30), default=PropertyType.WAREHOUSE.value)
    total_inventory_sf = Column(Float)
    vacancy_rate = Column(Float)  # Percentage
    avg_asking_rent_sf = Column(Float)
    avg_sale_price_sf = Column(Float)
    absorption_sf = Column(Float)  # Net absorption
    new_construction_sf = Column(Float)
    avg_cap_rate = Column(Float)

    source = Column(String(200))
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


# --- Database Setup ---

def get_engine(db_path: str = "cre_automation.db"):
    return create_engine(f"sqlite:///{db_path}", echo=False)


def create_tables(engine):
    Base.metadata.create_all(engine)


def get_session(engine) -> Session:
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def init_db(db_path: str = "cre_automation.db") -> Session:
    engine = get_engine(db_path)
    create_tables(engine)
    return get_session(engine)
