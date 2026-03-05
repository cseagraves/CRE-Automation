# CRE Automation System Design
## Industrial Brokerage -- Tulsa, OK

### Target: $1M/Year Gross Commission Income

---

## Table of Contents

1. [The Math: What $1M/Year Requires](#the-math)
2. [Tulsa Industrial Market Context](#tulsa-market)
3. [System Architecture Overview](#architecture)
4. [Module 1: Lead Management & CRM](#module-1-lead-management--crm)
5. [Module 2: Market Research Automation](#module-2-market-research-automation)
6. [Module 3: Deal Pipeline & Commission Tracking](#module-3-deal-pipeline--commission-tracking)
7. [Module 4: Communication Automation](#module-4-communication-automation)
8. [Module 5: Property Analysis](#module-5-property-analysis)
9. [Module 6: Listing Management](#module-6-listing-management)
10. [Module 7: Reporting & Dashboards](#module-7-reporting--dashboards)
11. [Priority Ranking & Implementation Order](#priority-ranking)
12. [Data Architecture](#data-architecture)
13. [Tech Stack & Infrastructure](#tech-stack)

---

## The Math: What $1M/Year Requires <a name="the-math"></a>

To earn $1M/year as an industrial broker in Tulsa, here is the deal math assuming
you are at a firm with a graduated commission split (reaching 80/20 at top production):

### Sales Scenario
- Industrial sales: 3-5% total commission (typically 4%)
- Co-brokered (50/50 split): 2% to your side
- At 80/20 firm split: you keep 1.6% of sale price
- **Need ~$62.5M in sale volume/year**
- Example: 8-10 industrial sales averaging $6-8M each

### Leasing Scenario
- Industrial leasing: 5% of total lease consideration
- Co-brokered: 2.5% your side; at 80/20: you keep 2%
- **Need ~$50M in total lease consideration/year**
- Example: 10 leases of 50,000 SF at $10/SF NNN for 10-year terms

### Realistic Blended Scenario (Most Likely Path)
- Mix of sales and leasing, some dual-agency deals
- ~$30M in sales + ~$25M in lease consideration
- Plus renewal commissions (1-2%) on managed relationships
- **Key insight: every lead, every follow-up, every week of pipeline work matters.
  Automation that saves 10 hours/week = 500+ hours/year redirected to deal-making.**

### What Moves the Needle
| Activity | Impact on $1M Goal |
|----------|-------------------|
| More prospect touches per week | Direct: more deals in pipeline |
| Faster comp/market analysis | Win more listings with better presentations |
| Automated follow-up sequences | No leads fall through cracks |
| Commission/pipeline visibility | Focus effort on highest-value deals |
| Market intelligence alerts | Be first to know about opportunities |
| Professional marketing materials | Win more listings, attract tenants faster |

---

## Tulsa Industrial Market Context <a name="tulsa-market"></a>

### Current Market Data (as of Q1 2026)

**Tulsa MSA Overview (CBSA 46140):**
- Population: 1,044,757 (95th percentile nationally)
- Job growth YoY: 1.42% (91st percentile -- top 9% nationally)
- Labor force growth: 18.84% (98th percentile -- top 2%)
- GDP: $67.5B, growing at 8.6% YoY (80th percentile)
- Net migration: +12,079 people, +5,594 households
- Regional Price Parity: 89.2 (low cost of business -- 79th percentile for affordability)
- Composite CRE score: 77.8, ranked #43 nationally
- Market tier: Secondary
- Supply/demand balance: Balanced

**Industrial-Specific:**
- Vacancy rate: ~2.3% (near all-time low, sub-3%)
- Cap rates: 4.84% (Class A) to 6.71% (Class C), averaging ~5.2%
- Cap rate trend: compressed 5 bps in Q1 2025
- Industrial is the top-performing asset class in the market

**Key Demand Drivers:**
- Manufacturing expansion
- Data center development (META, Google multi-billion dollar Oklahoma projects)
- UAE $4B aluminum smelter at Port of Inola
- Aerospace and biotechnology sector growth
- Logistics/distribution (e-commerce driven)
- Energy sector traditional strength

**Market Strengths for an Industrial Broker:**
- Extremely tight supply (2.3% vacancy) = landlord's market
- Strong in-migration bringing new businesses
- Low cost of living attracts corporate relocations
- GDP growth at 8.6% signals expanding demand
- Diverse industrial base (not single-sector dependent)

**Market Risks:**
- High natural disaster count (98th percentile -- tornado alley)
- Small airport limits connectivity (may affect institutional investor interest)
- Migration income gap is slightly negative (lower-income in-migration)

---

## System Architecture Overview <a name="architecture"></a>

```
GitHub Repository (CRE-Automation)
|
|-- src/
|   |-- crm/              # Lead & contact management
|   |-- market/            # Market research & data collection
|   |-- pipeline/          # Deal tracking & commission forecasting
|   |-- comms/             # Email automation & AI drafting
|   |-- analysis/          # Property & financial analysis
|   |-- listings/          # Listing management & marketing
|   |-- reports/           # Automated reporting
|   |-- shared/            # Shared utilities, models, config
|
|-- data/
|   |-- contacts.json      # CRM data (or SQLite DB)
|   |-- properties.json    # Property database
|   |-- deals.json         # Pipeline data
|   |-- comps.json         # Comparable transactions
|   |-- market/            # Market data snapshots
|
|-- templates/
|   |-- emails/            # Email templates (Jinja2)
|   |-- reports/           # Report templates
|   |-- marketing/         # Listing flyer templates
|
|-- .github/
|   |-- workflows/         # GitHub Actions automation
|       |-- daily.yml      # Daily market checks, follow-up reminders
|       |-- weekly.yml     # Weekly reports, pipeline review
|       |-- monthly.yml    # Monthly market reports, commission reconciliation
|
|-- config/
|   |-- settings.yaml      # Configuration
|   |-- prompts/           # LLM prompt templates
|
|-- tests/
```

**Core Principles:**
1. **Human-in-the-loop by default** -- AI drafts, human approves
2. **GitHub Actions as scheduler** -- cron-driven automations
3. **GitHub Issues as task queue** -- actions create issues for human review
4. **SQLite for simplicity** -- single-file database, no server needed
5. **Python everywhere** -- one language, one ecosystem

---

## Module 1: Lead Management & CRM <a name="module-1-lead-management--crm"></a>

### Why This Matters Most
In a market with 2.3% industrial vacancy, every property owner and every tenant
looking for space represents a scarce, high-value opportunity. The broker who
systematically tracks and nurtures the most relationships wins.

### Specific Automations

**1.1 Contact Database with Industrial-Specific Fields**
- Save 3-5 hrs/week on manual tracking
- AI value: Enrich contacts from public records, news mentions
- Human-in-the-loop: Relationship scoring, personal notes, deal strategy

Data structure:
```python
Contact = {
    "id": str,                    # UUID
    "type": "owner" | "tenant" | "buyer" | "investor" | "developer",
    "company": str,
    "name": str,
    "title": str,
    "email": str,
    "phone": str,
    "properties_owned": [str],    # Property IDs
    "properties_leased": [str],
    "lease_expiration_dates": [date],  # CRITICAL for industrial
    "square_footage_needs": {
        "min_sf": int,
        "max_sf": int,
        "clear_height": int,      # Industrial-specific
        "dock_doors": int,         # Industrial-specific
        "rail_access": bool,       # Industrial-specific
        "crane_capacity": int,     # Industrial-specific (tons)
        "power_requirements": str, # Industrial-specific (amps/voltage)
        "yard_space": bool,        # Industrial-specific
    },
    "industry_sector": str,       # manufacturing, logistics, data center, etc.
    "budget_range": {"min": float, "max": float},
    "preferred_submarkets": [str], # Tulsa industrial corridors
    "last_contact_date": date,
    "next_follow_up": date,
    "contact_frequency": str,     # weekly, monthly, quarterly
    "lead_score": int,            # 1-100
    "lead_source": str,
    "notes": [{"date": date, "text": str}],
    "tags": [str],
}
```

**1.2 Automated Lead Scoring** (AI-powered)
- Score leads based on: lease expiration proximity, company growth signals,
  market activity, engagement history, property ownership size
- GitHub Action: Daily cron re-scores all leads, creates Issues for
  high-score leads that need immediate attention
- Human-in-the-loop: Override scores, add qualitative factors

**1.3 Lease Expiration Tracking** (Highest-impact single automation)
- In a 2.3% vacancy market, tenants facing lease expirations are your #1 lead source
- Scrape/track lease expirations from public records, CoStar data, personal knowledge
- GitHub Action: Weekly alert for leases expiring in 6, 12, 18, 24 months
- Creates prioritized call lists as GitHub Issues

**1.4 Ownership Change Alerts**
- Monitor county assessor records for industrial property transfers
- New owners often mean new brokerage relationships
- GitHub Action: Weekly check of Tulsa County records

**1.5 Company Growth / News Monitoring**
- Track Tulsa-area industrial companies for expansion signals
- AI value: LLM summarizes news articles, flags expansion keywords
- Sources: Tulsa World, Journal Record, BizJournals, press releases
- Human-in-the-loop: Decide which signals warrant outreach

### Tulsa Industrial Submarkets to Track
- Tulsa Port of Catoosa / Port of Inola corridor
- I-44 West Industrial Corridor
- Broken Arrow Industrial
- East Tulsa / 11th Street Corridor
- Jenks / South Tulsa
- Sand Springs
- Owasso / North Tulsa

---

## Module 2: Market Research Automation <a name="module-2-market-research-automation"></a>

### Why This Matters
Being "the market expert" is what wins listings. If you can present current data
faster and more accurately than competitors, you win. In the Tulsa industrial
market with 2.3% vacancy and massive demand drivers, the data story is compelling.

### Specific Automations

**2.1 Comparable Transaction Database**
- Save 5-8 hrs/week on comp research
- AI value: Extract comp data from broker reports, LoopNet, CoStar
- Human-in-the-loop: Validate comps, add context (e.g., "seller was motivated")

```python
Comp = {
    "id": str,
    "type": "sale" | "lease",
    "address": str,
    "submarket": str,
    "date": date,
    "property_type": "warehouse" | "manufacturing" | "flex" | "distribution" | "cold_storage",
    "building_sf": int,
    "land_acres": float,
    "year_built": int,
    # Sale-specific
    "sale_price": float,
    "price_per_sf": float,
    "cap_rate": float,
    "noi": float,
    # Lease-specific
    "rental_rate_sf": float,
    "lease_type": "NNN" | "gross" | "modified_gross",
    "lease_term_months": int,
    "ti_allowance_sf": float,
    "free_rent_months": int,
    "escalations": str,
    # Industrial specs
    "clear_height": int,
    "dock_doors": int,
    "drive_in_doors": int,
    "rail_served": bool,
    "crane_capacity": int,
    "power": str,
    "sprinkler": bool,
    "yard_space_acres": float,
    # Meta
    "source": str,
    "verified": bool,
    "broker_notes": str,
}
```

**2.2 Automated Market Snapshots**
- GitHub Action: Monthly pull of Tulsa industrial market data
- Aggregate vacancy, absorption, rental rates, construction pipeline
- AI value: Generate narrative market summary from raw data
- Output: Market report PDF + email-ready summary
- Human-in-the-loop: Review narrative, add personal market perspective

**2.3 Rental Rate Tracker**
- Track asking rates by submarket, building class, and size range
- Important industrial breakpoints:
  - Under 10,000 SF (small bay)
  - 10,000 - 50,000 SF (mid-bay)
  - 50,000 - 100,000 SF (bulk)
  - 100,000+ SF (big box / distribution)
- GitHub Action: Quarterly trend analysis with charts

**2.4 Construction Pipeline Monitor**
- Track new industrial construction in Tulsa MSA
- Planned, under construction, delivered
- AI value: Cross-reference with absorption data to predict future vacancy
- Critical for advising clients on timing

**2.5 Economic Indicator Dashboard**
- Auto-pull: Tulsa employment data, building permits, migration stats
- Already have strong data foundation from Orbis:
  - Job growth: 1.42% (top 9%)
  - GDP growth: 8.62% (top 20%)
  - Net migration: +12,079 people
- AI value: Translate raw numbers into client-facing talking points
- Human-in-the-loop: Select which metrics to emphasize per client

---

## Module 3: Deal Pipeline & Commission Tracking <a name="module-3-deal-pipeline--commission-tracking"></a>

### Why This Matters
Without pipeline visibility, you cannot prioritize. A $1M/year broker must
know at all times: what is closing soon, what needs attention, what is the
12-month forecast.

### Deal Stages (Industrial-Specific)

```python
DEAL_STAGES = [
    "prospect",           # Initial contact, qualification
    "needs_analysis",     # Understanding requirements (SF, clear height, etc.)
    "property_tour",      # Showing properties / site visits
    "proposal",           # LOI or proposal submitted
    "negotiation",        # Counter-offers, lease/purchase negotiation
    "due_diligence",      # Inspections, environmental (Phase I/II), title
    "documentation",      # Lease/purchase agreement drafting
    "closing",            # Execution and funding
    "closed_won",         # Commission earned
    "closed_lost",        # Deal fell through (track reason)
]
```

### Specific Automations

**3.1 Deal Tracker with Commission Forecasting**
- Save 2-3 hrs/week on pipeline management
- AI value: Predict close probability based on stage, time-in-stage, deal characteristics
- Human-in-the-loop: Adjust probabilities, set priorities

```python
Deal = {
    "id": str,
    "type": "sale" | "lease" | "buyer_rep" | "tenant_rep",
    "stage": str,
    "contacts": [str],           # Contact IDs (buyer, seller, tenant, landlord)
    "property_id": str,
    "representation": "landlord" | "tenant" | "buyer" | "seller" | "dual",
    # Property details
    "address": str,
    "square_footage": int,
    "submarket": str,
    # Financial
    "sale_price": float,         # For sales
    "lease_rate_sf": float,      # For leases
    "lease_term_months": int,
    "total_consideration": float,
    # Commission
    "gross_commission_pct": float,
    "co_broker_split": float,     # Usually 50%
    "firm_split": float,          # Based on production tier
    "estimated_commission": float, # Net to broker
    # Timeline
    "date_created": date,
    "stage_entered_date": date,
    "expected_close_date": date,
    "actual_close_date": date,
    "days_in_pipeline": int,
    # Probability
    "close_probability": float,   # 0.0 to 1.0
    "weighted_commission": float,  # estimated * probability
    # Notes
    "next_action": str,
    "next_action_date": date,
    "notes": [{"date": date, "text": str}],
    "lost_reason": str,          # If closed_lost
}
```

**3.2 Commission Tier Calculator**
- Track YTD gross commission vs. firm split tiers
- Show: "You are $X away from the next split tier"
- This directly incentivizes pushing to close the next deal

**3.3 Pipeline Health Alerts**
- GitHub Action: Weekly pipeline review
- Flag deals stuck in a stage too long
- Flag pipeline gaps (not enough early-stage deals to hit annual target)
- Calculate: "At current close rate, you are on track for $X this year"
- Human-in-the-loop: Weekly review of flagged items

**3.4 Win/Loss Analysis**
- AI value: Analyze closed-lost deals for patterns
- What submarkets, deal sizes, property types have best win rates?
- Quarterly review with recommendations

**3.5 Annual Goal Tracking Dashboard**
- Monthly targets needed to reach $1M
- Rolling 12-month projection
- Comparison to prior year

---

## Module 4: Communication Automation <a name="module-4-communication-automation"></a>

### Why This Matters
A $1M broker needs to maintain 200+ active relationships. At 2-4 touches per
month per relationship, that is 400-800+ communications monthly. Without
automation, it is physically impossible.

### Specific Automations

**4.1 AI-Drafted Prospecting Emails** (Highest AI value)
- LLM drafts personalized outreach based on contact context
- Inputs: contact profile, their properties, lease expirations, market data, recent news
- Output: Draft email in GitHub Issue for human review
- Human-in-the-loop: ALWAYS review and personalize before sending
- Template categories:
  - Cold outreach to industrial property owners
  - Lease expiration proactive outreach
  - New listing announcement
  - Market update sharing
  - Post-meeting follow-up
  - Quarterly check-in

**4.2 Follow-Up Sequence Engine**
- Define sequences: Day 1, Day 3, Day 7, Day 14, Day 30
- GitHub Action: Daily check for contacts due for follow-up
- Creates Issue with draft message for each follow-up
- Tracks: opens, responses, meetings booked
- Human-in-the-loop: Approve each send, customize as needed

**4.3 Market Update Newsletter**
- Monthly automated newsletter with Tulsa industrial market data
- AI value: Generate narrative from data (vacancy, rates, notable deals)
- Include: recent comps, new listings, market outlook
- Human-in-the-loop: Review content, add personal commentary, approve send

**4.4 Event-Triggered Communications**
- New listing matches a buyer's criteria -> draft "heads up" email
- Property comp closes -> draft update to relevant owners
- Contact's company in the news -> draft congratulatory outreach
- Lease expiration 12 months out -> draft proactive advisory

**4.5 Meeting Prep Automation**
- Before any meeting, auto-generate briefing:
  - Contact history and notes
  - Their properties and lease dates
  - Recent comps in their submarket
  - Market data relevant to their situation
- AI value: Generate talking points and suggested discussion topics
- Human-in-the-loop: Review, add personal strategy

### Email Template Data Structure
```python
EmailTemplate = {
    "id": str,
    "name": str,
    "category": str,           # prospecting, follow_up, market_update, etc.
    "subject_template": str,   # Jinja2 template
    "body_template": str,      # Jinja2 template
    "variables": [str],        # Required context variables
    "ai_enhancement": bool,    # Whether to run through LLM for personalization
    "sequence_position": int,  # Position in follow-up sequence (if applicable)
    "days_after_previous": int,
}
```

---

## Module 5: Property Analysis <a name="module-5-property-analysis"></a>

### Why This Matters
Speed and accuracy in property analysis wins listings and closes deals.
Industrial properties have unique analysis requirements beyond standard CRE.

### Specific Automations

**5.1 Industrial Property Valuation Calculator**
- Inputs: building SF, land acres, specs, rental income, expenses
- Outputs: NOI, cap rate valuation, price/SF comparison, replacement cost estimate
- AI value: Generate narrative valuation opinion from calculations
- Human-in-the-loop: Adjust assumptions, validate against local knowledge

```python
PropertyAnalysis = {
    "property_id": str,
    "address": str,
    "analysis_date": date,
    # Physical
    "building_sf": int,
    "land_sf": int,
    "land_to_building_ratio": float,
    "year_built": int,
    "clear_height": int,
    "construction_type": str,
    "condition": str,
    # Income approach
    "gross_potential_income": float,
    "vacancy_loss": float,         # Use market vacancy (2.3% currently)
    "effective_gross_income": float,
    "operating_expenses": {
        "taxes": float,
        "insurance": float,
        "cam": float,
        "management": float,
        "reserves": float,
    },
    "noi": float,
    # Valuation
    "market_cap_rate": float,      # 4.84% - 6.71% by class
    "indicated_value_income": float,
    "price_per_sf": float,
    "price_per_acre_land": float,
    # Comparables
    "comparable_sales": [str],     # Comp IDs
    "comparable_leases": [str],
    "indicated_value_comps": float,
    # Reconciliation
    "final_value_opinion": float,
    "value_range": {"low": float, "high": float},
}
```

**5.2 Quick Comp Analysis Tool**
- Input an address, get instant comp pull from local database
- Filter by: distance, SF range, date range, property type
- AI value: Rank comps by relevance, explain adjustments needed
- Output: Formatted comp report ready for client presentation

**5.3 Lease vs. Buy Analysis**
- For tenant reps: should client lease or buy?
- NPV analysis, tax implications overview, flexibility analysis
- AI value: Generate plain-English summary of financial analysis
- Human-in-the-loop: Tax and legal caveats require broker judgment

**5.4 Investment Return Calculator**
- Cash-on-cash return, IRR, equity multiple projections
- Debt service analysis at current interest rates
- Sensitivity analysis: what if vacancy goes from 2.3% to 5%?
- AI value: Scenario narrative generation

**5.5 Environmental / Due Diligence Checklist**
- Industrial-specific: Phase I/II environmental assessment tracking
- Zoning verification for intended use
- Utility adequacy (power, water, sewer for industrial use)
- Flood zone / tornado risk assessment (relevant for Tulsa)

---

## Module 6: Listing Management <a name="module-6-listing-management"></a>

### Why This Matters
In a 2.3% vacancy market, listings are gold. Professional marketing of each
listing maximizes exposure and demonstrates value to the owner, leading to
referrals and repeat business.

### Specific Automations

**6.1 AI-Generated Property Descriptions**
- Input: property specs, photos, location details
- AI value: Generate compelling listing descriptions tailored to industrial users
- Multiple versions: LoopNet/CoStar, email blast, social media, flyer
- Human-in-the-loop: Review for accuracy, add broker insights

**6.2 Listing Flyer Generator**
- Auto-populate template with property data and photos
- Include: aerial/satellite view, floor plan, location map
- Output: PDF flyer ready for distribution
- Tool: Python + reportlab or weasyprint for PDF generation

**6.3 Listing Distribution Automation**
- One-click distribution to:
  - LoopNet / CoStar (manual, but prep the data)
  - Email blast to matching contacts in CRM
  - Crexi, CREXi, other listing platforms
- Match listings to buyer/tenant profiles automatically
- GitHub Action: When new listing added, auto-match and draft outreach

**6.4 Listing Activity Tracker**
- Track: inquiries, tours, offers per listing
- Automated owner reporting: weekly/biweekly activity updates
- AI value: Draft owner update emails with activity summary
- Human-in-the-loop: Add strategy recommendations

**6.5 Listing Status Pipeline**
```python
LISTING_STAGES = [
    "prospect",         # Pursuing the listing
    "pitch",            # Listing presentation scheduled/delivered
    "signed",           # Listing agreement executed
    "pre_market",       # Preparing marketing materials
    "active",           # On market, actively marketing
    "under_contract",   # LOI/contract accepted
    "due_diligence",    # Buyer/tenant completing DD
    "closed",           # Transaction completed
    "expired",          # Listing expired without closing
    "withdrawn",        # Owner withdrew listing
]
```

---

## Module 7: Reporting & Dashboards <a name="module-7-reporting--dashboards"></a>

### Why This Matters
A $1M broker operates like a business. Weekly and monthly reporting ensures
you are making data-driven decisions about where to spend your time.

### Specific Automations

**7.1 Weekly Activity Report** (GitHub Action: Every Monday 7am)
- Calls made / emails sent / meetings held
- New leads added
- Deals advanced to next stage
- Commissions closing this month
- Upcoming follow-ups due
- AI value: Generate "focus areas for this week" recommendations

**7.2 Monthly Pipeline Report** (GitHub Action: 1st of month)
- Pipeline by stage with weighted forecast
- Closed deals MTD/YTD
- Commission earned vs. annual goal
- Win/loss ratio by deal type
- Submarket performance analysis
- AI value: Trend analysis and projections

**7.3 Monthly Market Report** (GitHub Action: 5th of month)
- Tulsa industrial vacancy, absorption, rental rates
- Notable transactions
- Construction pipeline updates
- Economic indicators (jobs, migration, permits)
- AI value: Narrative market commentary
- Human-in-the-loop: Add personal market perspective
- Distribution: Email to full contact database

**7.4 Quarterly Business Review**
- Deep analysis of past quarter performance
- Goal tracking vs. $1M annual target
- Client relationship health scores
- Lead source ROI analysis
- AI value: Pattern recognition, strategic recommendations

**7.5 Owner Reports** (Per-listing, weekly/biweekly)
- Listing activity: showings, inquiries, offers
- Market comp updates
- Marketing activity summary
- AI value: Draft professional owner report
- Human-in-the-loop: Add strategy and recommendations

---

## Priority Ranking & Implementation Order <a name="priority-ranking"></a>

Based on impact toward the $1M goal and implementation complexity:

### Phase 1: Foundation (Weeks 1-4) -- HIGHEST IMPACT
1. **CRM / Contact Database** (Module 1.1)
   - Without this, nothing else works
   - SQLite database + Python CRUD operations
   - Import existing contacts

2. **Deal Pipeline Tracker** (Module 3.1)
   - Know your numbers, forecast commissions
   - Commission calculator with firm split tiers

3. **Lease Expiration Alerts** (Module 1.3)
   - Single highest-ROI automation for an industrial broker
   - In a 2.3% vacancy market, tenants approaching expiration NEED a broker

### Phase 2: Outreach Engine (Weeks 5-8) -- HIGH IMPACT
4. **Follow-Up Sequence Engine** (Module 4.2)
   - Stop losing leads to forgotten follow-ups
   - GitHub Actions daily cron + Issue creation

5. **AI Email Drafting** (Module 4.1)
   - Personalized outreach at scale
   - LLM integration with human approval workflow

6. **Contact Scoring & Prioritization** (Module 1.2)
   - Focus time on highest-probability leads

### Phase 3: Market Intelligence (Weeks 9-12) -- MEDIUM-HIGH IMPACT
7. **Comp Database** (Module 2.1)
   - Build institutional knowledge over time
   - Win listings with superior market data

8. **Market Snapshot Reports** (Module 2.2 + 7.3)
   - Monthly newsletter builds credibility
   - Positions you as the Tulsa industrial expert

9. **Property Analysis Calculator** (Module 5.1)
   - Speed up BOV (Broker Opinion of Value) delivery

### Phase 4: Professional Polish (Weeks 13-16) -- MEDIUM IMPACT
10. **Listing Flyer Generator** (Module 6.2)
11. **Weekly Activity Reports** (Module 7.1)
12. **Pipeline Health Alerts** (Module 3.3)

### Phase 5: Advanced Intelligence (Ongoing)
13. **Company News Monitoring** (Module 1.5)
14. **Construction Pipeline Tracker** (Module 2.4)
15. **Win/Loss Analysis** (Module 3.4)
16. **Meeting Prep Automation** (Module 4.5)

---

## Data Architecture <a name="data-architecture"></a>

### Database: SQLite (single file, zero configuration)

```sql
-- Core tables
CREATE TABLE contacts (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,  -- owner, tenant, buyer, investor, developer
    company TEXT,
    first_name TEXT,
    last_name TEXT,
    title TEXT,
    email TEXT,
    phone TEXT,
    industry_sector TEXT,
    lead_score INTEGER DEFAULT 50,
    lead_source TEXT,
    contact_frequency TEXT DEFAULT 'monthly',
    last_contact_date TEXT,
    next_follow_up TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE contact_requirements (
    id TEXT PRIMARY KEY,
    contact_id TEXT REFERENCES contacts(id),
    min_sf INTEGER,
    max_sf INTEGER,
    clear_height_ft INTEGER,
    dock_doors_needed INTEGER,
    rail_access_needed BOOLEAN,
    crane_capacity_tons INTEGER,
    power_requirements TEXT,
    yard_space_needed BOOLEAN,
    preferred_submarkets TEXT,  -- JSON array
    budget_min REAL,
    budget_max REAL,
    transaction_type TEXT  -- buy, lease, either
);

CREATE TABLE properties (
    id TEXT PRIMARY KEY,
    address TEXT NOT NULL,
    city TEXT DEFAULT 'Tulsa',
    state TEXT DEFAULT 'OK',
    zip TEXT,
    submarket TEXT,
    property_type TEXT,  -- warehouse, manufacturing, flex, distribution, cold_storage
    building_sf INTEGER,
    land_acres REAL,
    year_built INTEGER,
    clear_height_ft INTEGER,
    dock_doors INTEGER,
    drive_in_doors INTEGER,
    rail_served BOOLEAN,
    crane_capacity_tons INTEGER,
    power TEXT,
    sprinkler BOOLEAN,
    yard_space_acres REAL,
    zoning TEXT,
    owner_contact_id TEXT REFERENCES contacts(id),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE deals (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,  -- sale, lease, buyer_rep, tenant_rep
    stage TEXT NOT NULL DEFAULT 'prospect',
    property_id TEXT REFERENCES properties(id),
    representation TEXT,  -- landlord, tenant, buyer, seller, dual
    square_footage INTEGER,
    sale_price REAL,
    lease_rate_sf REAL,
    lease_term_months INTEGER,
    total_consideration REAL,
    gross_commission_pct REAL,
    co_broker_split REAL DEFAULT 0.5,
    firm_split REAL,
    estimated_net_commission REAL,
    close_probability REAL DEFAULT 0.5,
    weighted_commission REAL,
    expected_close_date TEXT,
    actual_close_date TEXT,
    next_action TEXT,
    next_action_date TEXT,
    lost_reason TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE deal_contacts (
    deal_id TEXT REFERENCES deals(id),
    contact_id TEXT REFERENCES contacts(id),
    role TEXT,  -- buyer, seller, tenant, landlord, attorney, lender
    PRIMARY KEY (deal_id, contact_id, role)
);

CREATE TABLE comps (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,  -- sale, lease
    address TEXT,
    submarket TEXT,
    transaction_date TEXT,
    property_type TEXT,
    building_sf INTEGER,
    land_acres REAL,
    year_built INTEGER,
    -- Sale fields
    sale_price REAL,
    price_per_sf REAL,
    cap_rate REAL,
    noi REAL,
    -- Lease fields
    rental_rate_sf REAL,
    lease_type TEXT,  -- NNN, gross, modified_gross
    lease_term_months INTEGER,
    ti_allowance_sf REAL,
    free_rent_months INTEGER,
    escalations TEXT,
    -- Industrial specs
    clear_height_ft INTEGER,
    dock_doors INTEGER,
    rail_served BOOLEAN,
    crane_capacity_tons INTEGER,
    -- Meta
    source TEXT,
    verified BOOLEAN DEFAULT FALSE,
    broker_notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE activities (
    id TEXT PRIMARY KEY,
    contact_id TEXT REFERENCES contacts(id),
    deal_id TEXT REFERENCES deals(id),
    type TEXT,  -- call, email, meeting, tour, proposal, note
    date TEXT DEFAULT CURRENT_TIMESTAMP,
    summary TEXT,
    follow_up_date TEXT,
    follow_up_action TEXT
);

CREATE TABLE commissions (
    id TEXT PRIMARY KEY,
    deal_id TEXT REFERENCES deals(id),
    gross_amount REAL,
    co_broker_amount REAL,
    firm_amount REAL,
    net_to_broker REAL,
    date_earned TEXT,
    date_paid TEXT,
    invoice_number TEXT
);

-- Key indexes
CREATE INDEX idx_contacts_type ON contacts(type);
CREATE INDEX idx_contacts_next_followup ON contacts(next_follow_up);
CREATE INDEX idx_contacts_lead_score ON contacts(lead_score DESC);
CREATE INDEX idx_deals_stage ON deals(stage);
CREATE INDEX idx_deals_close_date ON deals(expected_close_date);
CREATE INDEX idx_comps_date ON comps(transaction_date);
CREATE INDEX idx_comps_submarket ON comps(submarket);
CREATE INDEX idx_activities_contact ON activities(contact_id);
CREATE INDEX idx_activities_date ON activities(date);
```

---

## Tech Stack & Infrastructure <a name="tech-stack"></a>

### Core
- **Python 3.11+** -- all application code
- **SQLite** -- database (via `sqlite3` stdlib, no dependencies)
- **GitHub Actions** -- scheduling and automation runner
- **GitHub Issues** -- human-in-the-loop task queue

### Key Python Libraries
```
# Data & Analysis
pandas              # Data manipulation
matplotlib          # Charts for reports
jinja2              # Template rendering (emails, reports)

# AI / LLM
openai              # GPT-4 for drafting, analysis, scoring
anthropic           # Claude as alternative/backup

# PDF & Documents
weasyprint          # HTML-to-PDF for flyers and reports
python-docx         # Word doc generation if needed

# Communication
sendgrid            # Email sending (or smtp)
twilio              # SMS reminders (optional)

# Data Collection
requests            # API calls
beautifulsoup4      # Web scraping (county records, etc.)
feedparser          # RSS feeds for news monitoring

# Testing
pytest              # Unit and integration tests
```

### GitHub Actions Workflows

**Daily (6:00 AM CT):**
- Check for follow-ups due today -> create Issues
- Check lease expirations entering alert windows -> create Issues
- Re-score leads based on activity

**Weekly (Monday 7:00 AM CT):**
- Generate weekly activity report
- Pipeline health check -> flag stale deals
- Owner listing activity reports
- Scan for new county property transfers

**Monthly (1st of month, 8:00 AM CT):**
- Generate monthly pipeline report
- Commission reconciliation
- Market data pull and market report generation
- Contact database health check (stale contacts, missing data)

**Quarterly:**
- Business review report generation
- Win/loss analysis
- Lead source ROI analysis

### Human-in-the-Loop Workflow via GitHub Issues

All AI-generated content follows this flow:
1. GitHub Action runs automation
2. Creates GitHub Issue with draft content (email, report, alert)
3. Issue is labeled by type: `email-draft`, `alert`, `report`, `review-needed`
4. Broker reviews Issue on phone/computer
5. Approves (closes issue) or edits and approves
6. Approved actions are executed (email sent, data updated, etc.)

This ensures:
- Nothing goes to a client without human review
- Full audit trail of all communications
- Mobile-friendly (GitHub mobile app)
- No complex UI to build -- GitHub IS the UI

---

## Key Insight: What Separates a $1M Broker from a $200K Broker

The fundamental difference is **systematic relationship management at scale**.
A $200K broker handles maybe 50 relationships manually. A $1M broker needs
200-300+ active relationships, all nurtured consistently. The automation system
is the multiplier that makes this physically possible.

In the Tulsa industrial market specifically:
- 2.3% vacancy means every tenant and owner relationship is precious
- Data center and manufacturing expansion creates time-sensitive opportunities
- Being first with market intelligence wins listings
- Professional, consistent communication builds reputation as the go-to broker

The automation system does not replace the broker's expertise, relationships,
or judgment. It amplifies those things by handling the repetitive, time-consuming
tasks that prevent a great broker from operating at maximum capacity.
