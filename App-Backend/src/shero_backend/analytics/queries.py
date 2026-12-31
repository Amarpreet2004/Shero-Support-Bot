"""Database-side aggregates for customer messages and support tickets."""
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select

from shero_backend.models.conversation import Message
from shero_backend.models.ticket import Ticket

OPEN_STATUSES = ("queued", "assigned", "reassigned", "in_review", "pending_customer", "pending_action")
ELIGIBLE_STATUSES = (*OPEN_STATUSES, "resolved", "rejected")


def _within_dates(query, column, start_date: date | None, end_date: date | None):
    if start_date:
        query = query.where(column >= datetime.combine(start_date, time.min))
    if end_date and end_date != date.max:
        query = query.where(column < datetime.combine(end_date + timedelta(days=1), time.min))
    return query


def intent_counts(db, start_date=None, end_date=None):
    intent = func.coalesce(func.nullif(func.trim(Message.intent), ""), "unknown")
    query = select(intent, func.count()).where(Message.sender == "customer").group_by(intent)
    return dict(db.execute(_within_dates(query, Message.created_at, start_date, end_date)).all())


def ticket_status_counts(db, start_date=None, end_date=None):
    query = select(Ticket.status, func.count()).group_by(Ticket.status)
    return dict(db.execute(_within_dates(query, Ticket.created_at, start_date, end_date)).all())
