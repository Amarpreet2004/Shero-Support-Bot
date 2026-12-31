# Shero Support Bot - Backend Architecture

The FastAPI backend owns authentication, SQLite data, chat, orders, tickets and FAQ retrieval. The Streamlit application calls it over HTTP. The authoritative interactive API schema is available at `/docs` when the backend is running.

## Project structure

```text
App-Backend/
  data/
    knowledge_base/       Synthetic CSV seed data (users, orders, FAQ, conversations, messages, tickets, sessions)
    shero_support.db      Runtime SQLite database
    faq_index/            Runtime Chroma FAQ index
  scripts/
    ingest_all.py         Insert missing CSV records and initialize the FAQ index
    reset_all.py          Delete/reset SQLite data; see script before use
  src/shero_backend/
    agents/
      graph.py            Chat graph, confirmation flow and separate interrupted review graph
      supervisor.py       LLM tool binding and chat routing
      tool_definitions.py LangChain @tool definitions for supervisor requests
      llm.py, prompts.py  Model calls, response formatting and prompts
    api/
      main.py             FastAPI app, router registration, health and order routes
      routes/
        auth.py           Customer/reviewer auth and authorization dependencies
        admin.py          Admin login/session and placeholder monitor
        chat.py           Chat and customer conversation routes
        tickets.py        Customer and reviewer ticket routes
        admin_tickets.py  Admin ticket, assignment, reviewer list and audit routes
        faq_index.py      Admin FAQ indexing routes
    auth/tokens.py        Token creation, validation and hashing
    config/               Environment settings, IDs and Google client configuration
    models/               SQLAlchemy models and base metadata
    rag/ingestion/        FAQ CSV processing, embeddings and Chroma indexing
    rag/retrieval/        Semantic, keyword and hybrid FAQ retrieval
    fallbacks/            Local keyword intent classification and multi-turn fallback
    repositories/         SQLite sessions and data access for users, orders, conversations, tickets
    services/
      chat_service.py     Chat graph execution and message persistence
      conversation_service.py, conversation_summary.py
                          Customer conversation operations and server-side summaries
      order_service.py    Customer validation and owned-order lookup
      ticket_service.py   Shared ticket creation, validation and reviewer selection orchestration
    tools/                Chat graph adapters for FAQs, order lookup, tickets and legacy review
    schemas/              Package placeholder; route request models currently live in route modules
  tests/                  Backend tests; src/shero_backend/rag_eval/ contains evaluation scripts
```

The frontend layout is documented in [its architecture](../App-Frontend/ARCHITECTURE.md); setup is in the [backend README](README.md).

## API routes

Except for registration, login, refresh and health, routes require an appropriate bearer access token. Customer routes use the authenticated customer identity and enforce ownership. Reviewer and admin routes use separate role checks.

### Authentication

| Method | Route | Task | Access |
|---|---|---|---|
| POST | `/auth/register` | Register a customer account | Public |
| POST | `/auth/login` | Customer login | Public |
| POST | `/auth/refresh` | Rotate a customer refresh token | Refresh token |
| POST | `/auth/logout` | Revoke customer session | Customer |
| GET | `/auth/me` | Current customer profile | Customer |
| POST | `/auth/reviewer/login` | Reviewer login | Public |
| POST | `/auth/reviewer/refresh` | Rotate reviewer refresh token | Refresh token |
| POST | `/auth/reviewer/logout` | Revoke reviewer session | Reviewer |
| GET | `/auth/reviewer/me` | Current reviewer profile | Reviewer |
| POST | `/admin/login` | Log in with configured admin credentials | Public |
| POST | `/admin/refresh` | Rotate admin refresh token | Refresh token |
| POST | `/admin/logout` | Revoke admin session | Admin |
| GET | `/admin/monitor` | Recorded chat outcomes, intents and ticket metrics | Admin |

### Health, chat and orders

