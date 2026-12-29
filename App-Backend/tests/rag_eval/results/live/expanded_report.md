# Expanded FAQ evaluation

Queries attempted: 31. Retrieval uses a separate evaluation index.
Keyword and semantic search use project functions. Hybrid uses semantic-first fallback. Each method is timed separately.

## Retrieval

| Method | Successful queries | Recall@1 | Recall@3 | Recall@5 | Precision@5 | MRR@5 | nDCG@5 | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| keyword | 31 | 0.242 | 0.403 | 0.468 | 0.187 | 0.591 | 0.450 | 0.025 |
| semantic | 31 | 0.468 | 0.952 | 0.984 | 0.394 | 0.962 | 0.957 | 1.543 |
| hybrid | 31 | 0.468 | 0.935 | 0.968 | 0.387 | 0.962 | 0.945 | 1.768 |

## Answer quality

FAQ-routed answers with sources: 29. Judged answers: 29.
Mean answer latency (including retrieval): 10.930 seconds.

| Metric | Mean binary judge score |
|---|---:|
| correctness | 1.000 |
| faithfulness | 1.000 |
| relevance | 1.000 |

## Answers to review

No correctness failures were flagged by the automated judge. Manual review is still recommended.

## Per-query details

See expanded_results.json for retrieved IDs, answers, scores, timings and errors.

## Limitations

Scores average successful calls only. Empty retrievals count as misses. The project hybrid retriever can silently fall back on errors, so a returned result alone does not prove semantic search succeeded. Gemini judges its own outputs, which can introduce bias. Relevance is measured against the supplied FAQ labels. The chat formatter can fall back to context on model failure. This evaluator does not distinguish that fallback from generated text.

## Dataset notes

The corpus contains 81 FAQs. The new entries are derived from existing policies and retain their source answers. Each query accepts both its original FAQ and its derived variant. These are synthetic development queries, not independent customer traffic. Overlapping policies may require additional relevance labels.

FAQ-routed responses with sources: 29/31. Responses without FAQ sources are
excluded from the judge scores.

- The estimated arrival date has passed. What should I do about the delay? (route reply)
- My refund is overdue. What should I contact support with? (route reply)
