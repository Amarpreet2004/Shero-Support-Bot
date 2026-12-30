"""Validate and save confirmed support tickets using the repository schema."""

from sqlalchemy.orm import Session

from shero_backend.repositories.database import SessionLocal
from shero_backend.services.ticket_service import create_ticket as create_ticket_service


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
    """Validate the draft and delegate ticket creation to the service."""
    ticket_data = prepare_ticket(draft)

    def _save(session: Session) -> dict:
        ticket = create_ticket_service(
            session, customer_id=customer_id, conversation_id=conversation_id,
            order_id=ticket_data["order_id"] or None, ticket_id=ticket_id, draft=ticket_data,
        )
        return {"ticket_id": ticket.id, "status": ticket.status}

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
