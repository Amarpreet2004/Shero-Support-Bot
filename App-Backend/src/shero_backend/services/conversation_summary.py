"""Create a simple summary from a customer's conversation."""
from shero_backend.repositories.conversations import get_conversation, list_messages


def summarize_conversation(db, conversation_id: str, customer_id: str) -> str:
    if not conversation_id or not get_conversation(db, conversation_id, customer_id):
        raise ValueError("Conversation not found for this customer")
    messages = list_messages(db, conversation_id)
    if not messages:
        raise ValueError("Cannot create a ticket for an empty conversation")
    return " | ".join(
        f"{message.sender.capitalize()}: {' '.join(message.content.split())}"
        for message in messages
    )
