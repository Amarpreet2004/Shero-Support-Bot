"""Standalone, offline TF-IDF reference evaluation for the FAQ corpus."""

import csv
import json
import math
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAQ_PATH = HERE.parents[2] / "data" / "knowledge_base" / "faq.csv"


def load_faqs(path=FAQ_PATH):
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    ids = [row["faq_id"] for row in rows]
    if not rows or len(ids) != len(set(ids)):
        raise ValueError("FAQ corpus must be nonempty with unique IDs")
    if any(not row["question"].strip() or not row["answer"].strip() for row in rows):
        raise ValueError("FAQ questions and answers must be nonempty")
    return rows


def tokenize(text):
    return Counter(re.findall(r"(?u)\b\w\w+\b", text.lower()))


class TfidfBaseline:
    """Rank FAQ questions with smoothed IDF and L2-normalized cosine similarity."""

    def __init__(self, documents):
        self.documents = documents
        counts = [tokenize(doc["question"]) for doc in documents]
        frequencies = Counter(token for count in counts for token in count)
        self.idf = {token: math.log((1 + len(counts)) / (1 + n)) + 1
                    for token, n in frequencies.items()}
        self.vectors = [self.vector(count) for count in counts]

    def vector(self, count):
        weights = {token: n * self.idf[token] for token, n in count.items()
                   if token in self.idf}
        norm = math.sqrt(sum(weight ** 2 for weight in weights.values()))
        return {token: weight / norm for token, weight in weights.items()} if norm else {}

    def search(self, query, k=5):
        if k < 1:
            return []
        vector = self.vector(tokenize(query))
        scored = []
        for doc, document_vector in zip(self.documents, self.vectors):
            score = sum(weight * document_vector.get(token, 0)
                        for token, weight in vector.items())
            if score > 0:
                scored.append((doc["faq_id"], score))
        return [doc_id for doc_id, _ in sorted(scored, key=lambda item: -item[1])[:k]]


def metrics(ranked, relevant, k):
    if k < 1 or not relevant:
        raise ValueError("Positive k and nonempty relevance labels required")
    top = list(dict.fromkeys(ranked))[:k]
    hits = [int(doc in relevant) for doc in top]
    dcg = sum(hit / math.log2(i + 2) for i, hit in enumerate(hits))
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
    return {
        "recall": sum(hits) / len(relevant),
        "precision": sum(hits) / k,
        "mrr": next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0.0),
        "ndcg": dcg / ideal,
    }


def evaluate(cases, documents, ks=(1, 3, 5)):
    if not cases or not ks or min(ks) < 1:
        raise ValueError("Cases and positive cutoffs are required")
    retriever = TfidfBaseline(documents)
    ids = {doc["faq_id"] for doc in documents}
    rows = []
    for case in cases:
        relevant = set(case["relevant"])
        if not relevant or not relevant <= ids:
            raise ValueError(f"Invalid relevance labels for {case['query']}")
        ranked = retriever.search(case["query"], max(ks))
        rows.append({"query": case["query"], "relevant": relevant, "ranked": ranked,
                     "metrics": {k: metrics(ranked, relevant, k) for k in ks}})
    averages = {k: {name: sum(row["metrics"][k][name] for row in rows) / len(rows)
                    for name in ("recall", "precision", "mrr", "ndcg")} for k in ks}
    return {"rows": rows, "averages": averages, "corpus_size": len(documents)}


def render_report(result):
    lines = ["# FAQ retrieval evaluation", "",
             "Method: standalone question-only TF-IDF cosine baseline.",
             f"Corpus: {result['corpus_size']} FAQs. Queries: {len(result['rows'])}.",
             "", "## Aggregate metrics", "",
             "| k | Recall@k | Precision@k | MRR@k | nDCG@k |",
             "|---:|---:|---:|---:|---:|"]
    for k, m in result["averages"].items():
        lines.append(f"| {k} | {m['recall']:.3f} | {m['precision']:.3f} | "
                     f"{m['mrr']:.3f} | {m['ndcg']:.3f} |")
    lines += ["", "## Query results", "",
              "| Query | Expected | Retrieved (top 5) | First relevant rank |",
              "|---|---|---|---:|"]
    for row in result["rows"]:
        rank = next((i for i, doc in enumerate(row["ranked"], 1)
                     if doc in row["relevant"]), "Miss")
        query = row["query"].replace("|", "\\|")
        lines.append(f"| {query} | {', '.join(sorted(row['relevant']))} | "
                     f"{', '.join(row['ranked']) or 'None'} | {rank} |")
    lines += ["", "## Scope", "",
              "Hand-labeled development queries measure lexical ranking only. "
              "This baseline does not measure the project semantic retriever or generated answers. "
              "See ../live/expanded_report.md for the current live evaluation. "
              "Each query has one original FAQ label. A derived FAQ with the same answer "
              "can count as a miss, so these scores may understate relevant retrieval. "
              "Single-label precision@k is capped at 1/k. No abstention threshold is evaluated.", ""]
    return "\n".join(lines)


def load_cases():
    return json.loads((HERE / "evaluation_golden_dataset" / "cases.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    report = render_report(evaluate(load_cases(), load_faqs()))
    (HERE / "results" / "offline" / "report.md").write_text(report, encoding="utf-8")
    print(report.split("## Query results")[0])
    from shero_backend.rag_eval.runner import run_evaluation
    print(run_evaluation("offline"))
