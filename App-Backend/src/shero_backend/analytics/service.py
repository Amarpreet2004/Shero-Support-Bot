"""Dashboard metric definitions for cohorts created in an inclusive UTC date range."""
from .queries import ELIGIBLE_STATUSES, OPEN_STATUSES, intent_counts, ticket_status_counts


def dashboard_analytics(db, start_date=None, end_date=None):
    intents = intent_counts(db, start_date, end_date)
    total_messages = sum(intents.values())
    statuses = ticket_status_counts(db, start_date, end_date)
    eligible = sum(statuses.get(status, 0) for status in ELIGIBLE_STATUSES)
    resolved = statuses.get("resolved", 0)
    open_statuses = {status: statuses[status] for status in OPEN_STATUSES if statuses.get(status, 0)}
    return {
        "period": {"start_date": start_date.isoformat() if start_date else None,
                   "end_date": end_date.isoformat() if end_date else None, "timezone": "UTC"},
        "intent_distribution": {"total_messages": total_messages, "counts": intents,
                                "percentages": {key: round(count * 100 / total_messages, 2)
                                                for key, count in intents.items()}},
        "ticket_resolution": {"resolved": resolved, "eligible": eligible,
                              "rate": resolved / eligible if eligible else None},
        "escalation_count": sum(statuses.values()),
        "unresolved_requests": {"total": sum(open_statuses.values()), "by_status": open_statuses},
        "metric_notes": {
            "intent_distribution": "Customer messages by recorded intent; missing labels are unknown.",
            "ticket_resolution": "Current resolved status divided by tickets in recognized open, resolved, or rejected statuses; not confirmed chat resolution.",
            "escalation_count": "Tickets created for human support, counted once per ticket.",
            "unresolved_requests": "Tickets currently open; excludes chats without tickets.",
            "period": "Inclusive UTC creation dates; ticket status is current, not historical as of the end date.",
        },
    }
