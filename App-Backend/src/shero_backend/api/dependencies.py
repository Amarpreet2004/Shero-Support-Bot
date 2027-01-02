"""Shared API infrastructure dependencies."""

from shero_backend.repositories.database import SessionLocal


def get_db():
    """Provide one database session for an API request."""
    with SessionLocal() as db:
        yield db
