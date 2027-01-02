"""Assemble administrator monitor metrics from repository counts."""

from datetime import date

from sqlalchemy.orm import Session

from shero_backend.analytics.service import dashboard_analytics
from shero_backend.repositories.monitor import monitor_counts


def report(db: Session, start_date: date | None = None, end_date: date | None = None) -> dict:
    """Return the legacy and dashboard metrics for a valid date range."""
    if start_date and end_date and start_date > end_date:
        raise ValueError("start_date must not be after end_date")
    counts = monitor_counts(db)
    outcomes = counts["outcomes"]
    turns = sum(outcomes.values())
    tickets = counts["tickets"]
    return {**counts, "recorded_turns": turns,
            "automated_answer_rate": outcomes.get("answered", 0) / turns if turns else None,
            "fallback_rate": outcomes.get("fallback", 0) / turns if turns else None,
            "escalations": tickets,
            "ticket_resolution_rate": counts["resolved_tickets"] / tickets if tickets else None,
            **dashboard_analytics(db, start_date, end_date)}
