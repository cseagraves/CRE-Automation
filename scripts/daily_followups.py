#!/usr/bin/env python3
"""Generate daily follow-up reminders.

Creates a report of contacts needing follow-up today,
stale contacts, and hot leads requiring attention.
Used by the daily GitHub Actions workflow.
"""

import os
import sys
from datetime import date

_SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, _SRC)

from cre_automation.env_support import (  # noqa: E402
    ensure_database_parent_dir,
    load_dotenv_from_project_root,
)
from cre_automation.models import init_db  # noqa: E402

load_dotenv_from_project_root()
from cre_automation.leads import (
    get_contacts_needing_follow_up,
    get_stale_contacts,
    get_hot_leads,
)


def main():
    db_path = os.path.abspath(
        os.environ.get(
            "CRE_DB_PATH",
            os.path.join(os.path.dirname(__file__), "..", "data", "cre_automation.db"),
        )
    )
    ensure_database_parent_dir(db_path)
    session = init_db(db_path)
    today = date.today()

    lines = []
    lines.append(f"# Daily Follow-up Report - {today.isoformat()}")
    lines.append("")

    # Overdue follow-ups (past due + next 7 days)
    followups = get_contacts_needing_follow_up(session, include_past_due=True, days_ahead=0)
    lines.append(f"## Overdue Follow-ups ({len(followups)})")
    if followups:
        lines.append("| Contact | Days Overdue | Type | Last Contact |")
        lines.append("|---------|-------------|------|-------------|")
        for c in followups:
            days_overdue = (today - c.next_follow_up).days if c.next_follow_up else "N/A"
            last = c.last_contact_date.isoformat() if c.last_contact_date else "Never"
            lines.append(f"| {c.full_name} | {days_overdue} | {c.contact_type} | {last} |")
    else:
        lines.append("No overdue follow-ups!")
    lines.append("")

    # Today + upcoming follow-ups
    upcoming = get_contacts_needing_follow_up(session, include_past_due=False, days_ahead=1)
    lines.append(f"## Today's Follow-ups ({len(upcoming)})")
    if upcoming:
        for c in upcoming:
            lines.append(f"- **{c.full_name}** ({c.contact_type}) - {c.company or 'N/A'}")
    else:
        lines.append("No follow-ups scheduled for today.")
    lines.append("")

    # Hot leads (returns list of dicts)
    hot = get_hot_leads(session)
    lines.append(f"## Hot Leads ({len(hot)})")
    if hot:
        for entry in hot:
            c = entry["contact"]
            lines.append(f"- **{c.full_name}** - {c.company or 'N/A'} - {c.email or 'no email'}")
    lines.append("")

    # Stale contacts (no activity 30+ days)
    stale = get_stale_contacts(session, threshold_days=30)
    lines.append(f"## Stale Contacts - 30+ Days ({len(stale)})")
    if stale:
        for c in stale[:10]:
            days = c.days_since_contact() or "N/A"
            lines.append(f"- {c.full_name} ({days} days since contact)")
    lines.append("")

    report = "\n".join(lines)
    print(report)

    with open("follow_up_report.txt", "w") as f:
        f.write(report)

    session.close()


if __name__ == "__main__":
    main()
