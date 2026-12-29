"""Customer chat orchestration with caller-controlled transactions."""
import json
from typing import Callable
from sqlalchemy.orm import Session
from shero_backend.repositories import conversations
from shero_backend.services.conversation_service import _validate_customer, create_title, get_messages, start_conversation
from shero_backend.services.faq_service import answer_faq


def get_history(db: Session, customer_id: str, conversation_id: str):
    return get_messages(db, customer_id, conversation_id)


def handle_message(db: Session, customer_id: str, message: str, conversation_id: str | None = None,
                   *, responder: Callable | None = None):
    """Save a customer message and response; caller commits or rolls back."""
    _validate_customer(db, customer_id)
    message = message.strip()
    if not message:
        raise ValueError("Message must not be empty")
    conversation, history = None, []
    if conversation_id:
        conversation = conversations.get_conversation(db, conversation_id, customer_id)
        if conversation is None:
            raise LookupError("Conversation not found")
        history = conversations.list_messages(db, conversation.id)
    # Generate before writing, so responder errors do not create partial chats.
    result = responder(message, history) if responder else answer_faq(message)
    if not isinstance(result, dict) or not isinstance(result.get("answer"), str) or not result["answer"].strip():
        raise ValueError("Responder must return a nonempty answer")
    sources = result.get("sources", [])
    if not isinstance(sources, list) or not all(isinstance(source, str) for source in sources):
        raise ValueError("Responder sources must be a list of IDs")
    if conversation is None:
        conversation = start_conversation(db, customer_id)
    if not any(item.sender == "customer" for item in history) and (not conversation.title or conversation.title == "New conversation"):
        conversation.title = create_title(message)
    conversations.add_message(db, conversation.id, "customer", message)
    conversations.add_message(db, conversation.id, "assistant", result["answer"],
                              source_type="faq" if sources else None,
                              source_reference=json.dumps(sources) if sources else None)
    return {"conversation_id": conversation.id, "answer": result["answer"], "sources": sources}
