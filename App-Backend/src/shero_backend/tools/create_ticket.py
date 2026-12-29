"""Validate and save confirmed support tickets using the repository schema."""

from sqlalchemy.orm import Session

from shero_backend.config.ids import new_ticket_id
from shero_backend.repositories import conversations, tickets as ticket_repo
from shero_backend.repositories.database import SessionLocal
from shero_backend.services.conversation_service import _validate_customer
from shero_backend.services.order_service import get_customer_order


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


def _save_ticket(
    session: Session,
    ticket_data: dict,
    *,
    customer_id: str,
    conversation_id: str,
    ticket_id: str,
) -> dict:
    order_id = ticket_data["order_id"] or None

    _validate_customer(session, customer_id)
    if conversations.get_conversation(session, conversation_id, customer_id) is None:
        raise LookupError("Conversation not found")
    if order_id and get_customer_order(session, customer_id, order_id) is None:
        raise LookupError("Order not found")

    existing = ticket_repo.get_ticket(session, ticket_id)
    if existing is not None:
        if (
            existing.customer_id != customer_id
            or existing.conversation_id != conversation_id
            or existing.order_id != order_id
        ):
            raise ValueError("Ticket ID is already in use")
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
        order_id=order_id,
        status="queued",
    )
    record.summary += (
        f" | Category: {ticket_data['category']}"
        f" | Description: {ticket_data['description']}"
        f" | Preferred contact channel: {ticket_data['contact_channel']}"
    )
    session.flush()
    return {"ticket_id": record.id, "status": record.status}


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
<<<<<<< HEAD
    ticket_id = ticket_id or f"tkt_{uuid4().hex}"
    save_args = {
        "customer_id": customer_id,
        "conversation_id": conversation_id,
        "ticket_id": ticket_id,
    }
=======
    ticket_id = ticket_id or new_ticket_id()

    def _save(session: Session) -> dict:
        _validate_customer(session, customer_id)
        if conversations.get_conversation(session, conversation_id, customer_id) is None:
            raise LookupError("Conversation not found")
        if ticket_data["order_id"] and get_customer_order(session, customer_id, ticket_data["order_id"]) is None:
            raise LookupError("Order not found")

        existing = ticket_repo.get_customer_ticket(session, ticket_id, customer_id)
        if existing is not None:
            if (existing.conversation_id != conversation_id or
                    existing.order_id != (ticket_data["order_id"] or None)):
                raise ValueError("Ticket ID is already in use")
            return {"ticket_id": existing.id, "status": existing.status}
        if ticket_repo.get_ticket(session, ticket_id) is not None:
            raise ValueError("Ticket ID is already in use")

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
        record.summary += (
            f" | Category: {ticket_data['category']}"
            f" | Description: {ticket_data['description']}"
            f" | Preferred contact channel: {ticket_data['contact_channel']}"
        )
        session.flush()
        return {"ticket_id": record.id, "status": record.status}
>>>>>>> eb5ac9355f1ca62dffcd2dc38ee71672f6a4a68f

    if db is not None:
        return _save_ticket(db, ticket_data, **save_args)

    with session_factory() as session:
        try:
            result = _save_ticket(session, ticket_data, **save_args)
            session.commit()
            return result
        except Exception:
            session.rollback()
            raise
