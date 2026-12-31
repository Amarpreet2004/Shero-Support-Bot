"""Customer and reviewer ticket workflow tests."""

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from shero_backend.api.main import app
from shero_backend.api.routes.auth import (
    LoginRequest, RegisterRequest, current_reviewer, current_user, hasher, login,
    register, reviewer_login,
)
from shero_backend.api.routes.tickets import (
    CreateTicketRequest, ReviewRequest, create_ticket, customer_ticket,
    list_customer_tickets, list_reviewer_tickets, publish_reply, reviewer_ticket,
)
from shero_backend.models.user import User
from shero_backend.models.ticket import Ticket
from shero_backend.repositories import conversations
from shero_backend.repositories.database import init_db, make_engine


def test_customer_and_reviewer_ticket_flow(tmp_path, monkeypatch):
    """Publish a final review only through the assigned reviewer."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    engine = make_engine(tmp_path / "tickets.db")
    init_db(engine)
    paths = app.openapi()["paths"]
    assert {"/tickets", "/tickets/{ticket_id}", "/reviewer/tickets",
            "/reviewer/tickets/{ticket_id}", "/reviewer/tickets/{ticket_id}/publish"}.issubset(paths)
    try:
        with Session(engine) as db:
            for name in ("alice", "bob"):
                register(RegisterRequest(user_name=name, user_email=f"{name}@example.com",
                                         password="secret123"), db)
            for name in ("reviewer1", "reviewer2"):
                db.add(User(name=name, email=f"{name}@example.com", role="reviewer",
                            password_hash=hasher.hash("secret123")))
            db.commit()

            def auth_for(name, reviewer=False):
                """Log in an account and build its validated access context."""
                request = LoginRequest(user_name=name, password="secret123")
                pair = reviewer_login(request, db) if reviewer else login(request, db)
                credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=pair["access_token"])
                return current_reviewer(credentials, db) if reviewer else current_user(credentials, db)

            alice, bob = auth_for("alice"), auth_for("bob")
            reviewer1, reviewer2 = auth_for("reviewer1", True), auth_for("reviewer2", True)
            conversation = conversations.create_conversation(db, alice.user.id, "Delivery")
            conversations.add_message(db, conversation.id, "customer", "Where is my order?")
            db.commit()

            with pytest.raises(HTTPException) as denied:
                create_ticket(CreateTicketRequest(conversation_id=conversation.id), bob, db)
            assert denied.value.status_code == 404
            with pytest.raises(HTTPException) as denied:
                create_ticket(CreateTicketRequest(conversation_id=conversation.id, order_id="missing"), alice, db)
            assert denied.value.status_code == 404

            created = create_ticket(CreateTicketRequest(conversation_id=conversation.id), alice, db)
            ticket_id = created["id"]
            assert created["status"] == "assigned" and created["reply"] is None
            assert [item["id"] for item in list_customer_tickets(alice, db)] == [ticket_id]
            assert list_customer_tickets(bob, db) == []
            with pytest.raises(HTTPException) as denied:
                customer_ticket(ticket_id, bob, db)
            assert denied.value.status_code == 404

            assigned_id = db.get(Ticket, ticket_id).assigned_reviewer_id
            assert assigned_id in {reviewer1.user.id, reviewer2.user.id}
            if assigned_id != reviewer1.user.id:
                reviewer1, reviewer2 = reviewer2, reviewer1
            assert list_reviewer_tickets(reviewer1, db, "queued", "unassigned") == []
            assert [item["id"] for item in list_reviewer_tickets(reviewer1, db, "assigned", "mine")] == [ticket_id]
            inspected = reviewer_ticket(ticket_id, reviewer1, db)
            assert inspected["messages"][0]["content"] == "Where is my order?"
            assert "Where is my order?" in inspected["summary"]
            assert customer_ticket(ticket_id, alice, db)["reply"] is None
            assert customer_ticket(ticket_id, alice, db)["decision"] is None
            request = ReviewRequest(decision="replacement", reply="Replacement approved.")
            with pytest.raises(HTTPException) as denied:
                publish_reply(ticket_id, ReviewRequest(decision="replacement", reply="   "), reviewer1, db)
            assert denied.value.status_code == 422
            assert customer_ticket(ticket_id, alice, db)["reply"] is None
            with pytest.raises(HTTPException) as denied:
                publish_reply(ticket_id, request, reviewer2, db)
            assert denied.value.status_code == 403

            published = publish_reply(ticket_id, request, reviewer1, db)
            assert published["status"] == "pending_action"
            customer_view = customer_ticket(ticket_id, alice, db)
            assert customer_view["reply"] == "Replacement approved."
            assert customer_view["decision"] == "replacement"
            assert customer_view["reply_published_at"] is not None
            with pytest.raises(HTTPException) as denied:
                publish_reply(ticket_id, request, reviewer1, db)
            assert denied.value.status_code == 409

            unassigned = create_ticket(CreateTicketRequest(conversation_id=conversation.id), alice, db)
            unassigned_ticket = db.get(Ticket, unassigned["id"])
            unassigned_ticket.assigned_reviewer_id = None
            unassigned_ticket.status = "queued"
            db.commit()
            final = publish_reply(unassigned["id"], ReviewRequest(decision="more_information_needed", reply="Please provide details."), reviewer2, db)
            assert final["assigned_reviewer_id"] == reviewer2.user.id
            assert final["status"] == "pending_customer"
    finally:
        engine.dispose()
