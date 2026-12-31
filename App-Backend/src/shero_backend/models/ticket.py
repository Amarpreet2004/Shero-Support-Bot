from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from uuid import uuid4
from typing import Literal
# from shero_backend.repositories.database import Base
from shero_backend.config.ids import new_ticket_id
from shero_backend.models.base import Base

TicketCategory = Literal[
    "Product issue", "Delivery issue", "Return or refund issue",
    "Order or cancellation issue", "Payment or account issue", "Support or other issue",
]

class Ticket(Base):
    __tablename__ = "tickets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_ticket_id)
    customer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"))
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.order_id"))
    assigned_reviewer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    summary: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), default="Support or other issue")
    description: Mapped[str] = mapped_column(String(255), default="Customer requests help with a support issue")
    status: Mapped[str] = mapped_column(String(30), default="queued", index=True)
    decision: Mapped[str | None] = mapped_column(String(30))
    public_reply: Mapped[str | None] = mapped_column(Text)
    reply_published_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


class TicketAudit(Base):
    __tablename__ = "ticket_audit"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: f"aud_{uuid4().hex}")
    ticket_id: Mapped[str] = mapped_column(ForeignKey("tickets.id"), index=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(30))
    changes: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

