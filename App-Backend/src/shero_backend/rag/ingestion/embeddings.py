import os
from dotenv import load_dotenv
from google import genai
from shero_backend.config.paths import ENV_PATH

load_dotenv(ENV_PATH)

def embed_texts(texts, task_type="RETRIEVAL_DOCUMENT"):
    from google.genai import types
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY is required")
    client = genai.Client(api_key=key)
    result = client.models.embed_content(model="gemini-embedding-001", contents=texts,
        config=types.EmbedContentConfig(task_type=task_type))
    return [embedding.values for embedding in result.embeddings]

def generate_embeddings(chunks):
    return embed_texts([chunk["text"] for chunk in chunks])
