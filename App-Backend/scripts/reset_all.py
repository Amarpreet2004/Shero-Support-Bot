"""Remove the local SQLite database so it can be initialized from scratch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shero_backend.config.settings import DATABASE_PATH


def main(db_path=DATABASE_PATH):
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
    print("Database reset complete. Run ingest_all.py to reload seed data and initialize the schema.")


if __name__ == "__main__":
    main()


reset_all = main
