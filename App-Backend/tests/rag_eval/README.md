# Offline FAQ retrieval evaluation

Run from the repository root with Python 3.11 or newer.

~~~powershell
python App-Backend/tests/rag_eval/evaluate.py
python -m unittest discover -s App-Backend/tests -p test_evaluation.py -v
~~~

The runner writes [report.md](report.md). The tests check labels, metric math,
empty queries, exact matching and an initial Recall@3 regression floor of 0.70.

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
python -m tests.rag_eval.build_index
python -m tests.rag_eval.live_evaluation
~~~

The first command builds and activates an index if none is active. The second
uses the project keyword, semantic and hybrid-fallback retrievers, generates
answers and asks Gemini to judge correctness, faithfulness and relevance.
It also measures retrieval and answer latency. These commands make paid API
requests where applicable. Use `--limit 2` for a small smoke test.

See [live_report.md](live_report.md) for averages and
[live_results.json](live_results.json) for individual queries and errors.
Running the evaluator again replaces those two outputs. The judge uses binary
scores and may be biased because Gemini also generates the answers. Review
the results manually before making release decisions.

## Evaluation from the knowledge base

~~~powershell
$env:PYTHONPATH = "App-Backend/src;App-Backend"
python -m tests.rag_eval.knowledge_base_evaluation
~~~

This reads customer messages from `messages.csv` and uses the following
assistant reply's FAQ IDs as labels. It evaluates against the active FAQ index.
See [knowledge_base_report.md](knowledge_base_report.md) and
[knowledge_base_results.json](knowledge_base_results.json).

The queries are existing project examples. They may resemble the indexed FAQs,
and the reply labels and Gemini judgments need independent review. This run
evaluates individual FAQ turns without chat history. Collect fresh,
independently labeled questions to measure generalization.

## Additional FAQ queries

~~~powershell
$env:PYTHONPATH = "App-Backend/src;App-Backend"
python -m tests.rag_eval.additional_evaluation
~~~

This runs the ten queries in `additional_cases.json` against the active index
and writes [additional_report.md](additional_report.md) and
[additional_results.json](additional_results.json). It uses live Gemini requests.
The queries are newly written for this evaluation and share topics with the FAQ
corpus. They provide a small development check. Independent customer queries
are still needed to assess generalization.

The active index is stored locally and ignored by Git. If another developer has
no active index, they can run `python -m tests.rag_eval.build_index` with the
same environment and a configured Google API key.
