import json
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session
from shero_backend.models.ticket import Ticket, TicketAudit


def record_audit(db: Session, ticket_id: str, actor_id: str, action: str, changes: dict) -> None:
    """Store a ticket change in the caller's transaction."""
    db.add(TicketAudit(ticket_id=ticket_id, actor_id=actor_id, action=action,
                        changes=json.dumps(changes)))


def list_audit(db: Session, ticket_id: str) -> list[TicketAudit]:
    """Return ticket changes in chronological order."""
    return list(db.scalars(select(TicketAudit).where(TicketAudit.ticket_id == ticket_id)
                        .order_by(TicketAudit.created_at, TicketAudit.id)))

def create_ticket(db: Session, **values) -> Ticket:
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


def list_review_queue(db: Session, status: str | None, assignment: str, reviewer_id: str) -> list[Ticket]:
    """Filter reviewer tickets by status and assignment."""
    query = select(Ticket).order_by(Ticket.created_at.desc())
    if status:
        query = query.where(Ticket.status == status)
    if assignment == "mine":
        query = query.where(Ticket.assigned_reviewer_id == reviewer_id)
    elif assignment == "unassigned":
        query = query.where(Ticket.assigned_reviewer_id.is_(None))
    return list(db.scalars(query))


def list_admin_queue(db: Session, status: str | None, reviewer_id: str | None) -> list[Ticket]:
    """Filter all tickets for administrator inspection."""
    query = select(Ticket).order_by(Ticket.created_at.desc())
    if status:
        query = query.where(Ticket.status == status)
    if reviewer_id:
        query = query.where(Ticket.assigned_reviewer_id == reviewer_id)
    return list(db.scalars(query))


def publish_atomic(db: Session, ticket_id: str, reviewer_id: str, **values) -> bool:
    """Publish only while a ticket remains unclaimed or owned by the reviewer."""
    result = db.execute(update(Ticket).where(
        Ticket.id == ticket_id, Ticket.reply_published_at.is_(None),
        or_(Ticket.assigned_reviewer_id.is_(None), Ticket.assigned_reviewer_id == reviewer_id),
    ).values(assigned_reviewer_id=reviewer_id, **values))
    return result.rowcount == 1

def update_ticket(db: Session, ticket: Ticket, **changes) -> Ticket:
    allowed = {"assigned_reviewer_id", "status", "decision", "public_reply", "reply_published_at", "resolved_at"}
    if not changes.keys() <= allowed:
        raise ValueError("Invalid ticket field")
    for key, value in changes.items():
        setattr(ticket, key, value)
    db.flush()
    return ticket

