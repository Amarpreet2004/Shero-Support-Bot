"""Rank FAQ chunks using cosine similarity."""
import json
import math
from shero_backend.rag.ingestion.index_store import job_dir


def hybrid_search(query, root, active, df, top_k, embedder):
    data = json.loads((job_dir(root, active["id"]) / "index.json").read_text(encoding="utf-8"))
    query_vector = embedder([query], "RETRIEVAL_QUERY")[0]
    norm = math.sqrt(sum(x * x for x in query_vector))
    if not norm:
        return []
    scores = {}
    for chunk, vector in zip(data["chunks"], data["vectors"], strict=True):
        if len(vector) != len(query_vector):
            raise ValueError("Embedding dimensions do not match")
        magnitude = math.sqrt(sum(x * x for x in vector))
        if magnitude:
            score = sum(x * y for x, y in zip(query_vector, vector)) / (norm * magnitude)
            if score >= 0.7:
                scores[chunk["faq_id"]] = max(score, scores.get(chunk["faq_id"], -1))
    rows = {str(row["faq_id"]): row for row in df.to_dict("records")}
    return [rows[key] for key in sorted(scores, key=scores.get, reverse=True) if key in rows][:top_k]
