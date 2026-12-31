"""Evaluate the expanded FAQ corpus in a separate temporary Chroma index."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from shero_backend.config.settings import FAQ_CSV_PATH
from shero_backend.rag.ingestion.faq_pipeline import ingest_faq

from .evaluate import HERE, load_faqs
from .live_evaluation import report, run


def load_expanded_cases():
    expansion = json.loads((HERE / "evaluation_golden_dataset" / "faq_expansion.json").read_text(encoding="utf-8"))
    ids = {doc["faq_id"] for doc in load_faqs()}
    cases = []
    for entry in expansion:
        source, variant = entry["source_id"], entry["faq_id"]
        if source not in ids or variant not in ids:
            raise ValueError("Expansion refers to a missing FAQ")
        # Both entries share the same approved source answer.
        cases.append({"query": entry["query"], "relevant": [source, variant]})
    return cases


def main():
    cases = load_expanded_cases()
    with TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        index_dir = Path(temporary) / "chroma"
        csv_content = FAQ_CSV_PATH.read_text(encoding="utf-8-sig")
        print("Building a separate evaluation index...", flush=True)
        ingest_faq(csv_content, index_dir=index_dir)
        rows = run(cases=cases, index_dir=index_dir)

    from .dashboard_report import summarize
    from .runner import save_dashboard_report
    save_dashboard_report(summarize(rows, "evaluation_golden_dataset/faq_expansion.json"), "expanded")
    for row, case in zip(rows, cases):
        row["expected_faq_ids"] = case["relevant"]
    summary = report(rows).replace("# Live RAG evaluation", "# Expanded FAQ evaluation")
    summary = summary.replace("the activated project index", "a separate evaluation index")
    summary = summary.replace("See live_results.json", "See expanded_results.json")
    summary += (
        "\n## Dataset notes\n\n"
        f"The corpus contains {len(load_faqs())} FAQs. The new entries are "
        "derived from existing policies and retain their source answers. "
        "Each query accepts both its original FAQ and its derived variant. "
        "These are synthetic development queries, not independent customer traffic. "
        "Overlapping policies may require additional relevance labels.\n"
    )
    unrouted = [row for row in rows if not row.get("generated")]
    summary += (
        f"\nFAQ-routed responses with sources: {len(rows) - len(unrouted)}/{len(rows)}. "
        "Responses without FAQ sources are excluded from the judge scores.\n"
    )
    for row in unrouted:
        summary += f"- {row['query']} (route {row.get('route', 'unavailable')})\n"
    (HERE / "results" / "live" / "expanded_results.json").write_text(
        json.dumps(rows, indent=2), encoding="utf-8"
    )
    (HERE / "results" / "live" / "expanded_report.md").write_text(
        summary, encoding="utf-8"
    )
    print(summary)


if __name__ == "__main__":
    main()
