"""Apply a small retry budget before using the Groq fallback."""

import os
import time

import httpx
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from shero_backend.config.settings import GOOGLE_API_KEY, SUPPORT_LLM_MODEL

TIMEOUT = 12
MAX_ATTEMPTS = 2
RETRY_DELAY = 0.25


def is_temporary(error):
    """Recognize timeouts, connection failures, rate limits and server errors."""
    cause = error
    while cause is not None:
        if isinstance(cause, (TimeoutError, ConnectionError, httpx.TimeoutException, httpx.NetworkError)):
            return True
        status = getattr(cause, "status_code", None) or getattr(cause, "code", None)
        if isinstance(status, int) and (status in (408, 429) or 500 <= status <= 599):
            return True
        cause = cause.__cause__
    return False


def create_model(provider):
    """Build a provider client with its automatic retries disabled."""
    if provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=SUPPORT_LLM_MODEL, google_api_key=GOOGLE_API_KEY,
            timeout=TIMEOUT, max_retries=1,
        )
    return ChatGroq(
        model=os.environ["GROQ_MODEL"], api_key=os.environ["GROQ_API_KEY"],
        timeout=TIMEOUT, max_retries=0,
    )


class FallbackModel:
    """Provide the invoke and tool-binding methods used by the agents."""

    def __init__(self, tools=None, **tool_options):
        """Keep tool definitions so both providers receive the same tools."""
        self.tools = tools
        self.tool_options = tool_options

    def bind_tools(self, tools, **kwargs):
        """Return a new client configured for tool calls on both providers."""
        return FallbackModel(tools, **kwargs)

    def invoke(self, messages, **kwargs):
        """Retry temporary Gemini failures, then make one Groq attempt."""
        for attempt in range(MAX_ATTEMPTS):
            try:
                return self._invoke("gemini", messages, **kwargs)
            except Exception as error:
                if not is_temporary(error) or attempt == MAX_ATTEMPTS - 1:
                    break
                time.sleep(RETRY_DELAY)
        return self._invoke("groq", messages, **kwargs)

    def _invoke(self, provider, messages, **kwargs):
        """Create and invoke the selected provider with optional tools."""
        model = create_model(provider)
        if self.tools is not None:
            options = dict(self.tool_options)
            if provider == "groq":
                options.setdefault("parallel_tool_calls", True)
                options.setdefault("tool_choice", "auto")
            model = model.bind_tools(self.tools, **options)
        return model.invoke(messages, **kwargs)
