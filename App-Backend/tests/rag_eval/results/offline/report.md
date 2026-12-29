# FAQ retrieval evaluation

Method: standalone question-only TF-IDF cosine baseline.
Corpus: 81 FAQs. Queries: 26.

## Aggregate metrics

| k | Recall@k | Precision@k | MRR@k | nDCG@k |
|---:|---:|---:|---:|---:|
| 1 | 0.577 | 0.577 | 0.577 | 0.577 |
| 3 | 0.731 | 0.244 | 0.654 | 0.674 |
| 5 | 0.769 | 0.154 | 0.662 | 0.689 |

## Query results

| Query | Expected | Retrieved (top 5) | First relevant rank |
|---|---|---|---:|
| How many days does standard shipping take? | FAQ-001 | FAQ-001, FAQ-021, FAQ-061, FAQ-002, FAQ-051 | 1 |
| How fast is express delivery? | FAQ-002 | FAQ-002, FAQ-052, FAQ-003, FAQ-007, FAQ-001 | 1 |
| How much will shipping cost at checkout? | FAQ-003 | FAQ-053, FAQ-035, FAQ-010, FAQ-022, FAQ-060 | Miss |
| Is delivery available for my Indian postal code? | FAQ-004 | FAQ-054, FAQ-052, FAQ-005, FAQ-029, FAQ-026 | Miss |
| I need to change my shipping address before dispatch | FAQ-005 | FAQ-055, FAQ-005, FAQ-027, FAQ-056, FAQ-051 | 2 |
| Where can I track my parcel with my order number? | FAQ-006 | FAQ-006, FAQ-037, FAQ-022, FAQ-024, FAQ-053 | 1 |
| My delivery is past the estimated date | FAQ-007 | FAQ-003, FAQ-005, FAQ-052, FAQ-029, FAQ-011 | Miss |
| Is weekend delivery available? | FAQ-008 | FAQ-058, FAQ-007, FAQ-003, FAQ-052, FAQ-009 | Miss |
| How many days do I have to return something? | FAQ-011 | FAQ-061, FAQ-012, FAQ-019, FAQ-069, FAQ-016 | Miss |
| How can I request a return with my order number? | FAQ-012 | FAQ-012, FAQ-030, FAQ-077, FAQ-061, FAQ-006 | 1 |
| What condition should the item be in for a return? | FAQ-013 | FAQ-013, FAQ-063, FAQ-048, FAQ-066, FAQ-011 | 1 |
| Is an opened product eligible for return? | FAQ-014 | FAQ-064, FAQ-014, FAQ-061, FAQ-015, FAQ-080 | 2 |
| I received a damaged product, how do I report it? | FAQ-015 | FAQ-015, FAQ-020, FAQ-043, FAQ-040, FAQ-065 | 1 |
| How long will my refund take after approval? | FAQ-021 | FAQ-021, FAQ-001, FAQ-002, FAQ-071, FAQ-022 | 1 |
| Which payment method receives my refund? | FAQ-022 | FAQ-072, FAQ-034, FAQ-031, FAQ-033, FAQ-026 | Miss |
| Is a refund automatically approved? | FAQ-023 | FAQ-072, FAQ-023, FAQ-026, FAQ-067, FAQ-071 | 2 |
| How do I track the status of my refund request? | FAQ-024 | FAQ-024, FAQ-037, FAQ-006, FAQ-012, FAQ-056 | 1 |
| Can I cancel an order before it ships? | FAQ-027 | FAQ-077, FAQ-027, FAQ-028, FAQ-018, FAQ-080 | 2 |
| My order already shipped, can I cancel after dispatch? | FAQ-028 | FAQ-028, FAQ-027, FAQ-078, FAQ-051, FAQ-019 | 1 |
| What should I do when my payment fails? | FAQ-032 | FAQ-032, FAQ-076, FAQ-079, FAQ-070, FAQ-033 | 1 |
| Where can I find my invoice? | FAQ-035 | FAQ-045, FAQ-080, FAQ-022, FAQ-053, FAQ-035 | 5 |
| How can I check my support ticket status? | FAQ-037 | FAQ-037, FAQ-056, FAQ-038, FAQ-081, FAQ-006 | 1 |
| Can I get a replacement for my product? | FAQ-042 | FAQ-042, FAQ-015, FAQ-053, FAQ-045, FAQ-006 | 1 |
| Can the chatbot approve a refund itself? | FAQ-046 | FAQ-046, FAQ-047, FAQ-024, FAQ-071, FAQ-076 | 1 |
| What if the chatbot cannot answer my question? | FAQ-047 | FAQ-047, FAQ-046, FAQ-026, FAQ-041, FAQ-032 | 1 |
| What does pending action mean for a decision? | FAQ-050 | FAQ-050, FAQ-048, FAQ-021, FAQ-001, FAQ-002 | 1 |

## Scope

Hand-labeled development queries measure lexical ranking only. This baseline does not measure the project semantic retriever or generated answers. See ../live/expanded_report.md for the current live evaluation. Each query has one original FAQ label. A derived FAQ with the same answer can count as a miss, so these scores may understate relevant retrieval. Single-label precision@k is capped at 1/k. No abstention threshold is evaluated.
