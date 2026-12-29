"""Candidate FAQ index build and activation tests."""

import pytest
from fastapi import BackgroundTasks, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from shero_backend.api.main import app
from shero_backend.api.routes.admin import admin_login, current_admin
from shero_backend.api.routes.auth import LoginRequest
from shero_backend.api.routes.faq_index import (
    activate_faq_index, get_faq_index_job, start_faq_index,
)
from shero_backend.rag.ingestion import index_store, jobs
from shero_backend.rag.retrieval.hybrid_retriever import hybrid_search
from shero_backend.repositories.database import init_db, make_engine


def test_faq_candidate_build_and_activation(tmp_path, monkeypatch):
    """Activate only a validated index and retrieve from it afterward."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    monkeypatch.setenv("ADMIN_USERNAME", "operator")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-secret-123")
    monkeypatch.setattr(index_store, "INDEX_DIR", tmp_path / "faq_index")
    monkeypatch.setattr(jobs, "generate_embeddings", lambda chunks: [[0.1, 0.2, 0.3] for _ in chunks])
    engine = make_engine(tmp_path / "admin.db")
    init_db(engine)
    assert {"/admin/faq-index", "/admin/faq-index/jobs/{job_id}",
            "/admin/faq-index/jobs/{job_id}/activate"}.issubset(app.openapi()["paths"])
    try:
        with Session(engine) as db:
            pair = admin_login(LoginRequest(user_name="operator", password="admin-secret-123"), db)
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=pair["access_token"])
            admin = current_admin(credentials, db)
            csv_content = ("faq_id,question,answer\n"
                           "FAQ-1,How can I return a purchase?,Return within 30 days.\n"
                           "FAQ-2,Where is my shipment?,Check the tracking page.\n")
            background = BackgroundTasks()
            queued = start_faq_index(csv_content, background, admin)
            assert queued["status"] == "queued" and len(background.tasks) == 1
            with pytest.raises(HTTPException) as early:
                activate_faq_index(queued["id"], admin)
            assert early.value.status_code == 409

            jobs.build_candidate(queued["id"])
            ready = get_faq_index_job(queued["id"], admin)
            assert ready["status"] == "ready"
            assert ready["validation"]["rows"] == 2
            assert ready["indexing"]["indexed"] >= 2
            assert ready["active"] is False
            assert activate_faq_index(queued["id"], admin)["active"] is True
            assert index_store.active_index_dir() == index_store.job_dir(queued["id"]) / "chroma"
            result = hybrid_search("How can I return a purchase?")
            assert result["found"] is True
            assert result["article_id"] == "FAQ-1"

            duplicate = ("faq_id,question,answer\n"
                         "FAQ-1,First question?,First answer.\n"
                         "FAQ-1,Second question?,Second answer.\n")
            failed = start_faq_index(duplicate, BackgroundTasks(), admin)
            jobs.build_candidate(failed["id"])
            assert get_faq_index_job(failed["id"], admin)["status"] == "failed"
            with pytest.raises(HTTPException) as rejected:
                activate_faq_index(failed["id"], admin)
            assert rejected.value.status_code == 409
            assert index_store.active_job_id() == queued["id"]
    finally:
        engine.dispose()
