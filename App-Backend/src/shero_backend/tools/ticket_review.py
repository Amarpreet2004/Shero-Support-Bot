"""Store a human decision and expose the public ticket status."""

from sqlalchemy import select

from shero_backend.tools.create_ticket import get_engine, init_ticket_db, ticket_reviews, tickets

PUBLIC_TICKET = select(
    tickets.c.id.label("ticket_id"), tickets.c.status, ticket_reviews.c.public_reply,
).select_from(tickets.outerjoin(ticket_reviews, tickets.c.id == ticket_reviews.c.ticket_id))


def queued_tickets(db_path):
    if not db_path.exists():
        return []
    query = select(
        tickets.c.id.label("ticket_id"), tickets.c.category, tickets.c.description,
        tickets.c.contact_channel, tickets.c.order_id, tickets.c.created_at,
    ).where(tickets.c.status == "queued").order_by(tickets.c.created_at, tickets.c.id)
    with get_engine(db_path).connect() as connection:
        return [dict(row) for row in connection.execute(query).mappings()]


def get_ticket(ticket_id, db_path):
    if not db_path.exists():
        return None
    with init_ticket_db(db_path).connect() as connection:
        row = connection.execute(PUBLIC_TICKET.where(tickets.c.id == ticket_id)).mappings().first()
        return dict(row) if row is not None else None


def save_review(ticket_id, decision, db_path):
    if decision["status"] not in {"approved", "rejected"}:
        raise ValueError("Invalid review decision.")
    with init_ticket_db(db_path).begin() as connection:
        updated = connection.execute(
            tickets.update()
            .where(tickets.c.id == ticket_id, tickets.c.status == "queued")
            .values(status=decision["status"])
        )
        if updated.rowcount:
            connection.execute(ticket_reviews.insert().values(
                ticket_id=ticket_id, public_reply=decision.get("public_reply"),
            ))
        row = connection.execute(PUBLIC_TICKET.where(tickets.c.id == ticket_id)).mappings().first()
        if row is None:
            raise ValueError("Ticket not found.")
        return dict(row)
