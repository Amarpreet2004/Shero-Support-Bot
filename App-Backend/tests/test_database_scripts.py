"""Check that both script entry points use the current auth schema."""

import csv
import runpy
import sqlite3
from contextlib import closing
from pathlib import Path

from shero_backend.rag.ingestion import faq_pipeline


def test_ingest_and_reset_auth_data(tmp_path, monkeypatch):
    """Seed a temporary database, then remove its auth data with reset."""
    backend = Path(__file__).resolve().parents[1]
    scripts = backend / "scripts"
    ingest = runpy.run_path(str(scripts / "ingest_all.py"))["ingest_all"]
    reset = runpy.run_path(str(scripts / "reset_all.py"))["reset_all"]
    db_path = tmp_path / "demo.db"
    chroma_dir = tmp_path / "chroma"
    monkeypatch.setattr(
        faq_pipeline,
        "generate_embeddings",
        lambda chunks: [[0.1, 0.2, 0.3] for _ in chunks],
    )

    counts = ingest(db_path, chroma_dir)
    assert counts["Users"] == 5
    assert counts["User sessions"] == 5
    assert chroma_dir.exists()
    second_counts = ingest(db_path, chroma_dir)
    assert all(count == 0 for name, count in second_counts.items() if name != "FAQ index")
    assert second_counts["FAQ index"]["skipped"] is True
    with (backend / "data" / "knowledge_base" / "users.csv").open(newline="") as file:
        csv_ids = {row["id"] for row in csv.DictReader(file)}
    with closing(sqlite3.connect(db_path)) as db:
        users = db.execute("SELECT id, role, password_hash FROM users").fetchall()
        assert {user_id for user_id, _, _ in users} == csv_ids
        assert sorted(role for _, role, _ in users) == ["reviewer", "reviewer", "user", "user", "user"]
        assert all(password_hash.startswith("$argon2") for _, _, password_hash in users)
        assert db.execute("SELECT COUNT(*) FROM user_sessions").fetchone()[0] == 5
        assert db.execute("SELECT COUNT(*) FROM blacklisted_tokens").fetchone()[0] == 0

    reset(db_path, chroma_dir)
    assert not db_path.exists()
    assert not chroma_dir.exists()


def test_seed_ingestion_can_skip_remote_embeddings(tmp_path):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    ingest = runpy.run_path(str(scripts / "ingest_all.py"))["ingest_all"]
    def unexpected(*args, **kwargs):
        raise AssertionError("Offline setup requested FAQ embeddings")
    ingest.__globals__["ingest_faq"] = unexpected
    result = ingest(tmp_path / "offline.db", tmp_path / "index", index_faq=False)
    assert result["Users"] == 5
    assert result["FAQ index"]["skipped"] is True
    assert not (tmp_path / "index").exists()
