from sqlalchemy import select
from sqlalchemy.orm import Session
from shero_backend.models.ticket import Ticket

def create_ticket(db: Session, **values) -> Ticket:
    from shero_backend.services.conversation_summary import summarize_conversation
    values["summary"] = summarize_conversation(db, values.get("conversation_id"), values.get("customer_id"))
    ticket = Ticket(**values)
    db.add(ticket)
    db.flush()
    return ticket

def get_ticket(db: Session, ticket_id: str) -> Ticket | None:
    return db.get(Ticket, ticket_id)

def get_customer_ticket(db: Session, ticket_id: str, customer_id: str) -> Ticket | None:
    return db.scalar(select(Ticket).where(Ticket.id == ticket_id, Ticket.customer_id == customer_id))

def list_customer_tickets(db: Session, customer_id: str) -> list[Ticket]:
    return list(db.scalars(select(Ticket).where(Ticket.customer_id == customer_id).order_by(Ticket.id)))

def list_tickets(db: Session, status: str | None = None) -> list[Ticket]:
    query = select(Ticket).order_by(Ticket.id)
    if status is not None:
        query = query.where(Ticket.status == status)
    return list(db.scalars(query))

def update_ticket(db: Session, ticket: Ticket, **changes) -> Ticket:
    allowed = {"assigned_reviewer_id", "status", "decision", "public_reply", "reply_published_at", "resolved_at"}
    if not changes.keys() <= allowed:
        raise ValueError("Invalid ticket field")
    for key, value in changes.items():
        setattr(ticket, key, value)
    db.flush()
    return ticket

