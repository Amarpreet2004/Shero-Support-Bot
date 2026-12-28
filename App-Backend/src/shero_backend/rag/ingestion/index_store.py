"""Persist FAQ index jobs and an explicitly activated snapshot."""
import json
import shutil
from pathlib import Path
from uuid import uuid4


def job_dir(root, job_id):
    if len(job_id) != 32 or any(c not in "0123456789abcdef" for c in job_id):
        raise ValueError("Invalid job ID")
    return Path(root) / "jobs" / job_id


def _write(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data), encoding="utf-8")
    temp.replace(path)


def start_job(root):
    job = {"id": uuid4().hex, "status": "building"}
    folder = job_dir(root, job["id"])
    folder.mkdir(parents=True)
    _write(folder / "job.json", job)
    return job


def copy_source(root, job, csv_path):
    path = job_dir(root, job["id"]) / "source.csv"
    shutil.copyfile(csv_path, path)
    return path


def store_index(root, job, chunks, vectors, count):
    if not chunks or len(chunks) != len(vectors) or not all(vectors):
        raise ValueError("Invalid embedding count")
    folder = job_dir(root, job["id"])
    _write(folder / "index.json", {"chunks": chunks, "vectors": vectors})
    job = {**job, "status": "ready", "faq_count": count}
    _write(folder / "job.json", job)
    return job


def fail_job(root, job):
    _write(job_dir(root, job["id"]) / "job.json", {**job, "status": "failed"})


def read_job(root, job_id):
    return json.loads((job_dir(root, job_id) / "job.json").read_text(encoding="utf-8"))


def activate_job(root, job):
    if job.get("status") != "ready":
        raise ValueError("Only ready jobs can be activated")
    _write(Path(root) / "active.json", job)
    return job
