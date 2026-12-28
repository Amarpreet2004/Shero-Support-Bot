"""Database engine, sessions, and table initialization."""
from pathlib import Path
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import sessionmaker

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


def init_db(db_engine=engine):
    """Replace outdated tables; keep existing tables that match the models."""
    from shero_backend.models import conversation, order, ticket, user  # noqa: F401

    # SQLite needs an explicit transaction so a failed reset can be rolled back.
    with db_engine.connect() as connection:
        connection.exec_driver_sql("BEGIN")
        try:
            inspector = inspect(connection)
            outdated = []
            for table in Base.metadata.sorted_tables:
                if not inspector.has_table(table.name):
                    continue
                existing = {column["name"]: column for column in inspector.get_columns(table.name)}
                expected = {column.name: column for column in table.columns}
                types_match = (set(existing) == set(expected) and all(
                    existing[name]["type"]._type_affinity == expected[name].type._type_affinity
                    for name in expected
                ))
                if not types_match:
                    outdated.append(table)
            for table in reversed(outdated):
                table.drop(connection)
            Base.metadata.create_all(connection)
            # Existing databases also need the unique login-name index.
            connection.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_name ON users (name)")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
