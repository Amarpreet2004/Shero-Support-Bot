"""Authenticated customer chat and conversation history routes."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from shero_backend.api.routes.auth import AuthContext, current_user, get_db
from shero_backend.services.chat_service import handle_message, handle_message_stream
from shero_backend.services.conversation_service import (
    delete_conversation,
    get_messages,
    list_conversations,
)
from shero_backend.services.intents import conversation_intent
from shero_backend.services.conversation_summary import generate_conversation_summary

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    stream: bool = True
    order_id: str | None = None


class MessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    stream: bool = True
    order_id: str | None = None


def _send_stream(db: Session, user_id: str, message: str, conversation_id: str | None = None,
                 order_id: str | None = None) -> StreamingResponse:
    def event_stream():
        try:
            for event in handle_message_stream(db, user_id, message, conversation_id, order_id=order_id):
                if event.get("event") == "completed":
                    db.commit()
                yield json.dumps(event) + "\n"
        except LookupError:
            db.rollback()
            yield json.dumps({"event": "failed", "error_code": "NOT_FOUND", "error": "Conversation not found"}) + "\n"
        except ValueError as exc:
            db.rollback()
            yield json.dumps({"event": "failed", "error_code": "VALIDATION_ERROR", "error": str(exc)}) + "\n"
        except Exception:
            db.rollback()
            yield json.dumps({"event": "failed", "error_code": "INTERNAL_ERROR", "error": "Failed to process message"}) + "\n"

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")


def _send(db: Session, user_id: str, message: str, conversation_id: str | None = None,
          order_id: str | None = None) -> dict:
    """Save one customer message and its answer in a transaction."""
    try:
        result = handle_message(db, user_id, message, conversation_id, order_id=order_id)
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
    thinking = {}
    if getattr(message, "thinking_json", None):
        try:
            parsed = json.loads(message.thinking_json)
            if isinstance(parsed, dict):
                thinking = parsed
        except ValueError:
            thinking = {}
    return {"id": message.id, "sender": message.sender, "content": message.content,
            "intent": message.intent, "source_type": message.source_type,
            "sources": sources, "steps": thinking.get("steps", []),
            "seconds": thinking.get("seconds", 0), "mode": thinking.get("mode"), "fallback": thinking.get("fallback"),
            "ticket_confirmation": thinking.get("ticket_confirmation", False),
            "suggested_order_id": thinking.get("suggested_order_id"),
            "created_at": message.created_at}


@router.post("/chat")
def chat(request: ChatRequest, auth: Annotated[AuthContext, Depends(current_user)],
         db: Annotated[Session, Depends(get_db)]):
    """Start or continue a conversation and return the RAG answer."""
    if request.stream:
        return _send_stream(db, auth.user.id, request.message, request.conversation_id, request.order_id)
    return _send(db, auth.user.id, request.message, request.conversation_id, request.order_id)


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


@router.get("/conversations/{conversation_id}/intent")
def get_conversation_intent(conversation_id: str, auth: Annotated[AuthContext, Depends(current_user)],
                            db: Annotated[Session, Depends(get_db)]) -> dict:
    """Calculate the primary intent from the owned conversation's messages."""
    try:
        messages = get_messages(db, auth.user.id, conversation_id)
    except LookupError:
        raise HTTPException(404, "Conversation not found") from None
    return {"conversation_id": conversation_id, "intent": conversation_intent(messages)}


@router.get("/conversations/{conversation_id}/summary")
def conversation_summary(conversation_id: str, auth: Annotated[AuthContext, Depends(current_user)],
                         db: Annotated[Session, Depends(get_db)], download: bool = False):
    """Preview or download a masked summary of an owned conversation."""
    try:
        get_messages(db, auth.user.id, conversation_id)
        summary = generate_conversation_summary(db, conversation_id, auth.user.id)
    except LookupError:
        raise HTTPException(404, "Conversation not found") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if download:
        return PlainTextResponse(summary, headers={"Content-Disposition": "attachment; filename=conversation-summary.txt"})
    return {"conversation_id": conversation_id, "summary": summary}


@router.post("/conversations/{conversation_id}/messages")
def send_conversation_message(conversation_id: str, request: MessageRequest,
                              auth: Annotated[AuthContext, Depends(current_user)],
                              db: Annotated[Session, Depends(get_db)]):
    """Send a message to an owned conversation and save the RAG answer."""
    if request.stream:
        return _send_stream(db, auth.user.id, request.message, conversation_id, request.order_id)
    return _send(db, auth.user.id, request.message, conversation_id, request.order_id)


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
