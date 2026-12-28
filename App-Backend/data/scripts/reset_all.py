"""Remove the local SQLite database so it can be initialized from scratch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from shero_backend.config.settings import DATABASE_PATH


def reset_all(db_path=DATABASE_PATH):
    """Remove the app database, including users, sessions, and blacklist."""
    # Stop the app first so SQLite has closed the database and sidecar files.
    db_path = Path(db_path)
    paths = [db_path, *(Path(f"{db_path}{suffix}") for suffix in ("-wal", "-shm", "-journal"))]
    removed = False
    for path in paths:
        try:
            path.unlink()
        except FileNotFoundError:
            continue
        print(f"Removed {path}")
        removed = True
    if not removed:
        print(f"Database does not exist: {db_path}")
    print("Database reset complete. Run ingest_all.py or start the app to recreate the schema.")


def main():
    """Reset the configured application database from the command line."""
    reset_all()


if __name__ == "__main__":
    main()
