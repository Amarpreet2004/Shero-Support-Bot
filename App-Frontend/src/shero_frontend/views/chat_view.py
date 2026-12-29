from typing import Any

import streamlit as st

from shero_frontend.api_client import (
    create_ticket,
    get_conversation_messages,
    list_conversations,
    send_chat_message,
)
from shero_frontend.helpers import (
    record_correlation_id,
    render_api_error,
    render_header_title,
)


def _inject_chat_styles() -> None:
    st.html(
        """
        <style>
        .stChatMessage:has([data-testid="stChatMessageAvatarUser"]) {
            width: fit-content;
            max-width: 75%;
            margin-left: auto;
            padding: 0.75rem 1.25rem;
            box-sizing: border-box;
        }
        [data-testid="stChatMessageAvatarUser"],
        [data-testid="stChatMessageAvatarAssistant"] {
            display: none;
        }
        [data-testid="stChatMessageAvatarUser"] + [data-testid="stChatMessageContent"] * {
            text-align: right;
        }
        .st-key-escalate_chat_btn {
            margin-bottom: 0.25rem;
        }
        </style>
        """
    )


def _render_sources(sources: list[Any]) -> None:
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})", expanded=False):
        for source_id in sources:
            st.markdown(f"- `{source_id}`")


@st.dialog("Escalate to Support Ticket")
def _open_escalate_dialog(access_token: str, conversation_id: str) -> None:
    st.caption(f"Conversation: `{conversation_id}`")
    with st.form("escalate_ticket_form"):
        order_id = st.text_input("Order ID (optional)", placeholder="e.g. ORD-1001")
        submitted = st.form_submit_button("Create Ticket", type="primary", use_container_width=True)
    if not submitted:
        return
    response = create_ticket(
        access_token=access_token,
        conversation_id=conversation_id,
        order_id=order_id,
    )
    record_correlation_id(response)
    if not response.get("ok"):
        render_api_error(response, "Failed to create support ticket")
        return
    ticket_id = str(response.get("id", ""))
    st.session_state["selected_ticket_id"] = ticket_id
    st.session_state["active_view"] = "tickets"
    st.toast(f"Support ticket {ticket_id} created.", icon=":material/check_circle:")
    st.rerun()


def _render_empty_state(placeholder_text: str) -> str | None:
    st.markdown("<div style='height: 20vh;'></div>", unsafe_allow_html=True)
    _, center_col, _ = st.columns([1, 2.5, 1])
    with center_col:
        st.markdown(
            "<h2 style='text-align: center; margin-bottom: 1rem;'>How can we help you today?</h2>",
            unsafe_allow_html=True,
        )
        return st.chat_input(placeholder_text)


def _render_history(messages: list[dict[str, Any]]) -> None:
    _inject_chat_styles()
    for msg in messages:
        sender = str(msg.get("sender", "assistant"))
        role = "user"
        if sender == "assistant":
            role = "assistant"
        content = str(msg.get("content", ""))
        sources = msg.get("sources", [])
        with st.chat_message(role):
            st.markdown(content)
            if role == "assistant" and isinstance(sources, list):
                _render_sources(sources)


def _get_conversation_title(access_token: str, conversation_id: str) -> str:
    if not conversation_id:
        return "Shero Support Chat"
    response = list_conversations(access_token=access_token)
    if not response.get("ok"):
        return "Shero Support Chat"
    raw_items = response.get("data", [])
    if not isinstance(raw_items, list):
        return "Shero Support Chat"
    for item in raw_items:
        if str(item.get("id", "")) == conversation_id:
            title = str(item.get("title") or "").strip()
            if title:
                return title
    return "Shero Support Chat"


def render_chat_view() -> None:
    access_token = str(st.session_state.get("access_token", ""))
    conversation_id = str(st.session_state.get("active_conversation_id", ""))
    if conversation_id:
        title = _get_conversation_title(access_token, conversation_id)
        render_header_title(title)

    messages: list[dict[str, Any]] = []
    if conversation_id:
        response = get_conversation_messages(
            access_token=access_token,
            conversation_id=conversation_id,
        )
        record_correlation_id(response)
        if response.get("ok"):
            raw_messages = response.get("data", [])
            if isinstance(raw_messages, list):
                messages = raw_messages
        else:
            render_api_error(response, "Failed to load conversation messages")

    placeholder_text = "Ask about orders, returns, refunds, or FAQs..."
    prompt: str | None = None
    if not messages:
        prompt = _render_empty_state(placeholder_text)
    else:
        _render_history(messages)
        if conversation_id:
            with st.bottom:
                if st.button(
                    "Escalate to Support Ticket",
                    icon=":material/support_agent:",
                    key="escalate_chat_btn",
                ):
                    _open_escalate_dialog(access_token, conversation_id)
        prompt = st.chat_input(placeholder_text)

    if not prompt:
        return

    with st.spinner("Thinking..."):
        reply = send_chat_message(
            access_token=access_token,
            message=prompt,
            conversation_id=conversation_id or None,
        )
    record_correlation_id(reply)
    if not reply.get("ok"):
        render_api_error(reply, "Failed to send message")
        return

    new_conversation_id = str(reply.get("conversation_id", ""))
    if new_conversation_id and new_conversation_id != conversation_id:
        st.session_state["active_conversation_id"] = new_conversation_id
    st.rerun()
