# Additional FAQ query evaluation

Queries attempted: 10. Retrieval uses the activated project index.
Keyword and semantic search use project functions. Hybrid uses semantic-first fallback. Each method is timed separately.

## Retrieval

| Method | Successful queries | Recall@1 | Recall@3 | Recall@5 | Precision@5 | MRR@5 | nDCG@5 | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| keyword | 10 | 0.000 | 0.300 | 0.400 | 0.080 | 0.137 | 0.202 | 0.029 |
| semantic | 10 | 1.000 | 1.000 | 1.000 | 0.200 | 1.000 | 1.000 | 1.248 |
| hybrid | 10 | 1.000 | 1.000 | 1.000 | 0.200 | 1.000 | 1.000 | 1.354 |

## Answer quality

Model-generated answers: 10. Judged answers: 10.
Mean answer latency (including retrieval): 3.521 seconds.

| Metric | Mean binary judge score |
|---|---:|
| correctness | 1.000 |
| faithfulness | 1.000 |
| relevance | 1.000 |

## Answers to review

No correctness failures were flagged by the automated judge. Manual review is still recommended.

## Per-query details

See additional_results.json for retrieved IDs, answers, scores, timings and errors.

## Limitations

Scores average successful calls only. Empty retrievals count as misses. The project hybrid retriever can silently fall back on errors, so a returned result alone does not prove semantic search succeeded. Gemini judges its own outputs, which can introduce bias. The development set has one relevant FAQ per query. Stored-answer fallbacks are excluded from generation quality scores.
