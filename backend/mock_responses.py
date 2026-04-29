from __future__ import annotations

from string import Template


RESPONSE_TEMPLATES = {
    "Complaint": (
        "We sincerely apologize for the inconvenience you've experienced. "
        "Our team has been notified and will investigate this matter. "
        "Ticket #$ticket_id has been created. We'll update you within 24 hours."
    ),
    "Inquiry": (
        "Thank you for your question. $answer_based_on_keywords "
        "If you need further clarification, please reply to this email."
    ),
    "Feature Request": (
        "Thank you for your suggestion! We've logged this as a feature request "
        "(#$ticket_id). Our product team reviews these monthly. We appreciate your input!"
    ),
    "Bug Report": (
        "Thank you for reporting this issue. Our engineering team has been notified. "
        "We'll investigate and return with a fix. Ticket #$ticket_id for tracking."
    ),
    "Thank You": (
        "You're very welcome! We're thrilled to hear you're happy with our service. "
        "Let us know if there's anything else we can help with!"
    ),
}


def keyword_answer(tags: list[str]) -> str:
    if not tags:
        return "Our support team has received your request and will guide you with the next best step."

    topic = ", ".join(tags[:3])
    return (
        f"Based on your message, this looks related to {topic}. "
        "A specialist will review the details and share the most relevant guidance."
    )


def build_response(category: str, ticket_id: str, tags: list[str] | None = None) -> str:
    template = Template(RESPONSE_TEMPLATES.get(category, RESPONSE_TEMPLATES["Inquiry"]))
    return template.safe_substitute(
        ticket_id=ticket_id,
        answer_based_on_keywords=keyword_answer(tags or []),
    )


def simulate_email_send(customer_email: str, ticket_id: str, response: str) -> None:
    preview = response[:120].replace("\n", " ")
    print(f"[EMAIL SIMULATION] To={customer_email} Ticket={ticket_id} Body={preview}...")
