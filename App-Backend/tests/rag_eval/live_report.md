# Live RAG evaluation

Queries attempted: 26. Retrieval uses the activated project index.
Keyword and semantic search use project functions. Hybrid uses semantic-first fallback. Each method is timed separately.

## Retrieval

| Method | Successful queries | Recall@1 | Recall@3 | Recall@5 | Precision@5 | MRR@5 | nDCG@5 | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| keyword | 26 | 0.692 | 0.769 | 0.846 | 0.169 | 0.748 | 0.772 | 0.038 |
| semantic | 26 | 0.923 | 1.000 | 1.000 | 0.200 | 0.962 | 0.972 | 1.811 |
| hybrid | 26 | 0.923 | 1.000 | 1.000 | 0.200 | 0.962 | 0.972 | 1.827 |

## Answer quality

Model-generated answers: 26. Judged answers: 26.
Mean answer latency (including retrieval): 3.811 seconds.

| Metric | Mean binary judge score |
|---|---:|
| correctness | 0.923 |
| faithfulness | 1.000 |
| relevance | 1.000 |

## Answers to review

- How many days do I have to return something? (sources: FAQ-019)
- Can I cancel an order before it ships? (sources: FAQ-028)

## Per-query details

See live_results.json for retrieved IDs, answers, scores, timings and errors.

## Limitations

Scores average successful calls only. Empty retrievals count as misses. The project hybrid retriever can silently fall back on errors, so a returned result alone does not prove semantic search succeeded. Gemini judges its own outputs, which can introduce bias. The development set has one relevant FAQ per query. Stored-answer fallbacks are excluded from generation quality scores.
