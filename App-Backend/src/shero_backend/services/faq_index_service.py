"""Validate and ingest approved FAQ CSV content."""

from pathlib import Path

from shero_backend.rag.ingestion.faq_pipeline import ingest_faq


def ingest_csv(csv_content: str) -> dict:
    """Validate the upload size before replacing the FAQ index."""
    if not csv_content.strip() or len(csv_content.encode("utf-8")) > 2_000_000:
        raise ValueError("Provide a nonempty CSV under 2 MB")
    return ingest_faq(csv_content)


def reingest_csv(path: Path) -> dict:
    """Read and ingest the configured FAQ file."""
    csv_content = path.read_text(encoding="utf-8-sig")
    if not csv_content.strip() or len(csv_content.encode("utf-8")) > 2_000_000:
        raise ValueError("Configured FAQ CSV must be nonempty and under 2 MB")
    return ingest_faq(csv_content)
