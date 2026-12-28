from google import genai

from shero_backend.config.env_loader import get_google_api_key


client = genai.Client(
    api_key=get_google_api_key()
)


def generate_embeddings(chunks):
    embeddings = []

    for chunk in chunks:
        result = client.models.embed_content(
            model="gemini-embedding-001",
            contents=chunk["text"]
        )

        embeddings.append(result.embeddings[0].values)

    return embeddings