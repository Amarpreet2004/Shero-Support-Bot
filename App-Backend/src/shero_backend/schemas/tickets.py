"""Request bodies and allowed values for tickets."""

from typing import Literal

from pydantic import BaseModel, Field

from shero_backend.models.ticket import TicketCategory

Decision = Literal["refund", "return", "replacement", "out_of_policy", "more_information_needed"]


class CreateTicketRequest(BaseModel):
    conversation_id: str
    order_id: str | None = None
    category: TicketCategory | None = None
    description: str | None = Field(default=None, max_length=255)


class ReviewRequest(BaseModel):
    decision: Decision
    reply: str = Field(min_length=1, max_length=10000)
