"""Admin routes for candidate FAQ index builds and activation."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException

from shero_backend.api.routes.admin import current_admin
from shero_backend.api.routes.auth import AuthContext
from shero_backend.rag.ingestion.index_store import (
    activate_job, active_job_id, job_dir, read_job, save_job,
)
from shero_backend.rag.ingestion.jobs import build_candidate

router = APIRouter(prefix="/admin/faq-index", tags=["FAQ index"])


@router.post("", status_code=202)
def start_faq_index(csv_content: Annotated[str, Body(media_type="text/csv")],
                    background_tasks: BackgroundTasks,
                    auth: Annotated[AuthContext, Depends(current_admin)]) -> dict:
    """Save a CSV upload and start building a candidate index."""
    if not csv_content.strip() or len(csv_content.encode("utf-8")) > 2_000_000:
        raise HTTPException(422, "Provide a nonempty CSV under 2 MB")
    job_id = uuid4().hex
    path = job_dir(job_id)
    path.mkdir(parents=True, exist_ok=True)
    (path / "source.csv").write_text(csv_content, encoding="utf-8")
    job = {"id": job_id, "status": "queued", "created_at": datetime.now(UTC).isoformat(),
           "validation": None, "indexing": None, "error": None}
    save_job(job)
    background_tasks.add_task(build_candidate, job_id)
    return job


@router.get("/jobs/{job_id}")
def get_faq_index_job(job_id: str, auth: Annotated[AuthContext, Depends(current_admin)]) -> dict:
    """Return validation and indexing results for one candidate."""
    job = read_job(job_id)
    if job is None:
        raise HTTPException(404, "FAQ index job not found")
    return {**job, "active": active_job_id() == job_id}


@router.post("/jobs/{job_id}/activate")
def activate_faq_index(job_id: str, auth: Annotated[AuthContext, Depends(current_admin)]) -> dict:
    """Activate only a successfully indexed candidate."""
    job = read_job(job_id)
    if job is None:
        raise HTTPException(404, "FAQ index job not found")
    if job["status"] != "ready" or not (job_dir(job_id) / "chroma").is_dir():
        raise HTTPException(409, "FAQ index is not ready")
    activate_job(job_id)
    return {**job, "active": True}
