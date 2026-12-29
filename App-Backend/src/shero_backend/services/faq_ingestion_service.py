"""Coordinate admin-only FAQ ingestion and activation."""
from sqlalchemy.orm import Session

from shero_backend.config.settings import INDEX_DIR
from shero_backend.models.user import User
from shero_backend.rag.ingestion import index_store
from shero_backend.rag.ingestion.chunking import chunk_faq
from shero_backend.rag.ingestion.embeddings import embed_texts
from shero_backend.rag.ingestion.faq_loader import validate_faq_csv


def _admin(db: Session, admin_id: str):
    admin = db.get(User, admin_id)
    if not admin or not admin.is_active or admin.role != "admin":
        raise PermissionError("Active admin required")


def build_candidate_index(db: Session, admin_id: str, csv_path, *, root=INDEX_DIR, embedder=embed_texts):
    _admin(db, admin_id)
    job = index_store.start_job(root)
    try:
        source = index_store.copy_source(root, job, csv_path)
        faqs = validate_faq_csv(source)
        chunks = chunk_faq(faqs)
        vectors = embedder([chunk["text"] for chunk in chunks], "RETRIEVAL_DOCUMENT")
        return index_store.store_index(root, job, chunks, vectors, len(faqs))
    except Exception:
        index_store.fail_job(root, job)
        raise


def get_ingestion_status(db: Session, admin_id: str, job_id: str, *, root=INDEX_DIR):
    _admin(db, admin_id)
    return index_store.read_job(root, job_id)


def activate_index(db: Session, admin_id: str, job_id: str, *, root=INDEX_DIR):
    job = get_ingestion_status(db, admin_id, job_id, root=root)
    return index_store.activate_job(root, job)
