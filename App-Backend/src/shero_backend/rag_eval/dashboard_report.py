"""Create a dashboard summary from saved evaluation results."""

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results" / "live"


def mean(values):
    return round(sum(values) / len(values), 4) if values else None


def summarize(rows, source):
    routes = Counter(row.get("route") or "unknown" for row in rows)
    total = len(rows)
    judged = [row["scores"] for row in rows if row.get("scores")]
    retrieval = {}
    for method in ("keyword", "semantic", "hybrid"):
        results = [row["retrieval"][method] for row in rows
                   if method in row.get("retrieval", {})]
        retrieval[method] = {
            "successful_queries": len(results),
            **{f"{metric}_at_{k}": mean([r["metrics"].get(str(k), r["metrics"].get(k))[metric] for r in results])
               for k, metric in ((1, "recall"), (3, "recall"), (5, "recall"),
                                 (5, "precision"), (5, "mrr"), (5, "ndcg"))},
            "mean_seconds": mean([r["seconds"] for r in results]),
        }
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "sample_count": total,
        "retrieval": retrieval,
        "answer_quality": {
            "judged_count": len(judged),
            **{key: mean([s[key] for s in judged if key in s])
               for key in ("correctness", "faithfulness", "relevance")},
            "mean_answer_seconds": mean([r["answer_seconds"] for r in rows if "answer_seconds" in r]),
        },
        "intent_distribution": None,
        "route_distribution": dict(routes),
        "resolution_rate": None,
        "fallback_rate": None,
        "escalation_count": None,
        "unresolved_requests": None,
        "observed_counts": {
            "without_faq_sources": sum(not r.get("sources") for r in rows),
            "ticket_draft_routes": routes.get("create_ticket", 0),
            "queries_with_errors": sum(bool(r.get("errors")) for r in rows),
        },
        "metric_notes": {
            "rates": "Quality scores range from 0 to 1. Latency is in seconds.",
            "intent_distribution": "Intent labels are not recorded in these results.",
            "resolution_rate": "Confirmed customer resolution is not recorded.",
            "fallback_rate": "Fallback events are not recorded. Missing FAQ sources alone do not establish fallback.",
            "escalation_count": "Completed ticket escalations are not recorded. Ticket draft routes are shown separately.",
            "unresolved_requests": "Customer outcomes are not recorded.",
            "scope": "Saved evaluation queries only. These counts do not represent customer traffic.",
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=RESULTS / "expanded_results.json")
    parser.add_argument("--output", type=Path, default=RESULTS / "dashboard_report.json")
    args = parser.parse_args()
    rows = json.loads(args.input.read_text(encoding="utf-8"))
    args.output.write_text(json.dumps(summarize(rows, args.input.name), indent=2) + "\n", encoding="utf-8")
    print(args.output)