| Method | Route | Task | Access |
|---|---|---|---|
| GET | `/health` | Health check | Public |
| POST | `/chat` | Start or continue a chat; optional `stream: true` returns NDJSON events | Customer |
| GET | `/conversations` | List own conversations | Customer |
| GET | `/conversations/{conversation_id}/messages` | Read owned conversation messages | Customer |
| GET | `/conversations/{conversation_id}/intent` | Calculate the primary intent of an owned conversation | Customer |
| GET | `/conversations/{conversation_id}/summary` | Preview a masked summary; `?download=true` returns a text attachment | Customer |
| POST | `/conversations/{conversation_id}/messages` | Send follow-up; supports NDJSON streaming | Customer |
| DELETE | `/conversations/{conversation_id}` | Delete an owned conversation | Customer |
| GET | `/orders` | List owned orders | Customer |
| GET | `/orders/{order_id}` | Read one owned order | Customer |

### Customer and reviewer tickets

| Method | Route | Task | Access |
|---|---|---|---|
| POST | `/tickets` | Create a ticket from an owned conversation and optional owned order | Customer |
| GET | `/tickets` | List own tickets | Customer |
| GET | `/tickets/{ticket_id}` | Read an owned ticket and its published reply | Customer |
| GET | `/reviewer/tickets` | List queue; filter by `status` and `assignment` (`all`, `mine`, `unassigned`) | Reviewer |
| GET | `/reviewer/tickets/{ticket_id}` | View ticket and its conversation | Reviewer |
| POST | `/reviewer/tickets/{ticket_id}/publish` | Submit and publish a final decision and reply | Assigned reviewer or reviewer claiming an unassigned ticket |

Reviewer list and detail routes are available to authenticated reviewers. Final review submission atomically claims an unassigned ticket or requires the assigned reviewer, and publishes the decision and reply together. Customer responses hide decision and reply until `reply_published_at` exists. Changes are audited. Reviewer replies are exposed through ticket endpoints, not appended to chat messages.

### Administrator and FAQ index

| Method | Route | Task | Access |
|---|---|---|---|
| GET | `/admin/reviewers` | List active reviewers (ID and name) | Admin |
| GET | `/admin/tickets` | List all tickets; optional `status` and `reviewer_id` filters | Admin |
| GET | `/admin/tickets/{ticket_id}` | Inspect a ticket and summary | Admin |
| GET | `/admin/conversations/{conversation_id}/messages` | Inspect conversation messages | Admin |
| PATCH | `/admin/tickets/{ticket_id}/assign` | Assign or reassign to an active reviewer | Admin |
| PATCH | `/admin/tickets/{ticket_id}` | Update status, decision or an already-published reply | Admin |
| GET | `/admin/tickets/{ticket_id}/audit` | Read ticket audit events | Admin |
| POST | `/admin/faq-index` | Replace FAQ index with uploaded CSV content | Admin |
| POST | `/admin/faq-index/reingest` | Replace FAQ index from configured CSV | Admin |

## Chat and review graphs

The supervisor classifies the current customer message in the same model call used for routing. It binds LangChain `@tool` definitions, but the existing LangGraph nodes execute requests and supply authenticated customer context. The definitions also support direct invocation with a trusted `RunnableConfig`; customer identity is not exposed as a model argument. A direct response carries JSON intent and reply; tool calls carry an intent argument, which is removed before executing the graph node. Missing, invalid, or conflicting labels become `unknown`. For ticket confirmations, the confirmation node labels recognized yes/no replies `human_handoff`, and unrecognized replies `unknown`; closed chats also use `unknown`. Each turn resets the label. Existing messages are not backfilled. The conversation intent endpoint calculates its result on demand: `human_handoff` takes priority, followed by `complaint`, then the most frequent non-greeting intent with the most recent breaking ties. Greetings count only if there is no substantive intent. Unknown and legacy labels are ignored; the result is null if no usable label exists. Classification does not alter routing or safety rules.

