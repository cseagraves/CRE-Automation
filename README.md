# CRE Automation

Commercial Real Estate CRM & Automation system for industrial brokerage in Tulsa, OK.

## Features

- **Lead Management** — Composite lead scoring (recency, activity, deal stage, contact type), follow-up tracking, stale contact detection, and prioritization
- **Deal Tracking** — Full deal lifecycle with enforced stage transitions, tiered lease commission calculator (6%/3%/1.5%), sale commissions, and cooperation splits
- **AI Communications** — AI-drafted emails via [OpenRouter](https://openrouter.ai/) (OpenAI-compatible API) with human-in-the-loop approval (Draft → Review → Approve → Send). Falls back to templates when no API key is set
- **Market Research** — Comparable sale/lease analysis, property valuation (income & comp approaches), vacancy trends, and rent growth calculations across Tulsa submarkets
- **Reporting** — Weekly pipeline reports, YTD commission tracking, contact health audits, and listing inventory summaries
- **CI Automation** — GitHub Actions for daily follow-up reminders (creates Issues), weekly reports, and AI draft review workflows

## Setup

```bash
# Install with dev dependencies
pip install -e ".[dev]"
```

**Requirements:** Python 3.10+

Copy [`.env.example`](.env.example) to `.env` and set at least `OPENROUTER_API_KEY` for AI drafts. CLI scripts load `.env` automatically from the repo root via `python-dotenv`.

## Local demo (everything on your machine)

1. **Install:** `pip install -e ".[dev]"`
2. **Secrets:** `.env` with `OPENROUTER_API_KEY` (and optional `CRE_DB_PATH`)
3. **Sample CRM data:** `python scripts/seed_demo.py`  
   - Re-run from scratch: `python scripts/seed_demo.py --reset` (deletes the SQLite file at `CRE_DB_PATH`)
4. **Preflight:** `python scripts/demo_check.py` — verifies DB, contacts, and OpenRouter
5. **Run the three automations:**
   - `python scripts/daily_followups.py` → prints report + `follow_up_report.txt`
   - `python scripts/weekly_report.py` → prints report + `weekly_report.txt`
   - AI draft (PowerShell):  
     `$env:CONTACT_ID="1"; $env:PROPERTY_ID="1"; python scripts/generate_draft.py`  
     → prints draft + `draft_output.txt` (uses OpenRouter when the key is set)

Default DB path is `data/cre_automation.db` (directory is created automatically).

## Usage

### Run Tests

```bash
pytest tests/ -v --tb=short

# With coverage
pytest tests/ --cov=cre_automation --cov-report=term-missing
```

### Scripts

Scripts are designed to run standalone or via GitHub Actions:

```bash
# Daily follow-up report
python scripts/daily_followups.py

# Weekly pipeline report
python scripts/weekly_report.py

# Generate AI communication draft
CONTACT_ID=1 DRAFT_TYPE=cold_outreach_owner python scripts/generate_draft.py
```

## Configuration

| Variable | Purpose | Default |
|----------|---------|---------|
| `CRE_DB_PATH` | SQLite database path | `data/cre_automation.db` |
| `OPENROUTER_API_KEY` | OpenRouter key for AI drafts ([get a key](https://openrouter.ai/settings/keys)) | Falls back to templates |
| `OPENAI_API_KEY` | Legacy fallback if `OPENROUTER_API_KEY` is unset | Falls back to templates |
| `OPENROUTER_HTTP_REFERER` | Optional app URL for OpenRouter attribution | — |
| `OPENROUTER_APP_TITLE` | Optional app title header for OpenRouter | — |
| `OPENROUTER_APP_CATEGORIES` | Optional comma-separated categories for OpenRouter | — |
| `CONTACT_ID` | Target contact for draft generation | Required for `generate_draft.py` |
| `DRAFT_TYPE` | Email template name | `cold_outreach_owner` |
| `ADDITIONAL_CONTEXT` | Extra context for AI drafts | Empty |

**GitHub Actions:** add repository secret `OPENROUTER_API_KEY` for the AI draft workflow. Model defaults to an OpenRouter slug (e.g. `openai/gpt-4o-mini`); override per call via code if needed.

## Email Templates

Seven built-in templates for common CRE scenarios:

- `cold_outreach_owner` — Initial contact with property owners
- `follow_up_tour` — Post-tour thank you
- `listing_proposal` — Listing presentation follow-up
- `market_update_investor` — Periodic market updates for investors
- `lease_renewal_reminder` — Upcoming lease renewal outreach
- `new_listing_announcement` — New listing alerts
- `thank_you_closing` — Post-closing congratulations

## Project Structure

```
src/cre_automation/
├── models.py            # SQLAlchemy ORM models & database setup
├── leads.py             # Lead scoring, follow-ups, pipeline summary
├── deals.py             # Deal lifecycle, commissions, analytics
├── communications.py    # Email templates & AI drafting
├── market_research.py   # Comps, valuation, market trends
└── reporting.py         # Reports & formatted output

scripts/                 # CLI entry points (daily / weekly / draft / seed_demo / demo_check)
tests/                   # pytest suite (in-memory SQLite)
.github/workflows/       # CI: tests, daily follow-ups, weekly reports
```
