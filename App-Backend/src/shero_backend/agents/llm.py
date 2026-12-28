"""LLM text helper utilities."""

from langchain_google_genai import ChatGoogleGenerativeAI

from shero_backend.agents.prompts import REDACTION_PROMPT, REPLY_PROMPT
from shero_backend.config.settings import GOOGLE_API_KEY, SUPPORT_LLM_MODEL


def extract_text(ai_msg):
    content = ai_msg.content
    if isinstance(content, str):
        return content
    return "".join(
        part.get("text", "") if isinstance(part, dict) else str(part)
        for part in content
    )


def redact_message(message):
    """Redact customer text before adding it to graph state."""
    try:
        ai_msg = ChatGoogleGenerativeAI(model=SUPPORT_LLM_MODEL, google_api_key=GOOGLE_API_KEY).invoke(
            [
                {"role": "system", "content": REDACTION_PROMPT},
                {"role": "user", "content": message},
            ]
        )
    except Exception as exc:
        raise ValueError("Failed to redact message.") from exc

    text = extract_text(ai_msg).strip()
    if not text:
        raise ValueError("The model returned no redacted text.")
    return text


def format_with_llm(context, messages, fallback=None):
    """Phrase a reply from retrieved tool context using the LLM, falling back to fallback or context."""
    try:
        ai_msg = ChatGoogleGenerativeAI(model=SUPPORT_LLM_MODEL, google_api_key=GOOGLE_API_KEY).invoke(
            [
                {"role": "system", "content": REPLY_PROMPT},
                *messages[-4:],
                {"role": "user", "content": f"Tool result (use ONLY these facts):\n{context}"},
            ]
        )
        text = extract_text(ai_msg).strip()
        return text or (fallback if fallback is not None else context)
    except Exception:
        return fallback if fallback is not None else context
