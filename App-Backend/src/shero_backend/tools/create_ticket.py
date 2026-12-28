"""Validate and save confirmed demo tickets in SQLite."""

from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from sqlalchemy import Column, DateTime, ForeignKey, MetaData, String, Table, Text, create_engine, func
from sqlalchemy.dialects.sqlite import insert

from shero_backend.config.paths import DATA_DIR

TICKET_DB = DATA_DIR / "tickets.sqlite3"
metadata = MetaData()

tickets = Table(
    "tickets",
    metadata,
    Column("id", String(64), primary_key=True),
    Column("category", String(64), nullable=False),
    Column("description", Text, nullable=False),
    Column("contact_channel", String(32), nullable=False),
    Column("order_id", String(64), nullable=True),
    Column("status", String(32), nullable=False, server_default="queued"),
    Column("created_at", DateTime, nullable=False, server_default=func.current_timestamp()),
)

ticket_reviews = Table(
    "ticket_reviews",
    metadata,
    Column("ticket_id", String(64), ForeignKey("tickets.id"), primary_key=True),
    Column("public_reply", Text, nullable=True),
    Column("reviewed_at", DateTime, nullable=False, server_default=func.current_timestamp()),
)


@lru_cache(maxsize=8)
def get_engine(db_path: Path = TICKET_DB):
    resolved = Path(db_path).resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{resolved.as_posix()}", future=True)


def init_ticket_db(db_path: Path = TICKET_DB):
    engine = get_engine(db_path)
    metadata.create_all(engine)
    return engine


def prepare_ticket(draft):
    ticket = {}

    for field in ("category", "description", "contact_channel", "order_id"):
        value = draft.get(field, "")
        if not isinstance(value, str):
            raise TypeError(f"{field} must be text.")

        ticket[field] = value.strip()
    if not ticket["category"] or not ticket["description"]:
        raise ValueError("Please provide the issue category and a short description.")

    if ticket["contact_channel"] not in {"chat", "email", "phone"}:
        raise ValueError("Which contact channel do you prefer: chat, email, or phone?")

    ticket["order_id"] = ticket["order_id"].upper()
    return ticket


def create_ticket(draft, db_path=TICKET_DB, ticket_id=None):
    
    ticket = prepare_ticket(draft)
    ticket_id = ticket_id or f"TKT-{uuid4().hex.upper()}"
    values = {
        **ticket,
        "id": ticket_id,
        "order_id": ticket["order_id"] or None,
        "status": "queued",
    }
    statement = (
        insert(tickets)
        .values(**values)
        .on_conflict_do_nothing(index_elements=[tickets.c.id])
    )
    with init_ticket_db(db_path).begin() as connection:
        connection.execute(statement)
    return {"ticket_id": ticket_id, "status": "queued"}
