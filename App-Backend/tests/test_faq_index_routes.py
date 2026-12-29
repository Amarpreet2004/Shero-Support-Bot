"""Direct admin FAQ ingestion and retrieval tests."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from shero_backend.api.main import app
from shero_backend.api.routes.auth import get_db
from shero_backend.rag.ingestion.vector_store import upsert_chunks
from shero_backend.rag.retrieval import keyword_retriever, semantic_retriever
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services import faq_ingestion_service


def test_admin_can_replace_and_search_faq_index(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    monkeypatch.setenv("ADMIN_USERNAME", "operator")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-secret-123")
    index_dir = tmp_path / "chroma"
    monkeypatch.setattr(keyword_retriever, "CHROMA_DIR", index_dir)
    monkeypatch.setattr(semantic_retriever, "CHROMA_DIR", index_dir)
    monkeypatch.setattr(semantic_retriever, "embed_texts", lambda texts, **kwargs: [[0.1, 0.2, 0.3]])
    monkeypatch.setattr(faq_ingestion_service, "generate_embeddings", lambda chunks: [[0.1, 0.2, 0.3] for _ in chunks])
    monkeypatch.setattr(faq_ingestion_service, "upsert_chunks", lambda chunks, vectors, **kwargs: upsert_chunks(chunks, vectors, index_dir=index_dir, **kwargs))
    engine = make_engine(tmp_path / "admin.db")
    init_db(engine)

    def test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    client = TestClient(app)
    try:
        first = "faq_id,question,answer\nFAQ-1,How can I return a purchase?,Return within 7 days.\nFAQ-2,Where is my shipment?,Check tracking.\n"
        assert client.post("/admin/faq-index", content=first, headers={"Content-Type": "text/csv"}).status_code == 401
        login = client.post("/admin/login", json={"user_name": "operator", "password": "admin-secret-123"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}", "Content-Type": "text/csv"}
        response = client.post("/admin/faq-index", content=first, headers=headers)
        assert response.status_code == 200
        assert response.json()["rows"] == 2 and response.json()["total"] == 2
        assert keyword_retriever.keyword_search("return purchase")[0]["article_id"] == "FAQ-1"
        assert {item["article_id"] for item in semantic_retriever.semantic_search("return")} == {"FAQ-1", "FAQ-2"}

        duplicate = "faq_id,question,answer\nFAQ-1,First?,Answer.\nFAQ-1,Second?,Answer.\n"
        assert client.post("/admin/faq-index", content=duplicate, headers=headers).status_code == 422
        assert keyword_retriever.keyword_search("return purchase")[0]["article_id"] == "FAQ-1"

        replacement = "faq_id,question,answer\nFAQ-3,How to cancel?,Contact support.\n"
        response = client.post("/admin/faq-index", content=replacement, headers=headers)
        assert response.status_code == 200 and response.json()["total"] == 1
        assert keyword_retriever.keyword_search("return purchase") == []
        assert keyword_retriever.keyword_search("cancel")[0]["article_id"] == "FAQ-3"
        assert client.get("/admin/faq-index/jobs", headers=headers).status_code == 404
        assert client.post("/admin/faq-index/jobs/example/activate", headers=headers).status_code == 404
    finally:
        client.close()
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
