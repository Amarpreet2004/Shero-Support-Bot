"""Store human review decisions and expose public ticket status via the repository schema."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from shero_backend.models.ticket import Ticket
from shero_backend.repositories import tickets as ticket_repo
from shero_backend.repositories.database import SessionLocal
from shero_backend.repositories import database as database_repository


def _public_ticket(record: Ticket) -> dict:
    return {
        "ticket_id": record.id,
        "status": record.status,
        "decision": record.decision,
        "public_reply": record.public_reply,
    }


def _queued_ticket(record: Ticket) -> dict:
    return {
        "ticket_id": record.id,
        "customer_id": record.customer_id,
        "conversation_id": record.conversation_id,
        "order_id": record.order_id,
        "summary": record.summary,
        "status": record.status,
        "created_at": record.created_at,
    }


def queued_tickets(
    *,
    db: Session | None = None,
    session_factory=SessionLocal,
) -> list[dict]:
    if db is not None:
        return [_queued_ticket(t) for t in ticket_repo.list_tickets(db, status="queued")]

    with session_factory() as session:
        return [_queued_ticket(t) for t in ticket_repo.list_tickets(session, status="queued")]


def get_ticket(
    ticket_id: str,
    *,
    db: Session | None = None,
    session_factory=SessionLocal,
) -> dict | None:
    if db is not None:
        record = ticket_repo.get_ticket(db, ticket_id)
        return _public_ticket(record) if record is not None else None

    with session_factory() as session:
        record = ticket_repo.get_ticket(session, ticket_id)
        return _public_ticket(record) if record is not None else None


def save_review(
    ticket_id: str,
    decision: dict,
    *,
    db: Session | None = None,
    session_factory=SessionLocal,
) -> dict:
    if decision["status"] not in {"approved", "rejected"}:
        raise ValueError("Invalid review decision.")

    def _apply(session: Session) -> dict:
        record = ticket_repo.get_ticket(session, ticket_id)
        if record is None:
            raise ValueError("Ticket not found.")
        if record.status in {"queued", "assigned", "reassigned"}:
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            ticket_repo.update_ticket(
                session,
                record,
                status=decision["status"],
                decision=decision["status"],
                public_reply=decision.get("public_reply"),
                reply_published_at=now if decision.get("public_reply") else None,
                resolved_at=now,
            )
        return _public_ticket(record)

    if db is not None:
        return _apply(db)

    with session_factory() as session:
        try:
            result = _apply(session)
            database_repository.commit(session)
            return result
        except Exception:
            database_repository.rollback(session)
            raise
