"""Build a candidate FAQ index from an uploaded CSV snapshot."""

from shero_backend.rag.ingestion.chunking import chunk_faq
from shero_backend.rag.ingestion.embeddings import generate_embeddings
from shero_backend.rag.ingestion.faq_loader import load_faq
from shero_backend.rag.ingestion.index_store import job_dir, read_job, save_job
from shero_backend.rag.ingestion.preprocessing import preprocess_faq
from shero_backend.rag.ingestion.vector_store import upsert_chunks


def build_candidate(job_id: str) -> None:
    """Validate, embed, and store a candidate without activating it."""
    job = read_job(job_id)
    if job is None:
        return
    job["status"] = "building"
    save_job(job)
    try:
        data = load_faq(job_dir(job_id) / "source.csv")
        required = ("faq_id", "question", "answer")
        if data[list(required)].isna().any().any():
            raise ValueError("FAQ rows must have an ID, question, and answer")
        data["faq_id"] = data["faq_id"].astype(str).str.strip()
        for column in required:
            if data[column].astype(str).str.strip().eq("").any():
                raise ValueError(f"FAQ {column} cannot be blank")
        if data["faq_id"].astype(str).duplicated().any():
            raise ValueError("FAQ IDs must be unique")
        clean = preprocess_faq(data)
        if len(clean) != len(data):
            raise ValueError("FAQ questions must be unique")
        chunks = chunk_faq(clean)
        if not chunks:
            raise ValueError("No FAQ chunks were produced")
        job["validation"] = {"rows": len(clean), "chunks": len(chunks)}
        save_job(job)
        embeddings = generate_embeddings(chunks)
        job["indexing"] = upsert_chunks(chunks, embeddings, index_dir=job_dir(job_id) / "chroma")
        job["status"] = "ready"
    except Exception as exc:
        job["status"] = "failed"
        job["error"] = str(exc)
    save_job(job)
