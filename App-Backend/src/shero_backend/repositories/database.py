"""Database engine, sessions, and table initialization."""
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.orm import Session

from shero_backend.config.settings import DATABASE_PATH

from shero_backend.models.base import Base

def make_engine(db_path=DATABASE_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine

engine = make_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def commit(db: Session) -> None:
    """Commit one completed service operation."""
    db.commit()


def rollback(db: Session) -> None:
    """Discard a failed service operation."""
    db.rollback()


def flush(db: Session) -> None:
    """Write pending rows within the current transaction."""
    db.flush()


def refresh(db: Session, record) -> None:
    """Reload an updated record after an atomic database operation."""
    db.refresh(record)


def init_db(db_engine=engine):
    """Create missing tables from the current models; reset old databases first."""
    from shero_backend.models import conversation, order, ticket, user  # noqa: F401

    Base.metadata.create_all(db_engine)
