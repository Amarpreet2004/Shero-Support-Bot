"""Database setup for the support-bot SQLAlchemy models."""
from pathlib import Path
from sqlalchemy import create_engine, event
from shero_backend.config.paths import DATABASE_PATH
from shero_backend.models.base import Base


def make_engine(db_path=DATABASE_PATH):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path.as_posix()}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def init_db(engine):
    from shero_backend.models import conversation, order, ticket, user  # noqa: F401
    Base.metadata.create_all(engine)
