"""AI-powered communication drafting for CRE brokerage.

Human-in-the-loop workflow: AI drafts messages, broker reviews and approves
before sending. Designed for industrial CRE brokerage in Tulsa, OK.
"""

import os
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from cre_automation.models import (
    Contact,
    Communication,
    Property,
    Deal,
    CommApprovalStatus,
    ContactType,
    DealStage,
)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_BROKER_NAME: str = "Your Name"
# OpenRouter model slug (see https://openrouter.ai/models)
DEFAULT_AI_MODEL: str = "openai/gpt-4o-mini"

OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"


# ---------------------------------------------------------------------------
# Email Templates
# ---------------------------------------------------------------------------

EMAIL_TEMPLATES: dict[str, dict[str, str]] = {
    "cold_outreach_owner": {
        "subject": "Interest in Your Property at {property_address}",
        "body": (
            "Dear {contact_name},\n\n"
            "My name is {broker_name} and I am an industrial real estate broker "
            "serving the Tulsa, OK market. I came across your property at "
            "{property_address} and wanted to reach out.\n\n"
            "The Tulsa industrial market is experiencing strong activity right now, "
            "and I believe your property could attract significant interest from "
            "qualified buyers and tenants in our network.\n\n"
            "I would welcome the opportunity to discuss your property goals and "
            "share some recent comparable transactions in the area. Would you have "
            "15 minutes for a brief call this week?\n\n"
            "Best regards,\n"
            "{broker_name}\n"
            "Industrial Real Estate Broker\n"
            "Tulsa, OK"
        ),
    },
    "follow_up_tour": {
        "subject": "Thank You for Touring {property_address}",
        "body": (
            "Dear {contact_name},\n\n"
            "Thank you for taking the time to tour {property_address} with me "
            "today. I hope the property met your expectations.\n\n"
            "As we discussed, this {property_type} features {property_highlights}. "
            "I believe it aligns well with the requirements you outlined.\n\n"
            "Please let me know if you have any follow-up questions or would like "
            "to schedule a second visit. I am also happy to provide additional "
            "comparable data or financial analysis for this property.\n\n"
            "I look forward to hearing your thoughts.\n\n"
            "Best regards,\n"
            "{broker_name}\n"
            "Industrial Real Estate Broker\n"
            "Tulsa, OK"
        ),
    },
    "listing_proposal": {
        "subject": "Listing Proposal for {property_address}",
        "body": (
            "Dear {contact_name},\n\n"
            "Thank you for considering me to represent your property at "
            "{property_address}. I have prepared a comprehensive listing proposal "
            "for your review.\n\n"
            "Property Overview:\n"
            "- Address: {property_address}\n"
            "- Size: {property_sf} SF\n"
            "- Type: {property_type}\n\n"
            "Based on my analysis of recent comparable transactions in the Tulsa "
            "industrial market, I recommend a listing price of {recommended_price}. "
            "This positions the property competitively while maximizing your return.\n\n"
            "My marketing plan includes:\n"
            "- Listing on CoStar, LoopNet, and Crexi\n"
            "- Targeted outreach to our database of qualified buyers and tenants\n"
            "- Professional photography and virtual tour\n"
            "- Direct broker-to-broker marketing\n\n"
            "I would welcome the opportunity to walk through this proposal with you "
            "in person. Please let me know a convenient time to meet.\n\n"
            "Best regards,\n"
            "{broker_name}\n"
            "Industrial Real Estate Broker\n"
            "Tulsa, OK"
        ),
    },
    "market_update_investor": {
        "subject": "Tulsa Industrial Market Update - {month_year}",
        "body": (
            "Dear {contact_name},\n\n"
            "I wanted to share a quick update on the Tulsa industrial real estate "
            "market as of {month_year}.\n\n"
            "Market Highlights:\n"
            "{market_highlights}\n\n"
            "Notable Transactions:\n"
            "{notable_transactions}\n\n"
            "Given current market conditions, I see several opportunities that may "
            "align with your investment criteria. I would be happy to discuss these "
            "in more detail at your convenience.\n\n"
            "Please do not hesitate to reach out if you have any questions or would "
            "like to explore specific opportunities.\n\n"
            "Best regards,\n"
            "{broker_name}\n"
            "Industrial Real Estate Broker\n"
            "Tulsa, OK"
        ),
    },
    "lease_renewal_reminder": {
        "subject": "Upcoming Lease Renewal at {property_address}",
        "body": (
            "Dear {contact_name},\n\n"
            "I hope this message finds you well. I am reaching out because your "
            "lease at {property_address} is approaching its renewal date of "
            "{renewal_date}.\n\n"
            "I wanted to give you ample time to consider your options. Whether you "
            "are looking to renew at your current location, renegotiate terms, or "
            "explore other spaces in the Tulsa industrial market, I am here to help.\n\n"
            "Current market conditions suggest {market_conditions}. I am happy to "
            "provide a detailed analysis of your renewal options.\n\n"
            "Could we schedule a call this week to discuss your plans?\n\n"
            "Best regards,\n"
            "{broker_name}\n"
            "Industrial Real Estate Broker\n"
            "Tulsa, OK"
        ),
    },
    "new_listing_announcement": {
        "subject": "New Industrial Listing: {property_address}",
        "body": (
            "Dear {contact_name},\n\n"
            "I am pleased to announce a new industrial listing that may be of "
            "interest to you.\n\n"
            "Property Details:\n"
            "- Address: {property_address}\n"
            "- Type: {property_type}\n"
            "- Size: {property_sf} SF\n"
            "- Asking Price/Rate: {asking_price_or_rate}\n"
            "- Key Features: {property_highlights}\n\n"
            "This property is ideally suited for {ideal_use}. "
            "Based on what I know about your requirements, I thought this could be "
            "a strong fit.\n\n"
            "I would be happy to arrange a tour at your earliest convenience. "
            "Please let me know if you would like more information.\n\n"
            "Best regards,\n"
            "{broker_name}\n"
            "Industrial Real Estate Broker\n"
            "Tulsa, OK"
        ),
    },
    "thank_you_closing": {
        "subject": "Congratulations on Closing {property_address}",
        "body": (
            "Dear {contact_name},\n\n"
            "Congratulations on the successful closing of {property_address}! "
            "It has been a pleasure working with you throughout this process.\n\n"
            "I want to thank you for your trust and confidence in allowing me to "
            "represent you on this transaction. The deal value of {deal_value} "
            "reflects the strong position we achieved together.\n\n"
            "As you move forward, please do not hesitate to reach out if you need "
            "any assistance with your new property or if you are considering future "
            "real estate opportunities in the Tulsa market.\n\n"
            "I also greatly appreciate any referrals you might send my way. Word of "
            "mouth from satisfied clients is the highest compliment I can receive.\n\n"
            "Thank you again, and congratulations!\n\n"
            "Best regards,\n"
            "{broker_name}\n"
            "Industrial Real Estate Broker\n"
            "Tulsa, OK"
        ),
    },
}


