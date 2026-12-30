"""Shared ticket creation and automatic reviewer assignment."""

from sqlalchemy.orm import Session

from shero_backend.config.ids import new_ticket_id
from shero_backend.repositories import conversations, tickets, users
from shero_backend.services.conversation_service import _validate_customer
from shero_backend.services.conversation_summary import summarize_conversation
from shero_backend.services.order_service import get_customer_order

OPEN_STATUSES = ("queued", "assigned", "reassigned", "in_review", "pending_customer", "pending_action")


def create_ticket(db: Session, *, customer_id: str, conversation_id: str,
                  order_id: str | None = None, ticket_id: str | None = None,
                  draft: dict | None = None):
    """Create or retrieve a ticket in the caller's transaction; never commit it."""
    ticket_id = ticket_id or new_ticket_id()
    order_id = order_id.strip().upper() if order_id else None
    # Lock before any reads, so concurrent creations see the latest assigned workload.
    users.lock_reviewer_assignment(db)
    _validate_customer(db, customer_id)
    if conversations.get_conversation(db, conversation_id, customer_id) is None:
        raise LookupError("Conversation not found")
    if order_id and get_customer_order(db, customer_id, order_id) is None:
        raise LookupError("Order not found")
    existing = tickets.get_ticket(db, ticket_id)
    if existing is not None:
        if (existing.customer_id != customer_id or existing.conversation_id != conversation_id
                or existing.order_id != order_id):
            raise ValueError("Ticket ID is already in use")
        return existing

    if draft and not conversations.list_messages(db, conversation_id):
        conversations.add_message(
            db, conversation_id, "customer",
            f"{draft['category']}: {draft['description']} "
            f"(preferred channel: {draft['contact_channel']})", intent="create_ticket",
        )
    summary = summarize_conversation(db, conversation_id, customer_id)
    if draft:
        summary += (f" | Category: {draft['category']} | Description: {draft['description']}"
                    f" | Preferred contact channel: {draft['contact_channel']}")
    reviewer = users.least_busy_reviewer(db, OPEN_STATUSES)
    
    status = "assigned" if reviewer else "queued"
    record = tickets.create_ticket(
        db, id=ticket_id, customer_id=customer_id, conversation_id=conversation_id,
        order_id=order_id, status=status, summary=summary,
        assigned_reviewer_id=reviewer.id if reviewer else None,
    )
    
    tickets.record_audit(db, record.id, customer_id, "created", {"status": status})
    
    if reviewer:
        tickets.record_audit(db, record.id, customer_id, "assigned",
                             {"reviewer_id": reviewer.id, "method": "automatic"})
    else:
        tickets.record_audit(db, record.id, customer_id, "assignment_unavailable",
                             {"reason": "no_active_reviewer"})
    db.flush()
    return record
