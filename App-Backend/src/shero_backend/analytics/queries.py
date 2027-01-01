"""Read-only SQLAlchemy queries used by admin analytics."""

from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, func, literal_column, or_, select
from sqlalchemy.orm import Session, aliased

from shero_backend.models.conversation import Conversation, Message
from shero_backend.models.ticket import Ticket


def _within_dates(query, column, start_date: date | None, end_date: date | None):
    """Filter creation timestamps by an inclusive UTC date range."""
    if start_date is not None:
        query = query.where(column >= datetime.combine(start_date, time.min))
    if end_date is not None and end_date != date.max:
        query = query.where(column < datetime.combine(end_date + timedelta(days=1), time.min))
    return query


def intent_counts(db: Session, start_date: date | None = None,
                  end_date: date | None = None) -> dict[str, int]:
    """Count customer messages by normalized intent, including unknown labels."""
    intent = func.coalesce(func.nullif(func.trim(Message.intent), ""), "unknown")
    query = select(intent, func.count()).where(Message.sender == "customer").group_by(intent)
    return dict(db.execute(_within_dates(query, Message.created_at, start_date, end_date)).all())


def ticket_status_counts(db: Session, start_date: date | None = None,
                         end_date: date | None = None) -> dict[str, int]:
    """Count current ticket statuses for tickets created in the selected period."""
    query = select(Ticket.status, func.count()).group_by(Ticket.status)
    return dict(db.execute(_within_dates(query, Ticket.created_at, start_date, end_date)).all())


def recorded_intent_counts(db: Session) -> dict[str, int]:
    """Count non-null customer intents for the legacy monitor response."""
    return dict(db.execute(select(Message.intent, func.count()).where(
        Message.sender == "customer", Message.intent.is_not(None)
    ).group_by(Message.intent)).all())


def outcome_counts(db: Session) -> dict[str, int]:
    """Count recorded assistant outcomes for the legacy monitor response."""
    return dict(db.execute(select(Message.outcome, func.count()).where(
        Message.sender == "assistant", Message.outcome.is_not(None)
    ).group_by(Message.outcome)).all())


def count_conversations(db: Session) -> int:
    """Return the total number of conversations."""
    return db.scalar(select(func.count()).select_from(Conversation)) or 0


def average_response_seconds(db: Session) -> float | None:
    """Return mean recorded response time, or None when none is recorded."""
    return db.scalar(select(func.avg(Message.response_seconds)))


def unresolved_outcome_counts(db: Session) -> dict[str, int]:
    """Count legacy unresolved assistant turns by preceding customer intent."""
    prior = aliased(Message, name="prior_message")
    if db.get_bind().dialect.name == "sqlite":
        prior_tie, current_tie = literal_column("prior_message.rowid"), literal_column("messages.rowid")
    else:
        prior_tie, current_tie = prior.id, Message.id
    previous_intent = (select(prior.intent).where(
        prior.conversation_id == Message.conversation_id, prior.sender == "customer",
        or_(prior.created_at < Message.created_at,
            and_(prior.created_at == Message.created_at, prior_tie < current_tie)),
    ).order_by(prior.created_at.desc(), prior_tie.desc()).limit(1).correlate(Message).scalar_subquery())
    label = func.coalesce(func.nullif(previous_intent, ""), "unknown")
    query = select(label, func.count()).where(
        Message.sender == "assistant", Message.outcome.in_(("fallback", "pending", "handoff_offered")),
    ).group_by(label)
    return dict(db.execute(query).all())
