"""Check that both script entry points use the current auth schema."""

import csv
import runpy
import sqlite3
from contextlib import closing
from pathlib import Path


def test_ingest_and_reset_auth_data(tmp_path):
    """Seed a temporary database, then remove its auth data with reset."""
    backend = Path(__file__).resolve().parents[1]
    scripts = backend / "scripts"
    ingest = runpy.run_path(str(scripts / "ingest_all.py"))["ingest_all"]
    reset = runpy.run_path(str(scripts / "reset_all.py"))["reset_all"]
    db_path = tmp_path / "demo.db"

    counts = ingest(db_path)
    assert counts["Users"] == 5
    assert counts["User sessions"] == 5
    assert all(count == 0 for count in ingest(db_path).values())
    with (backend / "data" / "knowledge_base" / "users.csv").open(newline="") as file:
        csv_ids = {row["id"] for row in csv.DictReader(file)}
    with closing(sqlite3.connect(db_path)) as db:
        users = db.execute("SELECT id, role, password_hash FROM users").fetchall()
        assert {user_id for user_id, _, _ in users} == csv_ids
        assert sorted(role for _, role, _ in users) == ["reviewer", "reviewer", "user", "user", "user"]
        assert all(password_hash.startswith("$argon2") for _, _, password_hash in users)
        assert db.execute("SELECT COUNT(*) FROM user_sessions").fetchone()[0] == 5
        assert db.execute("SELECT COUNT(*) FROM blacklisted_tokens").fetchone()[0] == 0

    reset(db_path)
    assert not db_path.exists()
