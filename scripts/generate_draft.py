#!/usr/bin/env python3
"""Generate AI-drafted communication for broker review.

Creates a draft email/message via OpenRouter (see ``OPENROUTER_API_KEY``), saves
output for human review. Used by the AI draft GitHub Actions workflow.

Environment: ``CRE_DB_PATH``, ``CONTACT_ID``, ``DRAFT_TYPE`` (template key),
optional ``PROPERTY_ID``, ``ADDITIONAL_CONTEXT``.
"""

import os
import sys

_SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, _SRC)

from cre_automation.env_support import (  # noqa: E402
    ensure_database_parent_dir,
    load_dotenv_from_project_root,
)
from cre_automation.models import init_db, Contact, Property  # noqa: E402

load_dotenv_from_project_root()

from cre_automation.communications import generate_ai_draft  # noqa: E402


def main() -> int:
    db_path = os.path.abspath(
        os.environ.get(
            "CRE_DB_PATH",
            os.path.join(os.path.dirname(__file__), "..", "data", "cre_automation.db"),
        )
    )
    ensure_database_parent_dir(db_path)
    draft_type = os.environ.get("DRAFT_TYPE", "cold_outreach_owner")
    contact_id = os.environ.get("CONTACT_ID")
    property_id = os.environ.get("PROPERTY_ID")
    additional_context = os.environ.get("ADDITIONAL_CONTEXT", "")

    if not contact_id:
        print("CONTACT_ID is required")
        return 1

    session = init_db(db_path)
    try:
        contact = session.query(Contact).get(int(contact_id))
        if not contact:
            print(f"Contact #{contact_id} not found")
            return 1

        property_obj = None
        if property_id:
            property_obj = session.query(Property).get(int(property_id))

        comm = generate_ai_draft(
            session=session,
            template_name=draft_type,
            contact=contact,
            property=property_obj,
            additional_context=additional_context,
        )

        lines = []
        lines.append("# AI-Generated Communication Draft")
        lines.append("")
        lines.append(f"**Type:** {draft_type}")
        lines.append(f"**To:** {contact.full_name} ({contact.email or 'no email'})")
        if property_obj:
            lines.append(f"**Property:** {property_obj.name} - {property_obj.address}")
        lines.append(f"**Status:** {comm.approval_status}")
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append(f"**Subject:** {comm.subject}")
        lines.append("")
        lines.append(comm.body)
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("> To approve this draft, comment 'APPROVED' on this issue.")
        lines.append("> To reject, comment 'REJECTED: [your feedback]'.")
        lines.append("> The broker should review and personalize before sending.")

        output = "\n".join(lines)
        print(output)

        with open("draft_output.txt", "w", encoding="utf-8") as f:
            f.write(output)

        session.commit()
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
