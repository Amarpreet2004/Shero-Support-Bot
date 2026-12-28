"""Simple order reads from SQLite."""

from pathlib import Path

from sqlalchemy import text

from shero_backend.config.database import DATABASE_PATH, get_connection


def get_order(order_id: str, db_path: Path = DATABASE_PATH) -> dict | None:
    with get_connection(db_path) as connection:
        row = connection.execute(
            text("SELECT * FROM orders WHERE order_id = :order_id"),
            {"order_id": order_id},
        ).mappings().fetchone()
    return dict(row) if row else None


def get_all_orders(db_path: Path = DATABASE_PATH) -> list[dict]:
    with get_connection(db_path) as connection:
        rows = connection.execute(
            text("SELECT * FROM orders ORDER BY order_id")
        ).mappings().fetchall()
    return [dict(row) for row in rows]
