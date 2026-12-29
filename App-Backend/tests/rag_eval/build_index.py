"""Build and activate the FAQ index for live evaluation."""

from datetime import UTC, datetime
from uuid import uuid4

from shero_backend.config.settings import FAQ_CSV_PATH
from shero_backend.rag.ingestion.index_store import (
    activate_job, active_job_id, job_dir, read_job, save_job,
)
from shero_backend.rag.ingestion.jobs import build_candidate


def main():
    if active_job_id():
        print("An active index already exists. Keeping it.")
        return
    job_id = uuid4().hex
    folder = job_dir(job_id)
    folder.mkdir(parents=True)
    (folder / "source.csv").write_bytes(FAQ_CSV_PATH.read_bytes())
    save_job({"id": job_id, "status": "queued", "created_at": datetime.now(UTC).isoformat()})
    print("Building the FAQ index with Gemini embeddings...", flush=True)
    build_candidate(job_id)
    job = read_job(job_id)
    if job["status"] != "ready":
        raise SystemExit("Index build failed. Inspect the local job status for details.")
    activate_job(job_id)
    print("FAQ index activated.", job.get("indexing"))


if __name__ == "__main__":
    main()
