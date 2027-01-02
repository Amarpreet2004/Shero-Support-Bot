from sqlalchemy import delete, literal_column, select
from sqlalchemy.orm import Session
from shero_backend.models.conversation import Conversation, Message

def create_conversation(db: Session, customer_id: str, title: str | None = None) -> Conversation:
    conversation = Conversation(customer_id=customer_id, title=title)
    db.add(conversation)
    db.flush()
    return conversation

def get_conversation(db: Session, conversation_id: str, customer_id: str) -> Conversation | None:
    return db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.customer_id == customer_id))


def get_any_conversation(db: Session, conversation_id: str) -> Conversation | None:
    """Find a conversation for an authorized administrator."""
    return db.get(Conversation, conversation_id)

def list_conversations(db: Session, customer_id: str) -> list[Conversation]:
    tie_breaker = literal_column("conversations.rowid") if db.get_bind().dialect.name == "sqlite" else Conversation.id
    return list(db.scalars(select(Conversation).where(Conversation.customer_id == customer_id).order_by(Conversation.created_at.desc(), tie_breaker.desc())))

def add_message(db: Session, conversation_id: str, sender: str, content: str, **metadata) -> Message:
    message = Message(conversation_id=conversation_id, sender=sender, content=content, **metadata)
    db.add(message)
    db.flush()
    return message

def list_messages(db: Session, conversation_id: str) -> list[Message]:
    tie_breaker = literal_column("messages.rowid") if db.get_bind().dialect.name == "sqlite" else Message.id
    return list(db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at, tie_breaker)))


def delete_conversation(db: Session, conversation_id: str, customer_id: str) -> bool:
    conversation = get_conversation(db, conversation_id, customer_id)
    if conversation is None:
        return False
    db.execute(delete(Message).where(Message.conversation_id == conversation_id))
    db.delete(conversation)
    db.flush()
    return True
