"""Customer tickets and reviewer workflow routes."""

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from shero_backend.api.routes.auth import AuthContext, current_reviewer, current_user, get_db
from shero_backend.models.ticket import Ticket, TicketCategory
from shero_backend.fallbacks.chat import conversation_history
from shero_backend.repositories import conversations, tickets
from shero_backend.services.ticket_service import create_ticket as create_ticket_service

customer_router = APIRouter(prefix="/tickets", tags=["tickets"])
reviewer_router = APIRouter(prefix="/reviewer/tickets", tags=["reviewer tickets"])
Decision = Literal["refund", "return", "replacement", "out_of_policy", "more_information_needed"]


class CreateTicketRequest(BaseModel):
    conversation_id: str
    order_id: str | None = None
    category: TicketCategory | None = None
    description: str | None = Field(default=None, max_length=255)


class ReviewRequest(BaseModel):
    decision: Decision
    reply: str = Field(min_length=1, max_length=10000)


def _customer_ticket(ticket: Ticket) -> dict:
    """Show only information already published to the customer."""
    published = ticket.reply_published_at is not None
    return {"id": ticket.id, "conversation_id": ticket.conversation_id,
            "order_id": ticket.order_id, "status": ticket.status,
            "category": ticket.category, "summary": ticket.summary,
            "description": ticket.description,
            "decision": ticket.decision if published else None,
            "reply": ticket.public_reply if published else None,
            "reply_published_at": ticket.reply_published_at,
            "created_at": ticket.created_at, "updated_at": ticket.updated_at}


def _reviewer_ticket(ticket: Ticket) -> dict:
    """Show the ticket to a reviewer."""
    return {**_customer_ticket(ticket), "customer_id": ticket.customer_id,
            "assigned_reviewer_id": ticket.assigned_reviewer_id,
            "summary": ticket.summary, "decision": ticket.decision}


def _ticket_for_reviewer(db: Session, ticket_id: str) -> Ticket:
    """Find a ticket or return a 404 response."""
    ticket = tickets.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    return ticket


@customer_router.post("", status_code=201)
def create_ticket(request: CreateTicketRequest, auth: Annotated[AuthContext, Depends(current_user)],
                  db: Annotated[Session, Depends(get_db)]) -> dict:
    """Create a ticket from the caller's conversation and optional order."""
    try:
        if (request.category is None) != (request.description is None):
            raise ValueError("Provide both category and description")
        draft = None
        if request.category:
            draft = {"category": request.category, "description": request.description,
                     "summary": conversation_history(db, auth.user.id, request.conversation_id),
                     "contact_channel": "chat", "full_history": True}
        ticket = create_ticket_service(
            db, customer_id=auth.user.id, conversation_id=request.conversation_id,
            order_id=request.order_id, draft=draft,
        )
        db.commit()
    except LookupError as exc:
        db.rollback()
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        db.rollback()
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    except Exception:
        db.rollback()
        raise
    return _customer_ticket(ticket)


@customer_router.get("")
def list_customer_tickets(auth: Annotated[AuthContext, Depends(current_user)],
                          db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    """List tickets owned by the signed-in user."""
    return [_customer_ticket(ticket) for ticket in tickets.list_customer_tickets(db, auth.user.id)]


@customer_router.get("/{ticket_id}")
def customer_ticket(ticket_id: str, auth: Annotated[AuthContext, Depends(current_user)],
                    db: Annotated[Session, Depends(get_db)]) -> dict:
    """Return one owned ticket with only its published reply."""
    ticket = tickets.get_customer_ticket(db, ticket_id, auth.user.id)
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    return _customer_ticket(ticket)


@reviewer_router.get("")
def list_reviewer_tickets(auth: Annotated[AuthContext, Depends(current_reviewer)],
                          db: Annotated[Session, Depends(get_db)],
                          status: str | None = None,
                          assignment: Literal["all", "mine", "unassigned"] = "all") -> list[dict]:
    """Filter the review queue by status and assignment."""
    query = select(Ticket).order_by(Ticket.created_at.desc())
    if status:
        query = query.where(Ticket.status == status)
    if assignment == "mine":
        query = query.where(Ticket.assigned_reviewer_id == auth.user.id)
    elif assignment == "unassigned":
        query = query.where(Ticket.assigned_reviewer_id.is_(None))
    return [_reviewer_ticket(ticket) for ticket in db.scalars(query)]


@reviewer_router.get("/{ticket_id}")
def reviewer_ticket(ticket_id: str, auth: Annotated[AuthContext, Depends(current_reviewer)],
                    db: Annotated[Session, Depends(get_db)]) -> dict:
    """Inspect a ticket and the conversation that produced it."""
    ticket = _ticket_for_reviewer(db, ticket_id)
    messages = conversations.list_messages(db, ticket.conversation_id)
    return {**_reviewer_ticket(ticket), "messages": [
        {"id": message.id, "sender": message.sender, "content": message.content,
         "created_at": message.created_at} for message in messages]}


@reviewer_router.post("/{ticket_id}/publish")
def publish_reply(ticket_id: str, request: ReviewRequest, auth: Annotated[AuthContext, Depends(current_reviewer)],
                  db: Annotated[Session, Depends(get_db)]) -> dict:
    """Atomically submit and publish a final decision and reply."""
    ticket = _ticket_for_reviewer(db, ticket_id)
    if ticket.assigned_reviewer_id not in (None, auth.user.id):
        raise HTTPException(403, "Ticket is not assigned to you")
    if ticket.reply_published_at is not None:
        raise HTTPException(409, "Reply is already published")
    reply = request.reply.strip()
    if not reply:
        raise HTTPException(422, "Reply cannot be empty")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    status = {
        "refund": "resolved",
        "return": "resolved",
        "replacement": "resolved",
        "more_information_needed": "pending_customer",
        "out_of_policy": "rejected",
    }.get(request.decision, "pending_action")
    resolved_at = None
    if status in {"rejected", "resolved"}:
        resolved_at = now
    claimed = ticket.assigned_reviewer_id is None
    result = db.execute(update(Ticket).where(
        Ticket.id == ticket_id, Ticket.reply_published_at.is_(None),
        or_(Ticket.assigned_reviewer_id.is_(None), Ticket.assigned_reviewer_id == auth.user.id),
    ).values(assigned_reviewer_id=auth.user.id, decision=request.decision, public_reply=reply,
             reply_published_at=now, status=status, resolved_at=resolved_at))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Ticket was assigned or reviewed by another reviewer")
    db.refresh(ticket)
    if claimed:
        tickets.record_audit(db, ticket.id, auth.user.id, "assigned", {"reviewer_id": auth.user.id})
    tickets.record_audit(db, ticket.id, auth.user.id, "published",
                         {"status": ticket.status, "decision": ticket.decision,
                          "reply": ticket.public_reply})
    db.commit()
    return _reviewer_ticket(ticket)
