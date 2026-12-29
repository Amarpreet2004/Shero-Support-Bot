"""Admin endpoint for direct FAQ ingestion."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException

from shero_backend.api.routes.admin import current_admin
from shero_backend.api.routes.auth import AuthContext
from shero_backend.services.faq_ingestion_service import ingest_faq

router = APIRouter(prefix="/admin/faq-index", tags=["FAQ index"])


@router.post("")
def ingest_faq_csv(csv_content: Annotated[str, Body(media_type="text/csv")],
                   auth: Annotated[AuthContext, Depends(current_admin)]) -> dict:
    """Validate, embed, and immediately replace the shared FAQ index."""
    if not csv_content.strip() or len(csv_content.encode("utf-8")) > 2_000_000:
        raise HTTPException(422, "Provide a nonempty CSV under 2 MB")
    try:
        return ingest_faq(csv_content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
