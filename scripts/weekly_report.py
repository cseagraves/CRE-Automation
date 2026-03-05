#!/usr/bin/env python3
"""Generate weekly pipeline and activity report.

Creates a comprehensive weekly report covering pipeline status,
YTD commission progress, contact health, and listing inventory.
Used by the weekly GitHub Actions workflow.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cre_automation.models import init_db
from cre_automation.reporting import generate_weekly_report, format_report_text


def main():
    db_path = os.environ.get("CRE_DB_PATH", "data/cre_automation.db")
    if not os.path.exists(db_path):
        print("No database found. Skipping report generation.")
        return

    session = init_db(db_path)
    report = generate_weekly_report(session)
    text = format_report_text(report)

    print(text)

    with open("weekly_report.txt", "w") as f:
        f.write(text)

    session.close()


if __name__ == "__main__":
    main()
