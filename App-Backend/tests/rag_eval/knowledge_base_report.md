# Knowledge-base RAG evaluation

Queries attempted: 18. Retrieval uses the activated project index.
Keyword and semantic search use project functions. Hybrid uses semantic-first fallback. Each method is timed separately.

## Dataset and coverage

- Conversations in messages.csv: 9
- Messages: 36
- Customer messages: 18
- FAQ-labelled pairs evaluated: 18
- Customer messages skipped: 0
- Exact normalized FAQ-question matches: 3

Queries are copied from the knowledge base. Labels come from the following assistant message's FAQ references. These are existing example conversations, and may overlap with FAQ wording. This is an in-corpus check, not an independent held-out test. Each query is evaluated without conversation history. Order, ticket and other non-FAQ replies are excluded.

## Retrieval

| Method | Successful queries | Recall@1 | Recall@3 | Recall@5 | Precision@5 | MRR@5 | nDCG@5 | Mean seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| keyword | 18 | 0.833 | 0.889 | 0.889 | 0.178 | 0.861 | 0.868 | 0.061 |
| semantic | 18 | 0.944 | 1.000 | 1.000 | 0.200 | 0.972 | 0.979 | 1.500 |
| hybrid | 18 | 0.944 | 1.000 | 1.000 | 0.200 | 0.972 | 0.979 | 1.538 |

## Answer quality

Model-generated answers: 18. Judged answers: 18.
Mean answer latency (including retrieval): 3.667 seconds.

| Metric | Mean binary judge score |
|---|---:|
| correctness | 1.000 |
| faithfulness | 1.000 |
| relevance | 1.000 |

## Answers to review

No correctness failures were flagged by the automated judge. Manual review is
still recommended.


## Per-query details

See knowledge_base_results.json for retrieved IDs, answers, scores, timings and errors.

## Limitations

Scores average successful calls only. Empty retrievals count as misses. The project hybrid retriever can silently fall back on errors, so a returned result alone does not prove semantic search succeeded. Gemini judges its own outputs, which can introduce bias. Labels come from the next assistant reply and may contain errors. Stored-answer fallbacks are excluded from generation quality scores.

## Semantic top-rank disagreements

- Does asking here automatically approve my refund? Expected FAQ-023, first result FAQ-046.

Both FAQs discuss human refund approval. A different FAQ can still provide a
valid answer. Review overlapping policies and labels before treating every
disagreement as an error.