The supervisor chooses a direct reply, `search_faq`, `lookup_order`, `list_orders`, or `create_ticket`. Lookup nodes flow to result formatting; a ticket request creates a customer-confirmation draft and ends the turn. On the next message the graph routes a pending draft to confirmation. Confirmation creates the ticket for the reviewer queue.

The chat graph uses an in-process `MemorySaver`, while pending ticket, closed-chat state, and failed-attempt count are also persisted on the conversation and supplied again on each turn. Recent stored messages provide follow-up context. The reviewer API is the authoritative review workflow; customer chat no longer starts the legacy interrupted review graph. The legacy graph remains available for compatibility but is not connected to the reviewer API.

When the model is unavailable, the chat service uses the incoming model-free fallback in `fallbacks/chat.py`.

Customer text is locally redacted before the graph and persistence, and a warning is added when a recognizable value is removed. The rules are conservative pattern-based detection, not a guarantee of identifying every sensitive value; pre-existing database records are not rewritten. Conversation summaries are redacted again on output. Legal threats, payment disputes, safety signals and repeated dissatisfaction trigger an immediate deterministic human-support offer. A failed tool result increments the persisted failure count even in a mixed parallel batch. A successful tool batch resets it.

FAQ replies are formatted from retrieved article data, not generated by the LLM. Each returned article must have an ID, title and answer and meet a minimum score of 0.40; semantic retrieval additionally has a 0.70 threshold, whereas TF-IDF keyword retrieval uses 0.40. Similarity scores from these methods are not calibrated probabilities and are not directly comparable. Short direct replies use backend templates rather than ungrounded generated policy text.

`GET /admin/monitor` reports recorded assistant outcomes, message-intent counts, fallback rate, ticket counts and ticket resolution rate. A successful automated answer is recorded as `answered`, not as a confirmed resolution; resolution is measured from ticket status. Historical messages without outcome or timing data are excluded from those turn metrics. New order records include a synthetic `last_event`. `init_db` creates missing tables from the current models and does not migrate existing tables. Reset the database before ingesting the seed data when the schema changes. Seed ingestion only inserts missing IDs, so existing orders are not overwritten from CSV.

## Ticket creation and states

Both the customer API and chatbot tool delegate to `ticket_service.create_ticket`. It validates the customer and conversation, checks order ownership, summarizes conversation messages, chooses an active reviewer with the fewest open tickets (ties by ID), and creates the ticket and audit records in the caller's transaction. Existing chatbot ticket IDs are reused on a compatible retry. SQLite assignment uses a transaction-scoped writer lock; if no reviewer is active, the ticket is queued and the outcome is audited.

| Status | Main workflow |
|---|---|
| `queued` | Created without an available reviewer |
| `assigned` | Created with a reviewer, or an admin assigns a queued ticket |
| `reassigned` | Admin changes an existing reviewer; this also clears `resolved_at` |
| `in_review` | Legacy or admin-set status |
| `pending_customer` | Reviewer publishes `more_information_needed` |
| `pending_action` | Reviewer publishes `refund`, `return` or `replacement` |
| `rejected` | Reviewer publishes `out_of_policy`, or admin sets it |
| `resolved` | Admin sets it after resolution |

Admins can set any status in the route's accepted list; a strict transition graph is not enforced. Reassignment also changes previously resolved or published tickets to `reassigned`, but a published reply still prevents another reviewer submission. `queued`, `assigned`, `reassigned`, `in_review`, `pending_customer`, and `pending_action` count as open workloads. Existing records are not migrated by changing seed CSVs.

## FAQ and persistence

FAQ search tries Chroma semantic retrieval, then keyword search, then returns a miss for an escalation offer. The SQLite models define `users`, user sessions, blacklisted tokens, `orders`, `conversations`, `messages`, `tickets`, and `ticket_audit`; FAQ vectors are stored in Chroma. CSV ingestion inserts missing IDs and does not overwrite existing rows. See the [project README](../README.md) before resetting data.
