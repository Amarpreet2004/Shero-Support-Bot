import streamlit as st


def inject_chat_styles() -> None:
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
