"""Remove the local SQLite database so it can be initialized from scratch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shero_backend.config.settings import DATABASE_PATH


def main():
    # SQLite may leave these sidecars after an unclean shutdown. Do not run while
    # another process has the database open.
    
    paths = [DATABASE_PATH, *(Path(f"{DATABASE_PATH}{suffix}") for suffix in ("-wal", "-shm", "-journal"))]
    removed = False
    for path in paths:
        try:
            path.unlink()
        except FileNotFoundError:
            continue
        print(f"Removed {path}")
        removed = True
    if not removed:
        print(f"Database does not exist: {DATABASE_PATH}")
    print("Database reset complete. Initialize the schema before using the app.")


if __name__ == "__main__":
    main()
