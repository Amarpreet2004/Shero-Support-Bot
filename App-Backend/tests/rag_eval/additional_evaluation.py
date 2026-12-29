"""Run the separate set of new single-turn FAQ queries."""

import json

from .evaluate import HERE
from .live_evaluation import report, run


def main():
    cases = json.loads((HERE / "additional_cases.json").read_text(encoding="utf-8"))
    rows = run(cases=cases)
    summary = report(rows).replace("# Live RAG evaluation", "# Additional FAQ query evaluation")
    summary = summary.replace("See live_results.json", "See additional_results.json")
    summary = summary.replace(
        "Labels come from the next assistant reply and may contain errors.",
        "These queries were written for evaluation and labeled from the FAQ corpus. "
        "They are separate from the recorded conversation queries and may overlap "
        "with the same FAQ topics."
    )
    (HERE / "additional_results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (HERE / "additional_report.md").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