def get_template_names() -> list[str]:
    """Return a list of all available email template names."""
    return list(EMAIL_TEMPLATES.keys())


def get_template(template_name: str) -> Optional[dict[str, str]]:
    """Return the subject and body template for the given name, or None."""
    return EMAIL_TEMPLATES.get(template_name)


def render_template(template_name: str, **kwargs: str) -> Optional[dict[str, str]]:
    """Render a template by filling in placeholder values.

    Any placeholders not provided in *kwargs* are left as-is (surrounded by
    braces) so the caller can see which values are still needed.

    Args:
        template_name: Key into ``EMAIL_TEMPLATES``.
        **kwargs: Values for placeholders such as ``contact_name``,
            ``property_address``, ``broker_name``, etc.

    Returns:
        A dict with ``"subject"`` and ``"body"`` strings, or *None* if the
        template name is not recognised.
    """
    template = get_template(template_name)
    if template is None:
        return None

    # Default broker name when not supplied
    kwargs.setdefault("broker_name", DEFAULT_BROKER_NAME)

    rendered: dict[str, str] = {}
    for key in ("subject", "body"):
        text = template[key]
        # Use format_map with a defaultdict-like fallback so missing keys are
        # left as "{key}" rather than raising KeyError.
        rendered[key] = text.format_map(_SafeFormatDict(kwargs))
    return rendered


