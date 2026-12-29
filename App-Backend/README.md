# Backend quick start

See the [project README](../README.md) for prerequisites, configuration and database preparation. From the repository root, after setup:

### Windows PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn shero_backend.api.main:app --app-dir App-Backend/src --reload
```

### Bash (Linux/macOS)

```bash
source .venv/bin/activate
python -m uvicorn shero_backend.api.main:app --app-dir App-Backend/src --reload
```

The API creates the database table at startup and exposes `GET /health`,
`GET /orders`, and `GET /orders/{order_id}`. An unknown order returns 404.

## Authentication

Set `JWT_SECRET_KEY` in the repository-root `.env` file to a random value of at
least 32 characters. Registration accepts `user_name`, `user_email`, and
`password` (at least 8 characters). Login accepts `user_name` and `password`.
Passwords are salted and hashed with Argon2. Registration creates users with
the `user` role; callers cannot choose their role.

| Method | Route | Request / purpose |
|---|---|---|
| POST | `/auth/register` | JSON account fields; returns public user fields |
| POST | `/auth/login` | JSON login fields; returns access and refresh JWTs |
| POST | `/auth/refresh` | JSON `refresh_token`; rotates it and returns a new pair |
| POST | `/auth/logout` | Bearer access JWT; blacklists it and revokes its session |
| GET | `/auth/me` | Bearer access JWT; returns public user fields |

Normal users use `/auth/*`. Reviewers use `/auth/reviewer/login`,
`/auth/reviewer/refresh`, `/auth/reviewer/logout`, and `/auth/reviewer/me`.
There is no reviewer registration route. Each set of routes rejects credentials
from the other role.

For administrator access, set `ADMIN_USERNAME` and `ADMIN_PASSWORD` in the
repository-root `.env` file. The first successful `POST /admin/login` creates
the admin database account with an Argon2 password hash. Changing either value
in `.env` invalidates existing admin tokens; the next login updates the account
and revokes its previous sessions. `POST /admin/refresh` rotates the refresh
token, `POST /admin/logout` revokes the session, and `GET /admin/monitor` is a
protected placeholder that currently returns `{}`. There is no admin register
endpoint, and normal users and reviewers cannot use the admin routes.

JWTs use HS256. Access tokens last 6 hours and refresh tokens last 7 days.
Keep the refresh token returned at login or refresh on the client, and discard
it when logout succeeds. The server stores only its SHA-256 hash in
`user_sessions`. Logout records the access JWT and its expiry in
`blacklisted_tokens` and sets the session's `revoked_at` timestamp.

The five demo accounts in `data/knowledge_base/users.csv` retain their existing
IDs: `user1`, `user2`, `user3` have role `user`, and `reviewer1`, `reviewer2`
have role `reviewer`. Their demo passwords equal their user names. Load the
SQLite demo database with `python App-Backend/scripts/ingest_all.py`.

## Chat and conversations

These routes require a normal user's bearer access token:

| Method | Route | Purpose |
|---|---|---|
| POST | `/chat` | Start a chat, or continue one with `conversation_id` |
| GET | `/conversations` | List your conversations |
| GET | `/conversations/{id}/messages` | Load your message history |
| POST | `/conversations/{id}/messages` | Send another message to your conversation |

Send `{"message":"Where is my order?"}` to either POST route. `/chat` also
accepts an optional `conversation_id`. The response contains `conversation_id`,
`answer`, and `sources` (FAQ IDs). History includes the source IDs saved with
each assistant message. If no FAQ index is available, chat returns a human
support offer with an empty `sources` list. Conversation IDs are checked against
the signed-in user.

## Tickets

Normal users can create a ticket with `POST /tickets` using
`{"conversation_id":"...","order_id":null}`. The conversation must belong to
the caller and contain a message; an optional order must also belong to the
caller. The server builds the summary from conversation history. `GET /tickets`
lists the caller's tickets, and `GET /tickets/{ticket_id}` returns one ticket.
Draft decisions and replies stay hidden until publication.

Reviewers use `GET /reviewer/tickets?status=queued&assignment=unassigned` to
filter the queue. `assignment` can be `all`, `mine`, or `unassigned`.
`GET /reviewer/tickets/{ticket_id}` includes the ticket's conversation.
`PATCH /reviewer/tickets/{ticket_id}` accepts `decision` and/or `draft_reply`;
the first reviewer to edit an unassigned ticket claims it. Only that reviewer
can call `POST /reviewer/tickets/{ticket_id}/publish`. Publishing requires both
a decision and a nonempty reply, and makes them visible to the customer.

Administrators can list and inspect tickets with `GET /admin/tickets` and
`GET /admin/tickets/{ticket_id}`. The list accepts optional `status` and
`reviewer_id` filters. `GET /admin/conversations/{conversation_id}/messages`
loads the conversation. `PATCH /admin/tickets/{ticket_id}/assign` accepts
`{"reviewer_id":"..."}` and requires an active reviewer. An administrator can
change `status`, `decision`, or an already published `published_reply` with
`PATCH /admin/tickets/{ticket_id}`. `GET /admin/tickets/{ticket_id}/audit`
returns recorded creation, assignment, draft, publication, and admin updates.
Existing seeded tickets have no earlier audit history.

## FAQ index ingestion

Send a UTF-8 FAQ CSV to `POST /admin/faq-index` with `Content-Type: text/csv` and an admin bearer token:

```powershell
curl.exe -X POST -H "Authorization: Bearer <admin-access-token>" -H "Content-Type: text/csv" --data-binary "@App-Backend/data/knowledge_base/faq.csv" http://127.0.0.1:8000/admin/faq-index
```

The CSV needs unique, nonempty `faq_id` and `question` values, and nonempty `answer` values. The request validates the CSV, creates embeddings, and updates the shared Chroma collection directly. It returns counts when finished; there are no jobs or activation step. A new successful upload replaces the previously indexed FAQ contents. An existing job-based index is not automatically imported into the shared collection; upload the CSV again. Generating embeddings requires `GOOGLE_API_KEY`.

## Support database scripts

From the repository root, use the transactional ingestion script:

```powershell
python App-Backend/scripts/ingest_all.py
```

To delete that database, stop all processes using it and run:

```powershell
python App-Backend/scripts/reset_all.py
```

These scripts target `App-Backend/data/shero_support.db`. The current order API also uses this database.
Ingestion initializes users, sessions, and the token blacklist. It seeds users
and reviewers from CSV; the admin account is created from `.env` credentials
on first admin login. Reset removes the whole application database, including
sessions and blacklisted tokens.

FAQ services read the repository-root `.env` file. A FAQ CSV must be ingested before retrieval; generating embeddings requires a Gemini
API key.

## Database timestamp timezone

The backend stores application database timestamps as naive UTC. JWT claims and seed CSV timestamps also use UTC.

Recreate or separately migrate databases containing timestamps stored in IST before using this version; old and new values otherwise have no timezone marker to distinguish them. Stop all backend processes before resetting or recreating a database.
