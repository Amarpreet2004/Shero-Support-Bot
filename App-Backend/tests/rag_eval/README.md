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
in the test folder because this version has no implemented RAG retriever.
It requires no API keys or third-party packages.

- Recall@k measures the fraction of labeled relevant FAQs retrieved.
- Precision@k measures relevant results divided by k, including empty slots.
- MRR@k averages the reciprocal rank of the first relevant result.
- nDCG@k discounts lower-ranked relevant results and normalizes by ideal ranking.

Each query has one label, so precision@k cannot exceed 1/k. The hand-labeled
development set and regression floor are preliminary. Review and expand the
labels before using scores for release decisions.

## Limitations

The current backend has no RAG query endpoint. These scores characterize the
reference lexical retriever. Semantic retrieval, generated answers, faithfulness,
citations, abstention and end-to-end chat require separate evaluation after
integration.
