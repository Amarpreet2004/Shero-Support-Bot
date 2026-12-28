"""Small file store for FAQ index jobs and the active index pointer."""

import json
import re
from pathlib import Path

from shero_backend.config.settings import INDEX_DIR


def job_dir(job_id: str) -> Path:
    """Return a safe directory for a generated job ID."""
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise ValueError("Invalid job ID")
    return INDEX_DIR / "jobs" / job_id


def read_job(job_id: str) -> dict | None:
    """Read a saved job, or return None when it does not exist."""
    try:
        path = job_dir(job_id) / "job.json"
    except ValueError:
        return None
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_job(job: dict) -> None:
    """Write a job result atomically."""
    path = job_dir(job["id"])
    path.mkdir(parents=True, exist_ok=True)
    temporary = path / "job.json.tmp"
    temporary.write_text(json.dumps(job, indent=2), encoding="utf-8")
    temporary.replace(path / "job.json")


def active_job_id() -> str | None:
    """Read the ID of the activated FAQ index."""
    active = INDEX_DIR / "active.json"
    if not active.is_file():
        return None
    try:
        job_id = json.loads(active.read_text(encoding="utf-8"))["id"]
        job_dir(job_id)
    except (ValueError, KeyError):
        return None
    return job_id


def active_index_dir() -> Path | None:
    """Return the activated Chroma directory, if one is available."""
    job_id = active_job_id()
    if job_id is None:
        return None
    path = job_dir(job_id) / "chroma"
    return path if path.is_dir() else None


def activate_job(job_id: str) -> None:
    """Atomically point retrieval at a ready candidate index."""
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    temporary = INDEX_DIR / "active.json.tmp"
    temporary.write_text(json.dumps({"id": job_id}), encoding="utf-8")
    temporary.replace(INDEX_DIR / "active.json")
