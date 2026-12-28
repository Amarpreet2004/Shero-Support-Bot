"""Validate and save confirmed support tickets using the repository schema."""

from sqlalchemy.orm import Session

from shero_backend.config.ids import new_ticket_id
from shero_backend.repositories import conversations, tickets as ticket_repo
from shero_backend.repositories.database import SessionLocal


def prepare_ticket(draft: dict) -> dict:
    ticket = {}

    for field in ("category", "description", "contact_channel", "order_id"):
        value = draft.get(field, "")
        if not isinstance(value, str):
            raise TypeError(f"{field} must be text.")
        ticket[field] = value.strip()

    if not ticket["category"] or not ticket["description"]:
        raise ValueError("Please provide the issue category and a short description.")

    if ticket["contact_channel"] not in {"chat", "email", "phone"}:
        raise ValueError("Which contact channel do you prefer: chat, email, or phone?")

    ticket["order_id"] = ticket["order_id"].upper()
    return ticket


def create_ticket(
    draft: dict,
    *,
    customer_id: str,
    conversation_id: str,
    ticket_id: str | None = None,
    db: Session | None = None,
    session_factory=SessionLocal,
) -> dict:
    """Create a queued Ticket row linked to an existing customer and conversation."""
    ticket_data = prepare_ticket(draft)
    ticket_id = ticket_id or new_ticket_id()

    def _save(session: Session) -> dict:
        existing = ticket_repo.get_ticket(session, ticket_id)
        if existing is not None:
            return {"ticket_id": existing.id, "status": existing.status}

        # Ensure conversation has at least one message for summarize_conversation().
        if not conversations.list_messages(session, conversation_id):
            conversations.add_message(
                session,
                conversation_id,
                "customer",
                f"{ticket_data['category']}: {ticket_data['description']} "
                f"(preferred channel: {ticket_data['contact_channel']})",
                intent="create_ticket",
            )

        record = ticket_repo.create_ticket(
            session,
            id=ticket_id,
            customer_id=customer_id,
            conversation_id=conversation_id,
            order_id=ticket_data["order_id"] or None,
            status="queued",
        )
        return {"ticket_id": record.id, "status": record.status}

    if db is not None:
        return _save(db)

    with session_factory() as session:
        try:
            result = _save(session)
            session.commit()
            return result
        except Exception:
            session.rollback()
            raise
