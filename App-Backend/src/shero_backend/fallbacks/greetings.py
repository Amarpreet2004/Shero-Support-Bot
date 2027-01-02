"""Short replies for greetings when a language model is unavailable."""

import random

GREETING_RESPONSES: set[str] = {
    "Hello! How can I help you today?",
    "Hi! What can I help you with?",
    "Hey there! How may I assist you?",
    "Welcome! Tell me what you need help with.",
    "Hi! I'm here to help with orders and support.",
}


def greeting_reply() -> str:
    """Choose one of the five prepared replies without calling a model."""
    return random.choice(sorted(GREETING_RESPONSES))
