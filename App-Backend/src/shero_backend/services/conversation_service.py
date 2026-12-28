"""Customer-scoped conversation operations."""
from sqlalchemy.orm import Session
from shero_backend.models.user import User
from shero_backend.repositories import conversations


def _validate_customer(db: Session, customer_id: str) -> User:
    user = db.get(User, customer_id)
    if not user or not user.is_active or user.role != "customer":
        raise PermissionError("Active customer required")
    return user


def create_title(message: str, limit: int = 50) -> str:
    text = " ".join(message.split())
    if not text:
        return "New conversation"
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def start_conversation(db: Session, customer_id: str, title: str | None = None):
    _validate_customer(db, customer_id)
    return conversations.create_conversation(db, customer_id, title or "New conversation")


def list_conversations(db: Session, customer_id: str):
    _validate_customer(db, customer_id)
    return conversations.list_conversations(db, customer_id)


def get_messages(db: Session, customer_id: str, conversation_id: str):
    _validate_customer(db, customer_id)
    conversation = conversations.get_conversation(db, conversation_id, customer_id)
    if conversation is None:
        raise LookupError("Conversation not found")
    return conversations.list_messages(db, conversation_id)


def summarize_conversation(db: Session, conversation_id: str, customer_id: str) -> str:
    """Create a summary for a conversation belonging to the customer."""
    if not conversation_id or not conversations.get_conversation(db, conversation_id, customer_id):
        raise ValueError("Conversation not found for this customer")
    messages = conversations.list_messages(db, conversation_id)
    if not messages:
        raise ValueError("Cannot create a ticket for an empty conversation")
    return " | ".join(
        f"{message.sender.capitalize()}: {' '.join(message.content.split())}"
        for message in messages
    )
