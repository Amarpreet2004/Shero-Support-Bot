"""Evaluate FAQ retrieval and answers using recorded conversation messages."""

import csv
import json
import re
from collections import defaultdict

from .evaluate import FAQ_PATH, HERE, load_faqs
from .live_evaluation import report, run

MESSAGES_PATH = FAQ_PATH.parent / "messages.csv"


def normalize(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def load_recorded_cases():
    """Pair customer messages with the next FAQ-labelled assistant reply."""
    faqs = {doc["faq_id"]: doc for doc in load_faqs()}
    conversations = defaultdict(list)
    with MESSAGES_PATH.open(encoding="utf-8-sig", newline="") as file:
        messages = list(csv.DictReader(file))
    for message in messages:
        conversations[message["conversation_id"]].append(message)

    cases = []
    skipped = 0
    exact_matches = 0
    for conversation in conversations.values():
        conversation.sort(key=lambda message: message["created_at"])
        for i, message in enumerate(conversation):
            if message["sender"] != "customer":
                continue
            reply = conversation[i + 1] if i + 1 < len(conversation) else {}
            if reply.get("sender") != "assistant" or reply.get("source_type") != "faq":
                skipped += 1
                continue
            try:
                labels = json.loads(reply["source_reference"])
            except (ValueError, KeyError):
                skipped += 1
                continue
            if not isinstance(labels, list) or not labels or not all(
                isinstance(label, str) and label in faqs for label in labels
            ):
                skipped += 1
                continue
            query = message["content"]
            if not query.strip():
                skipped += 1
                continue
            cases.append({"query": query, "relevant": labels, "message_id": message["id"]})
            if any(normalize(query) == normalize(faqs[label]["question"]) for label in labels):
                exact_matches += 1
    details = {"conversations": len(conversations), "messages": len(messages),
               "customer_messages": sum(m["sender"] == "customer" for m in messages),
               "labeled_cases": len(cases), "skipped": skipped,
               "exact_faq_question_matches": exact_matches}
    return cases, details


def main():
    cases, details = load_recorded_cases()
    if not cases:
        raise SystemExit("No FAQ-labelled customer messages found.")
    print("Knowledge-base coverage:", details, flush=True)
    rows = run(cases=cases)
    for row, case in zip(rows, cases):
        row["message_id"] = case["message_id"]
        row["expected_faq_ids"] = case["relevant"]

    summary = report(rows).replace("# Live RAG evaluation", "# Knowledge-base RAG evaluation")
    summary = summary.replace("See live_results.json", "See knowledge_base_results.json")
    summary = summary.replace("The development set has one relevant FAQ per query. ",
                              "Labels come from the next assistant reply and may contain errors. ")
    coverage = (
        "## Dataset and coverage\n\n"
        f"- Conversations in messages.csv: {details['conversations']}\n"
        f"- Messages: {details['messages']}\n"
        f"- Customer messages: {details['customer_messages']}\n"
        f"- FAQ-labelled pairs evaluated: {details['labeled_cases']}\n"
        f"- Customer messages skipped: {details['skipped']}\n"
        f"- Exact normalized FAQ-question matches: {details['exact_faq_question_matches']}\n\n"
        "Queries are copied from the knowledge base. Labels come from the following "
        "assistant message's FAQ references. These are existing example conversations, "
        "and may overlap with FAQ wording. This is an in-corpus check, not an "
        "independent held-out test. Each query is evaluated without conversation history. "
        "Order, ticket and other non-FAQ replies are excluded.\n\n"
    )
    summary = summary.replace("## Retrieval\n", coverage + "## Retrieval\n")
    summary += "\n## Semantic top-rank disagreements\n\n"
    for row in rows:
        ids = row["retrieval"].get("semantic", {}).get("ids", [])
        if not ids or ids[0] not in row["expected_faq_ids"]:
            summary += (f"- {row['query']} Expected {', '.join(row['expected_faq_ids'])}, "
                        f"first result {ids[0] if ids else 'none'}.\n")
    summary += ("\nA different FAQ can still provide a valid answer. Review overlapping "
                "policies and labels before treating every disagreement as an error.\n")
    (HERE / "knowledge_base_results.json").write_text(
        json.dumps({"coverage": details, "rows": rows}, indent=2), encoding="utf-8"
    )
    (HERE / "knowledge_base_report.md").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
