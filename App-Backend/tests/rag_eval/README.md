# Offline FAQ retrieval evaluation

Run from the repository root with Python 3.11 or newer.

~~~powershell
python App-Backend/tests/rag_eval/evaluate.py
python -m unittest discover -s App-Backend/tests -p test_evaluation.py -v
~~~

The runner writes [the offline report](results/offline/report.md). The tests check labels, metric math,
empty queries, exact matching and an initial Recall@3 regression floor of 0.70.
The baseline labels use original FAQ IDs. An equivalent derived FAQ can count
as a miss in this report.

## Method

This standalone baseline ranks FAQ questions with smoothed TF-IDF and cosine
similarity. The 26 manually labeled paraphrases reference IDs in
`App-Backend/data/knowledge_base/faq.csv`. The reference retriever lives entirely
in the test folder for comparison with the project retrievers.
It requires no API keys or third-party packages.

- Recall@k measures the fraction of labeled relevant FAQs retrieved.
- Precision@k measures relevant results divided by k, including empty slots.
- MRR@k averages the reciprocal rank of the first relevant result.
- nDCG@k discounts lower-ranked relevant results and normalizes by ideal ranking.

Each query has one label, so precision@k cannot exceed 1/k. The hand-labeled
development set and regression floor are preliminary. Review and expand the
labels before using scores for release decisions.

## Limitations

The offline scores characterize the reference lexical retriever. See the live
evaluation below for project retrieval and generated-answer scores.

## Live evaluation

Run from the repository root after installing project dependencies and setting
`GOOGLE_API_KEY` in the root `.env`.

~~~powershell
$env:PYTHONPATH = "App-Backend/src;App-Backend"
$evalIndex = Join-Path $env:TEMP "shero-faq-eval"
python -m tests.rag_eval.build_index --index-dir $evalIndex
python -m tests.rag_eval.live_evaluation --index-dir $evalIndex
~~~

The build command creates a separate index in a new directory. The second
uses the project keyword, semantic and hybrid-fallback retrievers, generates
answers and asks Gemini to judge correctness, faithfulness and relevance.
It also measures retrieval and answer latency. These commands make paid API
requests where applicable. Use `--limit 2` for a small smoke test.

Running the evaluator writes `results/live/live_report.md` and
`results/live/live_results.json` for the selected index. Those outputs describe
that run only. The judge uses binary
scores and may be biased because Gemini also generates the answers. Review
the results manually before making release decisions.

## Expanded FAQ evaluation

~~~powershell
$env:PYTHONPATH = "App-Backend/src;App-Backend"
python -m tests.rag_eval.expanded_evaluation
~~~

This builds a temporary index from the 81-row FAQ CSV and runs 31 synthetic
queries through the current retrievers and LangGraph. It writes
[the expanded report](results/live/expanded_report.md) and
[detailed results](results/live/expanded_results.json). The API calls may incur cost.
The original 50 FAQs remain in the CSV. The 31 added variants copy existing
answers, with provenance in [the expansion cases](cases/faq_expansion.json). Review
these variants before using them in a customer-facing index. The shared
application index is unchanged and needs re-ingestion if the team approves
the expanded corpus.

The expanded queries are development examples, and the judge scores cover only responses with FAQ
sources. Collect independent queries and review missing routes separately.
