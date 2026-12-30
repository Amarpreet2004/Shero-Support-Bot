"""Administrator ticket inspection, assignment, editing, and audit routes."""

import json
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from shero_backend.api.routes.admin import current_admin
from shero_backend.api.routes.auth import AuthContext, get_db
from shero_backend.api.routes.chat import _message_response
from shero_backend.api.routes.tickets import Decision, _reviewer_ticket, _ticket_for_reviewer
from shero_backend.models.conversation import Conversation
from shero_backend.models.ticket import Ticket
from shero_backend.models.user import User
from shero_backend.repositories import conversations, tickets, users

router = APIRouter(prefix="/admin", tags=["admin tickets"])
Status = Literal["queued", "assigned", "reassigned", "in_review", "pending_customer", "pending_action", "resolved", "rejected"]


class AssignRequest(BaseModel):
    reviewer_id: str


class UpdateTicketRequest(BaseModel):
    status: Status | None = None
    decision: Decision | None = None
    published_reply: str | None = Field(default=None, max_length=10000)


@router.get("/reviewers")
def admin_reviewers(auth: Annotated[AuthContext, Depends(current_admin)],
                    db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    """List active reviewers available for ticket assignment."""
    return [{"id": reviewer.id, "name": reviewer.name}
            for reviewer in users.list_active_reviewers(db)]


@router.get("/tickets")
def admin_tickets(auth: Annotated[AuthContext, Depends(current_admin)],
                  db: Annotated[Session, Depends(get_db)],
                  status: Status | None = None, reviewer_id: str | None = None) -> list[dict]:
    """List tickets, optionally filtering by status or assigned reviewer."""
    query = select(Ticket).order_by(Ticket.created_at.desc())
    if status:
        query = query.where(Ticket.status == status)
    if reviewer_id:
        query = query.where(Ticket.assigned_reviewer_id == reviewer_id)
    return [_reviewer_ticket(ticket) for ticket in db.scalars(query)]


@router.get("/tickets/{ticket_id}")
def admin_ticket(ticket_id: str, auth: Annotated[AuthContext, Depends(current_admin)],
                 db: Annotated[Session, Depends(get_db)]) -> dict:
    """Inspect one ticket, including its current draft and summary."""
    return _reviewer_ticket(_ticket_for_reviewer(db, ticket_id))


@router.get("/conversations/{conversation_id}/messages")
def admin_conversation_messages(conversation_id: str,
                                auth: Annotated[AuthContext, Depends(current_admin)],
                                db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    """Inspect a customer's conversation messages as an admin."""
    if db.get(Conversation, conversation_id) is None:
        raise HTTPException(404, "Conversation not found")
    return [_message_response(message) for message in conversations.list_messages(db, conversation_id)]


@router.patch("/tickets/{ticket_id}/assign")
def assign_ticket(ticket_id: str, request: AssignRequest,
                  auth: Annotated[AuthContext, Depends(current_admin)],
                  db: Annotated[Session, Depends(get_db)]) -> dict:
    """Assign a ticket to an active reviewer and record the change."""
    ticket = _ticket_for_reviewer(db, ticket_id)
    reviewer = db.get(User, request.reviewer_id)
    if reviewer is None or reviewer.role != "reviewer" or not reviewer.is_active:
        raise HTTPException(422, "Choose an active reviewer")
    old_reviewer_id = ticket.assigned_reviewer_id
    old_status = ticket.status
    if old_reviewer_id != reviewer.id:
        ticket.assigned_reviewer_id = reviewer.id
        if old_reviewer_id is not None:
            ticket.status = "reassigned"
            ticket.resolved_at = None
        elif old_status == "queued":
            ticket.status = "assigned"
        changes = {"from": old_reviewer_id, "to": reviewer.id}
        if old_status != ticket.status:
            changes.update({"status_from": old_status, "status_to": ticket.status})
        tickets.record_audit(db, ticket.id, auth.user.id, "assigned", changes)
        db.commit()
    return _reviewer_ticket(ticket)


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: str, request: UpdateTicketRequest,
                  auth: Annotated[AuthContext, Depends(current_admin)],
                  db: Annotated[Session, Depends(get_db)]) -> dict:
    """Update status, decision, or an already published reply."""
    ticket = _ticket_for_reviewer(db, ticket_id)
    changes = request.model_dump(exclude_unset=True)
    if not changes or any(value is None for value in changes.values()):
        raise HTTPException(422, "Provide a status, decision, or published_reply")
    if "published_reply" in changes:
        if ticket.reply_published_at is None:
            raise HTTPException(409, "Reply has not been published")
        changes["published_reply"] = changes["published_reply"].strip()
        if not changes["published_reply"]:
            raise HTTPException(422, "Published reply cannot be empty")
    field_names = {"published_reply": "public_reply", "status": "status", "decision": "decision"}
    old = {key: getattr(ticket, field_names[key]) for key in changes}
    for key, value in changes.items():
        setattr(ticket, field_names[key], value)
    if "status" in changes:
        ticket.resolved_at = datetime.now(timezone.utc).replace(tzinfo=None) if ticket.status in {"resolved", "rejected"} else None
    tickets.record_audit(db, ticket.id, auth.user.id, "updated", {"old": old, "new": changes})
    db.commit()
    return _reviewer_ticket(ticket)


@router.get("/tickets/{ticket_id}/audit")
def ticket_audit(ticket_id: str, auth: Annotated[AuthContext, Depends(current_admin)],
                 db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    """Return a ticket's recorded changes in chronological order."""
    _ticket_for_reviewer(db, ticket_id)
    return [{"id": entry.id, "actor_id": entry.actor_id, "action": entry.action,
             "changes": json.loads(entry.changes), "created_at": entry.created_at}
            for entry in tickets.list_audit(db, ticket_id)]
