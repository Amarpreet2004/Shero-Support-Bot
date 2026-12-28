# FAQ retrieval evaluation

Method: standalone question-only TF-IDF cosine baseline.
Corpus: 50 FAQs. Queries: 26.

## Aggregate metrics

| k | Recall@k | Precision@k | MRR@k | nDCG@k |
|---:|---:|---:|---:|---:|
| 1 | 0.692 | 0.692 | 0.692 | 0.692 |
| 3 | 0.769 | 0.256 | 0.724 | 0.736 |
| 5 | 0.769 | 0.154 | 0.724 | 0.736 |

## Query results

| Query | Expected | Retrieved (top 5) | First relevant rank |
|---|---|---|---:|
| How many days does standard shipping take? | FAQ-001 | FAQ-001, FAQ-021, FAQ-002, FAQ-019, FAQ-050 | 1 |
| How fast is express delivery? | FAQ-002 | FAQ-002, FAQ-003, FAQ-007, FAQ-001, FAQ-029 | 1 |
| How much will shipping cost at checkout? | FAQ-003 | FAQ-035, FAQ-010, FAQ-022, FAQ-012, FAQ-030 | Miss |
| Is delivery available for my Indian postal code? | FAQ-004 | FAQ-029, FAQ-005, FAQ-007, FAQ-003, FAQ-026 | Miss |
| I need to change my shipping address before dispatch | FAQ-005 | FAQ-005, FAQ-027, FAQ-016, FAQ-028, FAQ-034 | 1 |
| Where can I track my parcel with my order number? | FAQ-006 | FAQ-006, FAQ-037, FAQ-022, FAQ-024, FAQ-005 | 1 |
| My delivery is past the estimated date | FAQ-007 | FAQ-003, FAQ-011, FAQ-029, FAQ-046, FAQ-005 | Miss |
| Is weekend delivery available? | FAQ-008 | FAQ-007, FAQ-003, FAQ-029, FAQ-009, FAQ-005 | Miss |
| How many days do I have to return something? | FAQ-011 | FAQ-012, FAQ-019, FAQ-016, FAQ-020, FAQ-037 | Miss |
| How can I request a return with my order number? | FAQ-012 | FAQ-012, FAQ-030, FAQ-018, FAQ-042, FAQ-006 | 1 |
| What condition should the item be in for a return? | FAQ-013 | FAQ-013, FAQ-048, FAQ-011, FAQ-032, FAQ-014 | 1 |
| Is an opened product eligible for return? | FAQ-014 | FAQ-014, FAQ-015, FAQ-041, FAQ-011, FAQ-019 | 1 |
| I received a damaged product, how do I report it? | FAQ-015 | FAQ-015, FAQ-020, FAQ-043, FAQ-040, FAQ-012 | 1 |
| How long will my refund take after approval? | FAQ-021 | FAQ-021, FAQ-001, FAQ-002, FAQ-022, FAQ-023 | 1 |
| Which payment method receives my refund? | FAQ-022 | FAQ-034, FAQ-031, FAQ-033, FAQ-026, FAQ-046 | Miss |
| Is a refund automatically approved? | FAQ-023 | FAQ-026, FAQ-023, FAQ-024, FAQ-021, FAQ-029 | 2 |
| How do I track the status of my refund request? | FAQ-024 | FAQ-024, FAQ-037, FAQ-012, FAQ-006, FAQ-046 | 1 |
| Can I cancel an order before it ships? | FAQ-027 | FAQ-027, FAQ-018, FAQ-028, FAQ-014, FAQ-019 | 1 |
| My order already shipped, can I cancel after dispatch? | FAQ-028 | FAQ-028, FAQ-027, FAQ-018, FAQ-019, FAQ-034 | 1 |
| What should I do when my payment fails? | FAQ-032 | FAQ-032, FAQ-033, FAQ-048, FAQ-026, FAQ-037 | 1 |
| Where can I find my invoice? | FAQ-035 | FAQ-045, FAQ-022, FAQ-035, FAQ-006, FAQ-005 | 3 |
| How can I check my support ticket status? | FAQ-037 | FAQ-037, FAQ-043, FAQ-038, FAQ-006, FAQ-036 | 1 |
| Can I get a replacement for my product? | FAQ-042 | FAQ-042, FAQ-015, FAQ-048, FAQ-045, FAQ-006 | 1 |
| Can the chatbot approve a refund itself? | FAQ-046 | FAQ-046, FAQ-047, FAQ-024, FAQ-011, FAQ-021 | 1 |
| What if the chatbot cannot answer my question? | FAQ-047 | FAQ-047, FAQ-046, FAQ-026, FAQ-011, FAQ-041 | 1 |
| What does pending action mean for a decision? | FAQ-050 | FAQ-050, FAQ-048, FAQ-021, FAQ-001, FAQ-002 | 1 |

## Scope

Hand-labeled development queries measure lexical ranking only. The backend has no integrated RAG endpoint in this version. Answer correctness, faithfulness, citations and semantic retrieval remain untested. Single-label precision@k is capped at 1/k. No abstention threshold is evaluated.
