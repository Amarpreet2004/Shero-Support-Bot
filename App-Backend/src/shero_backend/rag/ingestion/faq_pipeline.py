"""Reusable FAQ CSV validation, embedding, and Chroma ingestion pipeline."""

from io import StringIO
from threading import Lock

import chromadb

from shero_backend.config.settings import CHROMA_DIR, COLLECTION_NAME
from shero_backend.rag.ingestion.chunking import chunk_faq
from shero_backend.rag.ingestion.embeddings import generate_embeddings
from shero_backend.rag.ingestion.faq_loader import load_faq
from shero_backend.rag.ingestion.preprocessing import preprocess_faq
from shero_backend.rag.ingestion.vector_store import upsert_chunks

_ingestion_lock = Lock()


def faq_index_count(index_dir=CHROMA_DIR) -> int:
    """Return the number of indexed FAQ chunks, creating an empty collection if needed."""
    client = chromadb.PersistentClient(path=str(index_dir))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
    )
    return collection.count()


def ingest_faq(csv_content: str, *, skip_if_indexed=False, index_dir=CHROMA_DIR) -> dict:
    """Validate and index FAQ CSV content, optionally skipping a populated collection."""
    with _ingestion_lock:
        if skip_if_indexed and (existing := faq_index_count(index_dir)) > 0:
            return {
                "rows": 0,
                "chunks": 0,
                "indexed": 0,
                "total": existing,
                "skipped": True,
                "reason": "FAQ index already contains data",
                "collection": COLLECTION_NAME,
            }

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
        result = upsert_chunks(chunks, vectors, index_dir=index_dir, replace=True)
        return {"rows": len(clean), "chunks": len(chunks), "skipped": False, **result}
