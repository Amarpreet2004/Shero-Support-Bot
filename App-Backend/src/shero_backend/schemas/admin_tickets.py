"""Request bodies and allowed values for admin ticket changes."""

from typing import Literal

from pydantic import BaseModel, Field

from shero_backend.schemas.tickets import Decision

Status = Literal["queued", "assigned", "reassigned", "in_review", "pending_customer", "pending_action", "resolved", "rejected"]


class AssignRequest(BaseModel):
    reviewer_id: str


class UpdateTicketRequest(BaseModel):
    status: Status | None = None
    decision: Decision | None = None
    published_reply: str | None = Field(default=None, max_length=10000)
