# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

CRE Automation is a Python library for commercial real estate CRM and automation, designed for an industrial broker operating in the Tulsa, OK market. It provides lead scoring, deal tracking with tiered commission calculations, AI-drafted communications (human-in-the-loop), market research/comp analysis, and automated reporting — all backed by SQLAlchemy/SQLite.

## Commands

```bash
# Install (editable, with dev deps)
pip install -e ".[dev]"

# Run all tests
pytest tests/ -v --tb=short

# Run a single test file
pytest tests/test_deals.py -v

# Run a single test by name
pytest tests/ -k "test_name" -v

# Tests with coverage
pytest tests/ --cov=cre_automation --cov-report=term-missing

# Local demo: seed DB, preflight, then scripts (.env auto-loaded from repo root)
python scripts/seed_demo.py
python scripts/demo_check.py
python scripts/daily_followups.py
python scripts/weekly_report.py
CONTACT_ID=1 python scripts/generate_draft.py
```

## Architecture

**Package** (`src/cre_automation/`): Installable Python package (setuptools, `pyproject.toml`). Source root is `src/` — pytest is configured with `pythonpath = ["src"]`.

**Core modules and their responsibilities:**

- `models.py` — SQLAlchemy ORM models (Contact, Property, Deal, Activity, Communication, CompSale, MarketSnapshot) with enums for all domain types. Also provides `init_db()` which creates tables and returns a session. All models share a single `Base`.
- `leads.py` — Lead scoring (0-100 composite score from recency, activity volume, deal-stage progression, contact type), follow-up management, pipeline summary, and lead prioritization. Score thresholds: HOT >= 70, WARM >= 40.
- `deals.py` — Deal lifecycle with enforced forward-only stage transitions, tiered lease commission calculator (6%/3%/1.5% tiers scaled by rate), sale commissions, cooperation splits, pipeline analytics, and commission forecasting by month/quarter.
- `communications.py` — 7 email templates for CRE scenarios (cold outreach, tour follow-up, listing proposal, market update, lease renewal, new listing, closing thank-you). AI drafting via **OpenRouter** (OpenAI Python client + `base_url` https://openrouter.ai/api/v1) with template fallback when `OPENROUTER_API_KEY` / `OPENAI_API_KEY` is unset. Human-in-the-loop approval workflow: DRAFT -> PENDING_REVIEW -> APPROVED -> SENT (or REJECTED).
- `market_research.py` — Comparable sale/lease search with filters, valuation helpers (income and comp approaches), market snapshot comparison, vacancy trends, and rent growth calculation. Defines `TULSA_SUBMARKETS` list.
- `reporting.py` — Activity summaries, pipeline reports, YTD commission tracking (against $1M default goal), contact health reports, listing inventory, and weekly report generation with plain-text formatting.

**Scripts** (`scripts/`): `daily_followups.py`, `weekly_report.py`, `generate_draft.py` (CI entry points), plus `seed_demo.py` and `demo_check.py` for local demos. Each calls `cre_automation.env_support.load_dotenv_from_project_root()` so `.env` at the repo root is loaded (`python-dotenv`). Config: `CRE_DB_PATH`, `CONTACT_ID`, `DRAFT_TYPE`, `OPENROUTER_API_KEY` / optional `OPENAI_API_KEY`.

**CI Workflows** (`.github/workflows/`):
- `tests.yml` — Runs on push to `main` and `claude/**` branches, plus PRs to `main`.
- `daily_followups.yml` — Cron at 7 AM CT weekdays, creates GitHub Issues with follow-up reports.
- `weekly_report.yml` / `ai_draft_review.yml` — Weekly reporting and AI draft review workflows.

## Key Patterns

- **Database**: All tests use in-memory SQLite (`create_engine("sqlite://")`) with fresh `Base.metadata.create_all()` per test session. The `init_db()` helper creates tables and returns a session.
- **Deal stage transitions**: Forward-only enforced by `_validate_stage_transition()`. Any stage can move to CLOSED_LOST. Terminal stages cannot transition further.
- **Commission tiers**: Lease commissions use a 3-tier structure scaled proportionally from the base rate. The `estimate_deal_commission()` function handles both lease and sale types with single/dual/coop representation modes.
- **AI fallback**: Communications module gracefully falls back to Jinja2-style template rendering when no LLM API key is set, so the system works without API keys.

## Environment Variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `CRE_DB_PATH` | SQLite database path | `data/cre_automation.db` |
| `OPENROUTER_API_KEY` | OpenRouter key for AI drafts | Falls back to templates |
| `OPENAI_API_KEY` | Legacy key if OpenRouter key unset | Falls back to templates |
| `CONTACT_ID` | Script target contact | Required for `generate_draft.py` |
| `DRAFT_TYPE` | Email template name | `cold_outreach_owner` |
