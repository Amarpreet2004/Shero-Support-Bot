"""Validate and ingest an FAQ CSV into the shared Chroma vector store."""

from io import StringIO
from threading import Lock

from shero_backend.rag.ingestion.chunking import chunk_faq
from shero_backend.rag.ingestion.embeddings import generate_embeddings
from shero_backend.rag.ingestion.faq_loader import load_faq
from shero_backend.rag.ingestion.preprocessing import preprocess_faq
from shero_backend.rag.ingestion.vector_store import upsert_chunks

_ingestion_lock = Lock()


def ingest_faq(csv_content: str) -> dict:
    """Replace the searchable FAQ data after validating and embedding the CSV."""
    faqs = load_faq(StringIO(csv_content))
    required = ["faq_id", "question", "answer"]
    if faqs[required].isna().any().any():
        raise ValueError("FAQ rows must have an ID, question, and answer")
    for column in required:
        faqs[column] = faqs[column].astype(str).str.strip()
        if faqs[column].eq("").any():
            raise ValueError(f"FAQ {column} cannot be blank")
    if faqs["faq_id"].duplicated().any():
        raise ValueError("FAQ IDs must be unique")
    clean = preprocess_faq(faqs)
    if len(clean) != len(faqs):
        raise ValueError("FAQ questions must be unique")
    chunks = chunk_faq(clean)
    if not chunks:
        raise ValueError("No FAQ chunks were produced")
    vectors = generate_embeddings(chunks)
    with _ingestion_lock:
        result = upsert_chunks(chunks, vectors, replace=True)
    return {"rows": len(clean), "chunks": len(chunks), **result}