class _SafeFormatDict(dict):
    """dict subclass that returns ``{key}`` for missing keys during format_map."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


# ---------------------------------------------------------------------------
# AI Draft Generation
# ---------------------------------------------------------------------------

def _build_ai_prompt(
    template_name: str,
    contact: Contact,
    property: Optional[Property] = None,
    deal: Optional[Deal] = None,
    additional_context: str = "",
    broker_name: str = DEFAULT_BROKER_NAME,
) -> str:
    """Build a prompt for the LLM to draft a CRE email.

    The prompt includes relevant context about the contact, property, and deal
    so the AI can generate a personalised, professional message.
    """
    contact_info = (
        f"Contact: {contact.full_name}\n"
        f"Company: {contact.company or 'N/A'}\n"
        f"Type: {contact.contact_type}\n"
        f"City: {contact.city}, {contact.state}"
    )

    property_info = ""
    if property is not None:
        property_info = (
            f"\nProperty: {property.name}\n"
            f"Address: {property.address}, {property.city}, {property.state}\n"
            f"Type: {property.property_type}\n"
            f"Size: {property.total_sf or 'N/A'} SF\n"
            f"Status: {property.status}\n"
            f"Asking Price: {property.asking_price or 'N/A'}\n"
            f"Asking Rent/SF: {property.asking_rent_sf or 'N/A'}"
        )

    deal_info = ""
    if deal is not None:
        deal_info = (
            f"\nDeal: {deal.name}\n"
            f"Type: {deal.deal_type}\n"
            f"Stage: {deal.stage}\n"
            f"Value: {deal.deal_value or 'N/A'}"
        )

    template_desc = template_name.replace("_", " ").title()

    prompt = (
        "You are an experienced industrial commercial real estate broker in "
        "Tulsa, Oklahoma. Draft a professional email for the following scenario.\n\n"
        f"Email Type: {template_desc}\n"
        f"Broker Name: {broker_name}\n\n"
        f"{contact_info}\n"
        f"{property_info}\n"
        f"{deal_info}\n"
    )

    if additional_context:
        prompt += f"\nAdditional Context: {additional_context}\n"

    prompt += (
        "\nGuidelines:\n"
        "- Be professional but warm and approachable\n"
        "- Keep the email concise and focused\n"
        "- Reference specific details about the property or deal when available\n"
        "- Include a clear call to action\n"
        "- Use the broker's name in the signature\n"
        "- Focus on the Tulsa, OK industrial market\n\n"
        "Return ONLY the email with a Subject line on the first line "
        '(formatted as "Subject: ...") followed by a blank line and the body. '
        "Do not include any other commentary."
    )
    return prompt


def _parse_ai_response(response_text: str) -> dict[str, str]:
    """Parse the AI response into subject and body.

    Expects the first line to start with ``Subject:`` followed by a blank line
    and then the body text.
    """
    lines = response_text.strip().split("\n")
    subject = ""
    body_start = 0

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.lower().startswith("subject:"):
            subject = stripped[len("subject:"):].strip()
            body_start = i + 1
            break

    # Skip any blank lines between subject and body
    while body_start < len(lines) and not lines[body_start].strip():
        body_start += 1

    body = "\n".join(lines[body_start:]).strip()

    # Fallback if parsing did not find a subject line
    if not subject:
        subject = "CRE Communication"
        body = response_text.strip()

    return {"subject": subject, "body": body}


def get_llm_api_key() -> Optional[str]:
    """Resolve API key for routed LLM calls.

    Prefers ``OPENROUTER_API_KEY``; falls back to ``OPENAI_API_KEY`` for
    backward compatibility during migration.
    """
    key = os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    stripped = key.strip()
    return stripped if stripped else None


def _build_openrouter_default_headers() -> dict[str, str]:
    """Optional OpenRouter attribution headers (dashboard / rankings)."""
    headers: dict[str, str] = {}
    referer = os.environ.get("OPENROUTER_HTTP_REFERER", "").strip()
    title = os.environ.get("OPENROUTER_APP_TITLE", "").strip()
    categories = os.environ.get("OPENROUTER_APP_CATEGORIES", "").strip()
    if referer:
        headers["HTTP-Referer"] = referer
    if title:
        headers["X-Title"] = title
    if categories:
        headers["X-OpenRouter-Categories"] = categories
    return headers


def generate_ai_draft(
    session: Session,
    template_name: str,
    contact: Contact,
    property: Optional[Property] = None,
    deal: Optional[Deal] = None,
    additional_context: str = "",
    broker_name: str = DEFAULT_BROKER_NAME,
    ai_model: str = DEFAULT_AI_MODEL,
) -> Communication:
    """Generate an AI-drafted communication and save it for review.

    Uses OpenRouter via the OpenAI-compatible HTTP API (``openai`` Python
    client with ``base_url`` set to OpenRouter). If neither
    ``OPENROUTER_API_KEY`` nor (legacy) ``OPENAI_API_KEY`` is set, falls back
    to filling in the matching template with available data.

    The resulting :class:`Communication` is persisted with
    ``approval_status='pending_review'`` so the broker can review it before
    sending.

    Args:
        session: SQLAlchemy database session.
        template_name: Key into ``EMAIL_TEMPLATES`` (also guides the AI prompt).
        contact: The recipient contact.
        property: Optional property related to the communication.
        deal: Optional deal related to the communication.
        additional_context: Free-text extra context for the AI prompt.
        broker_name: Name to use in the email signature.
        ai_model: OpenRouter model identifier (e.g. ``openai/gpt-4o-mini``).

    Returns:
        The newly created :class:`Communication` instance (already added to the
        session and flushed so that ``comm.id`` is available).
    """
    api_key = get_llm_api_key()

    if api_key:
        subject, body, ai_generated = _generate_with_ai(
            template_name=template_name,
            contact=contact,
            property=property,
            deal=deal,
            additional_context=additional_context,
            broker_name=broker_name,
            ai_model=ai_model,
            api_key=api_key,
        )
    else:
        subject, body, ai_generated = _generate_with_template_fallback(
            template_name=template_name,
            contact=contact,
            property=property,
            deal=deal,
            broker_name=broker_name,
        )

    prompt = _build_ai_prompt(
        template_name=template_name,
        contact=contact,
        property=property,
        deal=deal,
        additional_context=additional_context,
        broker_name=broker_name,
    )

    comm = Communication(
        contact_id=contact.id,
        subject=subject,
        body=body,
        comm_type="email",
        ai_generated=ai_generated,
        ai_model=ai_model if ai_generated else None,
        ai_prompt=prompt if ai_generated else None,
        approval_status=CommApprovalStatus.PENDING_REVIEW.value,
    )

    session.add(comm)
    session.flush()
    return comm


def _generate_with_ai(
    template_name: str,
    contact: Contact,
    property: Optional[Property],
    deal: Optional[Deal],
    additional_context: str,
    broker_name: str,
    ai_model: str,
    api_key: str,
) -> tuple[str, str, bool]:
    """Call OpenRouter (OpenAI-compatible chat completions) and return content.

    If the API call fails for any reason the function falls back to template
    rendering so the broker always gets a usable draft.
    """
    try:
        from openai import OpenAI  # type: ignore[import-untyped]

        default_headers = _build_openrouter_default_headers()
        client = OpenAI(
            base_url=OPENROUTER_BASE_URL,
            api_key=api_key,
            default_headers=default_headers or None,
        )

        prompt = _build_ai_prompt(
            template_name=template_name,
            contact=contact,
            property=property,
            deal=deal,
            additional_context=additional_context,
            broker_name=broker_name,
        )

        response = client.chat.completions.create(
            model=ai_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a professional commercial real estate email "
                        "drafting assistant specialising in industrial properties "
                        "in the Tulsa, Oklahoma market."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=1024,
        )

        response_text = response.choices[0].message.content or ""
        parsed = _parse_ai_response(response_text)
        return parsed["subject"], parsed["body"], True

    except Exception:
        # Graceful fallback to template-based generation
        subject, body, _ = _generate_with_template_fallback(
            template_name=template_name,
            contact=contact,
            property=property,
            deal=deal,
            broker_name=broker_name,
        )
        return subject, body, False


def _generate_with_template_fallback(
    template_name: str,
    contact: Contact,
    property: Optional[Property],
    deal: Optional[Deal],
    broker_name: str,
) -> tuple[str, str, bool]:
    """Render a template with available data when AI is unavailable.

    Returns (subject, body, ai_generated=False).
    """
    template_kwargs: dict[str, str] = {
        "contact_name": contact.full_name,
        "broker_name": broker_name,
    }

    if property is not None:
        template_kwargs["property_address"] = (
            f"{property.address}, {property.city}, {property.state}"
        )
        template_kwargs["property_type"] = property.property_type or ""
        template_kwargs["property_sf"] = (
            f"{property.total_sf:,.0f}" if property.total_sf else "N/A"
        )
        if property.asking_price:
            template_kwargs["asking_price_or_rate"] = f"${property.asking_price:,.0f}"
            template_kwargs["recommended_price"] = f"${property.asking_price:,.0f}"
        elif property.asking_rent_sf:
            template_kwargs["asking_price_or_rate"] = (
                f"${property.asking_rent_sf:,.2f}/SF/YR"
            )
        if property.name:
            template_kwargs["property_highlights"] = property.name

    if deal is not None:
        if deal.deal_value:
            template_kwargs["deal_value"] = f"${deal.deal_value:,.0f}"

    rendered = render_template(template_name, **template_kwargs)

    if rendered is None:
        # Template not found -- provide a minimal draft
        subject = f"Regarding {template_kwargs.get('property_address', 'Your Property')}"
        body = (
            f"Dear {contact.full_name},\n\n"
            "I wanted to reach out regarding a commercial real estate opportunity "
            "in the Tulsa, OK market. I would welcome the chance to discuss this "
            "with you at your convenience.\n\n"
            f"Best regards,\n{broker_name}\n"
            "Industrial Real Estate Broker\nTulsa, OK"
        )
        return subject, body, False

    return rendered["subject"], rendered["body"], False


# ---------------------------------------------------------------------------
# Human-in-the-Loop Workflow
# ---------------------------------------------------------------------------

def get_pending_communications(session: Session) -> list[Communication]:
    """Return all communications awaiting broker review.

    Args:
        session: SQLAlchemy database session.

    Returns:
        List of :class:`Communication` objects with
        ``approval_status='pending_review'``, ordered by creation date
        descending.
    """
    return (
        session.query(Communication)
        .filter(Communication.approval_status == CommApprovalStatus.PENDING_REVIEW.value)
        .order_by(Communication.created_at.desc())
        .all()
    )


def approve_communication(
    session: Session,
    communication_id: int,
    approved_by: str = DEFAULT_BROKER_NAME,
) -> Optional[Communication]:
    """Approve a communication for sending.

    Args:
        session: SQLAlchemy database session.
        communication_id: Primary key of the communication.
        approved_by: Name of the person approving.

    Returns:
        The updated :class:`Communication`, or *None* if not found.
    """
    comm = session.query(Communication).get(communication_id)
    if comm is None:
        return None

    comm.approval_status = CommApprovalStatus.APPROVED.value
    comm.approved_by = approved_by
    comm.approved_at = datetime.utcnow()
    session.flush()
    return comm


def reject_communication(
    session: Session,
    communication_id: int,
    feedback: str = "",
) -> Optional[Communication]:
    """Reject a communication with optional feedback.

    The feedback is appended to the communication body so the broker (or AI)
    can use it to revise the draft.

    Args:
        session: SQLAlchemy database session.
        communication_id: Primary key of the communication.
        feedback: Reason for rejection or revision notes.

    Returns:
        The updated :class:`Communication`, or *None* if not found.
    """
    comm = session.query(Communication).get(communication_id)
    if comm is None:
        return None

    comm.approval_status = CommApprovalStatus.REJECTED.value
    if feedback:
        comm.body = (
            f"{comm.body}\n\n"
            f"--- REJECTION FEEDBACK ---\n{feedback}"
        )
    session.flush()
    return comm


def mark_as_sent(
    session: Session,
    communication_id: int,
) -> Optional[Communication]:
    """Mark an approved communication as sent.

    Only communications with ``approval_status='approved'`` can be marked as
    sent. This enforces the human-in-the-loop requirement.

    Args:
        session: SQLAlchemy database session.
        communication_id: Primary key of the communication.

    Returns:
        The updated :class:`Communication`, or *None* if not found or not yet
        approved.
    """
    comm = session.query(Communication).get(communication_id)
    if comm is None:
        return None

    if comm.approval_status != CommApprovalStatus.APPROVED.value:
        return None

    comm.approval_status = CommApprovalStatus.SENT.value
    comm.sent_at = datetime.utcnow()
    session.flush()
    return comm


# ---------------------------------------------------------------------------
# Communication History
# ---------------------------------------------------------------------------

def get_communications_for_contact(
    session: Session,
    contact_id: int,
) -> list[Communication]:
    """Return all communications for a given contact.

    Args:
        session: SQLAlchemy database session.
        contact_id: Primary key of the contact.

    Returns:
        List of :class:`Communication` objects ordered by creation date
        descending.
    """
    return (
        session.query(Communication)
        .filter(Communication.contact_id == contact_id)
        .order_by(Communication.created_at.desc())
        .all()
    )


def get_recent_communications(
    session: Session,
    limit: int = 20,
) -> list[Communication]:
    """Return the most recent communications across all contacts.

    Args:
        session: SQLAlchemy database session.
        limit: Maximum number of records to return (default 20).

    Returns:
        List of :class:`Communication` objects ordered by creation date
        descending.
    """
    return (
        session.query(Communication)
        .order_by(Communication.created_at.desc())
        .limit(limit)
        .all()
    )
