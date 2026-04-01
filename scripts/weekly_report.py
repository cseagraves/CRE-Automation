#!/usr/bin/env python3
"""Generate weekly pipeline and activity report.

Creates a comprehensive weekly report covering pipeline status,
YTD commission progress, contact health, and listing inventory.
Used by the weekly GitHub Actions workflow.
"""

import os
import sys

_SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, _SRC)

from cre_automation.env_support import (  # noqa: E402
    ensure_database_parent_dir,
    load_dotenv_from_project_root,
)
from cre_automation.models import init_db  # noqa: E402

load_dotenv_from_project_root()
from cre_automation.reporting import generate_weekly_report, format_report_text


def main():
    db_path = os.path.abspath(
        os.environ.get(
            "CRE_DB_PATH",
            os.path.join(os.path.dirname(__file__), "..", "data", "cre_automation.db"),
        )
    )
    ensure_database_parent_dir(db_path)
    session = init_db(db_path)
    report = generate_weekly_report(session)
    text = format_report_text(report)

    print(text)

    with open("weekly_report.txt", "w") as f:
        f.write(text)

    session.close()


if __name__ == "__main__":
    main()
