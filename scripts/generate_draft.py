#!/usr/bin/env python3
"""Generate AI-drafted communication for broker review.

Creates a draft email/message using AI, saves it for human review.
Used by the AI draft GitHub Actions workflow.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cre_automation.models import init_db, Contact, Property
from cre_automation.communications import generate_ai_draft, get_template


def main():
    db_path = os.environ.get("CRE_DB_PATH", "data/cre_automation.db")
    draft_type = os.environ.get("DRAFT_TYPE", "cold_outreach_owner")
    contact_id = os.environ.get("CONTACT_ID")
    property_id = os.environ.get("PROPERTY_ID")
    additional_context = os.environ.get("ADDITIONAL_CONTEXT", "")

    if not contact_id:
        print("CONTACT_ID is required")
        sys.exit(1)

    session = init_db(db_path)

    contact = session.query(Contact).get(int(contact_id))
    if not contact:
        print(f"Contact #{contact_id} not found")
        sys.exit(1)

    property_obj = None
    if property_id:
        property_obj = session.query(Property).get(int(property_id))

    # Generate draft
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

    with open("draft_output.txt", "w") as f:
        f.write(output)

    session.close()


if __name__ == "__main__":
    main()
