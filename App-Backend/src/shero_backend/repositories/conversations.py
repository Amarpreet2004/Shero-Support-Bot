"""Database access for conversations and messages."""
from sqlalchemy import select
from shero_backend.models.conversation import Conversation, Message


def create_conversation(db, customer_id, title):
    conversation = Conversation(customer_id=customer_id, title=title)
    db.add(conversation)
    db.flush()
    return conversation


def get_conversation(db, conversation_id, customer_id):
    return db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.customer_id == customer_id))


def list_conversations(db, customer_id):
    return list(db.scalars(select(Conversation).where(Conversation.customer_id == customer_id).order_by(Conversation.created_at.desc())))


def list_messages(db, conversation_id):
    return list(db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at, Message.id)))


def add_message(db, conversation_id, sender, content, **kwargs):
    message = Message(conversation_id=conversation_id, sender=sender, content=content, **kwargs)
    db.add(message)
    db.flush()
    return message
