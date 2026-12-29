"""Authenticated customer chat and conversation history routes."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from shero_backend.api.routes.auth import AuthContext, current_user, get_db
from shero_backend.services.chat_service import handle_message
from shero_backend.services.conversation_service import (
    delete_conversation,
    get_messages,
    list_conversations,
)

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None


class MessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


def _send(db: Session, user_id: str, message: str, conversation_id: str | None = None) -> dict:
    """Save one customer message and its answer in a transaction."""
    try:
        result = handle_message(db, user_id, message, conversation_id)
    except LookupError:
        raise HTTPException(404, "Conversation not found") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    return result


def _message_response(message) -> dict:
    """Expose a message and all stored FAQ source IDs."""
    reference = message.source_reference
    if reference:
        try:
            sources = json.loads(reference)
            if not isinstance(sources, list):
                sources = [reference]
        except ValueError:
            sources = [reference]
    else:
        sources = []
    return {"id": message.id, "sender": message.sender, "content": message.content,
            "intent": message.intent, "source_type": message.source_type,
            "sources": sources, "created_at": message.created_at}


@router.post("/chat")
def chat(request: ChatRequest, auth: Annotated[AuthContext, Depends(current_user)],
         db: Annotated[Session, Depends(get_db)]) -> dict:
    """Start or continue a conversation and return the RAG answer."""
    return _send(db, auth.user.id, request.message, request.conversation_id)


@router.get("/conversations")
def conversations(auth: Annotated[AuthContext, Depends(current_user)],
                  db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    """List conversations owned by the signed-in user."""
    return [{"id": item.id, "title": item.title, "created_at": item.created_at}
            for item in list_conversations(db, auth.user.id)]


@router.get("/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: str, auth: Annotated[AuthContext, Depends(current_user)],
                          db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    """Return the signed-in user's conversation history."""
    try:
        messages = get_messages(db, auth.user.id, conversation_id)
    except LookupError:
        raise HTTPException(404, "Conversation not found") from None
    return [_message_response(message) for message in messages]


@router.post("/conversations/{conversation_id}/messages")
def send_conversation_message(conversation_id: str, request: MessageRequest,
                              auth: Annotated[AuthContext, Depends(current_user)],
                              db: Annotated[Session, Depends(get_db)]) -> dict:
    """Send a message to an owned conversation and save the RAG answer."""
    return _send(db, auth.user.id, request.message, conversation_id)


@router.delete("/conversations/{conversation_id}")
def remove_conversation(conversation_id: str,
                        auth: Annotated[AuthContext, Depends(current_user)],
                        db: Annotated[Session, Depends(get_db)]) -> dict:
    """Delete an owned conversation and its messages."""
    try:
        delete_conversation(db, auth.user.id, conversation_id)
    except LookupError:
        raise HTTPException(404, "Conversation not found") from None
    db.commit()
    return {"deleted": True, "conversation_id": conversation_id}
