"""Administrator ticket management and audit tests."""

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from shero_backend.api.main import app
from shero_backend.api.routes.admin import admin_login, current_admin
from shero_backend.api.routes.admin_tickets import (
    AssignRequest, UpdateTicketRequest, admin_conversation_messages,
    admin_ticket, admin_tickets, assign_ticket, ticket_audit, update_ticket,
)
from shero_backend.api.routes.auth import (
    LoginRequest, RegisterRequest, current_reviewer, current_user, hasher,
    login, register, reviewer_login,
)
from shero_backend.api.routes.tickets import (
    CreateTicketRequest, DraftRequest, create_ticket, customer_ticket,
    publish_reply, save_draft,
)
from shero_backend.models.user import User
from shero_backend.repositories import conversations
from shero_backend.repositories.database import init_db, make_engine


def test_admin_ticket_management_and_audit(tmp_path, monkeypatch):
    """Record customer, reviewer, and admin changes to a ticket."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    monkeypatch.setenv("ADMIN_USERNAME", "operator")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-secret-123")
    engine = make_engine(tmp_path / "admin_tickets.db")
    init_db(engine)
    paths = app.openapi()["paths"]
    assert {"/admin/tickets", "/admin/tickets/{ticket_id}",
            "/admin/conversations/{conversation_id}/messages",
            "/admin/tickets/{ticket_id}/assign",
            "/admin/tickets/{ticket_id}/audit"}.issubset(paths)
    try:
        with Session(engine) as db:
            register(RegisterRequest(user_name="alice", user_email="alice@example.com",
                                     password="secret123"), db)
            reviewer = User(name="reviewer", email="reviewer@example.com", role="reviewer",
                            password_hash=hasher.hash("secret123"))
            db.add(reviewer)
            db.commit()

            def context(pair, role):
                """Validate a role's access token before calling a route."""
                credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=pair["access_token"])
                return {"user": current_user, "reviewer": current_reviewer,
                        "admin": current_admin}[role](credentials, db)

            alice = context(login(LoginRequest(user_name="alice", password="secret123"), db), "user")
            admin = context(admin_login(LoginRequest(user_name="operator", password="admin-secret-123"), db), "admin")
            reviewer_auth = context(reviewer_login(LoginRequest(user_name="reviewer", password="secret123"), db), "reviewer")
            conversation = conversations.create_conversation(db, alice.user.id, "Help")
            conversations.add_message(db, conversation.id, "customer", "My item is damaged")
            db.commit()
            ticket_id = create_ticket(CreateTicketRequest(conversation_id=conversation.id), alice, db)["id"]

            assert [item["id"] for item in admin_tickets(admin, db, "queued")] == [ticket_id]
            assert admin_ticket(ticket_id, admin, db)["summary"].startswith("Customer:")
            assert admin_conversation_messages(conversation.id, admin, db)[0]["content"] == "My item is damaged"
            with pytest.raises(HTTPException) as denied:
                assign_ticket(ticket_id, AssignRequest(reviewer_id=alice.user.id), admin, db)
            assert denied.value.status_code == 422

            assigned = assign_ticket(ticket_id, AssignRequest(reviewer_id=reviewer.id), admin, db)
            assert assigned["assigned_reviewer_id"] == reviewer.id
            assert [item["id"] for item in admin_tickets(admin, db, reviewer_id=reviewer.id)] == [ticket_id]
            with pytest.raises(HTTPException) as denied:
                update_ticket(ticket_id, UpdateTicketRequest(published_reply="Too early"), admin, db)
            assert denied.value.status_code == 409

            save_draft(ticket_id, DraftRequest(decision="replacement", draft_reply="Replacement approved"), reviewer_auth, db)
            publish_reply(ticket_id, reviewer_auth, db)
            changed = update_ticket(ticket_id, UpdateTicketRequest(status="resolved",
                                published_reply="Replacement has shipped"), admin, db)
            assert changed["status"] == "resolved"
            assert customer_ticket(ticket_id, alice, db)["reply"] == "Replacement has shipped"
            actions = [entry["action"] for entry in ticket_audit(ticket_id, admin, db)]
            assert actions == ["created", "assigned", "draft_saved", "published", "updated"]
            with pytest.raises(HTTPException) as missing:
                ticket_audit("missing", admin, db)
            assert missing.value.status_code == 404
    finally:
        engine.dispose()
