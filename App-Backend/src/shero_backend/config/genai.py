"""Shared Gemini LLM client."""

import time

import httpx
from langchain_google_genai import ChatGoogleGenerativeAI

from shero_backend.config.settings import GOOGLE_API_KEY, SUPPORT_LLM_MODEL


class ModelUnavailable(RuntimeError):
    """Signal that the chat service should use its model-free path."""


def _temporary(error: Exception) -> bool:
    """Recognize timeouts, network errors, and retryable HTTP statuses."""
    while error is not None:
        if isinstance(error, (TimeoutError, ConnectionError, httpx.TimeoutException, httpx.NetworkError)):
            return True
        response = getattr(error, "response", None)
        status = (getattr(error, "status_code", None) or getattr(error, "code", None)
                  or getattr(response, "status_code", None))
        if callable(status):
            status = status()
        if isinstance(status, int) and (status in (408, 429) or 500 <= status <= 599):
            return True
        if type(error).__name__ in {"DeadlineExceeded", "ResourceExhausted", "ServiceUnavailable"}:
            return True
        error = error.__cause__
    return False


class RetryingModel:
    """Use Gemini with two retries for temporary failures."""

    def __init__(self, tools=None):
        """Keep optional tool definitions for each new model request."""
        self.tools = tools

    def bind_tools(self, tools):
        """Return a client that sends the same tools on every attempt."""
        return RetryingModel(tools)

    def invoke(self, messages):
        """Give transient failures three total attempts, then signal fallback."""
        for attempt in range(3):
            try:
                model = ChatGoogleGenerativeAI(
                    model=SUPPORT_LLM_MODEL, google_api_key=GOOGLE_API_KEY,
                    timeout=12, max_retries=0,
                )
                if self.tools is not None:
                    model = model.bind_tools(self.tools)
                return model.invoke(messages)
            except Exception as error:
                if not _temporary(error) or attempt == 2:
                    raise ModelUnavailable("Gemini is unavailable") from error
                time.sleep(0.25)


def get_llm():
    """Return the retrying Gemini client used by all support agents."""
    return RetryingModel()
