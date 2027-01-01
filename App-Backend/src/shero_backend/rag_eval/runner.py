"""Run an evaluation and persist a uniquely named dashboard report."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from shero_backend.config.settings import DATA_DIR, FAQ_CSV_PATH
from .dashboard_report import summarize
from .evaluate import evaluate, load_cases, load_faqs

REPORTS_DIR = DATA_DIR / "evaluation_reports"


def save_dashboard_report(report, kind):
    report["evaluation_type"] = kind
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    path = REPORTS_DIR / f"dashboard_report_{timestamp}.json"
    with path.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
        file.write("\n")
    return path


def run_evaluation(kind="offline"):
    if kind == "offline":
        result = evaluate(load_cases(), load_faqs())
        rows = [{"retrieval": {"keyword": {"metrics": row["metrics"], "seconds": 0}},
                 "sources": [], "errors": []} for row in result["rows"]]
        report = summarize(rows, "evaluation_golden_dataset/cases.json")
        report["metric_notes"]["scope"] = "Standalone TF-IDF baseline, not the production keyword retriever or generated answers."
        report["retrieval"]["keyword"]["mean_seconds"] = None
    elif kind in {"live", "expanded"}:
        from .live_evaluation import run
        if kind == "expanded":
            from .expanded_evaluation import load_expanded_cases
            from shero_backend.rag.ingestion.faq_pipeline import ingest_faq
            with TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
                index = Path(temporary) / "chroma"
                ingest_faq(FAQ_CSV_PATH.read_text(encoding="utf-8-sig"), index_dir=index)
                rows = run(cases=load_expanded_cases(), index_dir=index)
            source = "evaluation_golden_dataset/faq_expansion.json"
        else:
            rows = run()
            source = "evaluation_golden_dataset/cases.json"
        report = summarize(rows, source)
    else:
        raise ValueError("Unknown evaluation type")
    return save_dashboard_report(report, kind)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=("offline", "live", "expanded"), default="offline")
    args = parser.parse_args()
    print(run_evaluation(args.kind).name, flush=True)
