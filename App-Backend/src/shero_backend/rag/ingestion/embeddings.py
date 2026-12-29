from google import genai
from google.genai import types

from shero_backend.config.settings import GOOGLE_API_KEY, EMBEDDING_MODEL


def embed_texts(texts, task_type="RETRIEVAL_DOCUMENT"):
    if not GOOGLE_API_KEY:
        raise ValueError("GOOGLE_API_KEY is missing")

    client = genai.Client(api_key=GOOGLE_API_KEY)

    result = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type)
    )

    return [embedding.values for embedding in result.embeddings]


def generate_embeddings(chunks):
    return embed_texts([chunk["text"] for chunk in chunks])