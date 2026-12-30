"""Shared model client with Gemini and Groq fallback."""

from shero_backend.config.model_fallback import FallbackModel


def get_llm():
    """Return the shared retry and fallback interface."""
    return FallbackModel()
