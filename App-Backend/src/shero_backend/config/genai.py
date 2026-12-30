"""Shared Gemini LLM client."""

from langchain_google_genai import ChatGoogleGenerativeAI

from shero_backend.config.settings import GOOGLE_API_KEY, SUPPORT_LLM_MODEL


def get_llm():
    """Return the Gemini client used by the support agents."""
    return ChatGoogleGenerativeAI(
        model=SUPPORT_LLM_MODEL,
        google_api_key=GOOGLE_API_KEY,
    )
