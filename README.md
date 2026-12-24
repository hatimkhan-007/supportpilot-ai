# SupportPilot AI

**Intelligent Customer Support Platform**

SupportPilot AI lets a business upload its own documents, launch an AI support agent that answers customers **only from those documents**, watch the conversations, step in as a human when needed, and measure how well it is working. Many businesses can share one deployment, with strict data isolation between them.

It combines a React frontend, a FastAPI backend, Firebase Authentication, and a Retrieval-Augmented Generation (RAG) pipeline backed by ChromaDB and any OpenAI-compatible AI provider.

## Key Features

- **Workspaces:** register, create businesses, switch between them. Owners manage everything; invited support agents work only the inbox.
- **Knowledge base:** upload PDF, DOCX and TXT files. Text is extracted, cleaned, chunked, embedded and indexed per business. Failed documents show why and can be retried.
- **Grounded AI agent:** answers come only from the business's documents, with `[n]` citations and source excerpts. If nothing relevant is found, the agent says so instead of guessing (and the language model is not even called).
- **Customer chat:** a public chat page (`/chat/<business-slug>`), no account needed. Replies stream in as they are generated; conversations resume after a refresh.
- **Support inbox:** search and filter conversations, assign them, change status, reply as a person. The AI steps aside while a human handles a conversation; customers can ask for a person at any time.
- **Analytics:** conversations, AI vs human handling, AI resolution rate, answer rate, response times, daily trends, most frequent and unanswered questions, all computed from stored data.
- **Security by default:** token-verified authentication, ownership checks on every business route, tenant-scoped retrieval, upload validation, rate limiting, safe logging, security headers.

## Architecture

```text
 Browser ──► Web app (React, served by nginx) ──/api──► FastAPI ──► PostgreSQL (SQLite for development)
   │                  │                                    │  ├────► ChromaDB (vectors, per business)
   │                  └── Firebase Auth (sign-in)          │  └────► AI provider (embeddings + chat, OpenAI-compatible)
   └── Customers: /chat/<slug>  (no sign-in, no Firebase) ─┘
```

Document processing (`extract → clean → chunk → embed → index`) and answering (`embed question → retrieve → grounded prompt → LLM → sources`) are separate modules. See [docs/RAG_ARCHITECTURE.md](docs/RAG_ARCHITECTURE.md).

## Technology Stack

| Area | Technology |
|---|---|
| Frontend | React 19, Vite, React Router, Axios, Firebase Authentication |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, Firebase Admin SDK |
| Database | SQLite (development) / PostgreSQL (production), migrations with Alembic |
| AI | Any OpenAI-compatible API for embeddings and chat; ChromaDB for vectors |
| Tests | pytest (backend), Vitest + Testing Library (frontend) |

## Project Structure

```text
supportpilot-ai/
├── backend/
│   ├── app/
│   │   ├── api/         HTTP routes and authorization dependencies
│   │   ├── core/        settings, errors, rate limiting, logging and security middleware
│   │   ├── database/    engine, sessions, migration runner
│   │   ├── models/      SQLAlchemy models
│   │   ├── rag/         extraction, chunking, embeddings, LLM, vector store, retrieval, pipeline
│   │   ├── schemas/     Pydantic request/response models
│   │   └── services/    business logic (businesses, documents, chat, inbox, team, analytics)
│   ├── alembic/         database migrations
│   ├── scripts/         verify_live_ai.py
│   ├── tests/
│   └── Dockerfile
├── frontend/
│   ├── src/             pages, components, hooks, services, tests
│   ├── Dockerfile
│   └── nginx.conf
├── docs/                RAG_ARCHITECTURE.md, ANALYTICS.md, DEFINITION_OF_DONE.md
├── docker-compose.yml
└── .env.example         settings for docker compose
```

## Getting Started (local development)

Prerequisites: Python 3.10 or later and Node.js 20 or later (developed and tested on Python 3.12 and Node 22), a Firebase project (Authentication with Email/Password enabled), and, for AI answers, an API key for an OpenAI-compatible provider.

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # then edit it (see "Configuration")
```

Download a Firebase Admin SDK service-account JSON (Firebase console → Project settings → Service accounts) and save it as `backend/secrets/firebase-service-account.json`. **Never commit it.**

```bash
python -m uvicorn app.main:app --reload
```

The API is at `http://127.0.0.1:8000` (interactive docs at `/docs` in development). Database migrations are applied automatically on start-up (`AUTO_MIGRATE=true`), and they are safe for an existing database: they only add what is missing. Back up `backend/data/supportpilot.db` before upgrading if it holds data you care about.

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env               # then fill in your Firebase web app config
npm run dev
```

Open `http://localhost:5173`. `VITE_API_BASE_URL` should be `http://127.0.0.1:8000` in development.

### 3. Enable the AI

Set `LLM_API_KEY` in `backend/.env` (and `LLM_BASE_URL` / `LLM_MODEL` / `EMBEDDING_MODEL` if you do not use OpenAI's defaults). **Without a key the app still runs**, but uploaded documents are marked *failed* with a clear "AI service is not configured" message and the agent cannot answer; nothing pretends to work.

Examples:

| Provider | `LLM_BASE_URL` | `LLM_MODEL` | `EMBEDDING_MODEL` |
|---|---|---|---|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` | `text-embedding-3-small` |
| Ollama (local) | `http://localhost:11434/v1` (key: `ollama`) | `llama3.1` | `nomic-embed-text` |

Then **verify it with your real model**: `cd backend && python scripts/verify_live_ai.py` (see [Testing](#testing)).

### First use

1. Register, then **Create business**.
2. **Knowledge base** → create one → upload documents.
3. **AI agent** → ask a test question; check the answer and its sources.
4. Share the chat link shown on the business overview (`/chat/<slug>`).
5. Conversations appear in **Inbox**. Invite teammates under **Team** (they get a one-time link).

## Configuration

Backend settings are read from environment variables or `backend/.env` (see `backend/.env.example` for the complete, commented list). The most important:

| Variable | Purpose | Default |
|---|---|---|
| `FIREBASE_SERVICE_ACCOUNT_PATH` | Firebase Admin credentials (relative to `backend/`) | required |
| `DATABASE_URL` | e.g. `postgresql+psycopg://user:pw@host:5432/db` | local SQLite file |
| `ENVIRONMENT` | `production` enables HSTS and turns API docs off | `development` |
| `CORS_ORIGINS` | allowed browser origins, comma separated | localhost:5173 |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | chat model | none / OpenAI / `gpt-4o-mini` |
| `EMBEDDING_MODEL` (+ optional `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY`) | embeddings | `text-embedding-3-small` |
| `RETRIEVAL_TOP_K`, `RETRIEVAL_SIMILARITY_THRESHOLD` | how much context, how relevant it must be | `5`, `0.3` |
| `CHUNK_SIZE`, `CHUNK_OVERLAP`, `MAX_UPLOAD_SIZE_MB` | ingestion | `1000`, `200`, `10` |
| `RATE_LIMIT_*`, `TRUST_PROXY_HEADERS` | rate limiting (see below) | on, off |
| `LOG_LEVEL`, `ENABLE_DOCS` | logging, API docs | `INFO`, on in development |

Frontend settings (`frontend/.env`): `VITE_API_BASE_URL` and the six `VITE_FIREBASE_*` values. These are public client identifiers, not secrets.

## API Overview

45 operations; full, always-current reference at `/docs` (development).

| Area | Examples |
|---|---|
| Auth | `GET /api/v1/auth/me`, `GET /api/v1/workspaces` |
| Businesses | `POST/GET/PATCH/DELETE /api/v1/businesses/…` |
| Knowledge base | `…/businesses/{id}/knowledge-bases/…`, document upload, reprocess, chunk preview |
| AI agent | `…/businesses/{id}/agent/` (configuration), `…/agent/preview` |
| Inbox | `…/businesses/{id}/conversations/…` (list, search, reply, assign, hand off) |
| Team | `…/businesses/{id}/team/invites`, `POST /api/v1/team/accept` |
| Analytics | `…/businesses/{id}/analytics/overview|trends|questions/frequent|questions/unanswered` |
| Customer chat (public) | `/api/v1/public/chat/{slug}`, `…/conversations`, `…/messages`, `…/messages/stream` (SSE), `…/handoff` |

## Testing

```bash
# Backend (fast, in-memory SQLite)
cd backend && pip install -r requirements-dev.txt && python -m pytest

# Backend against a real PostgreSQL database
TEST_DATABASE_URL=postgresql+psycopg://user:pw@localhost:5432/testdb python -m pytest

# Frontend
cd frontend && npm test && npm run lint && npm run build

# Your real AI provider (uses a throwaway database; costs a few cents at most)
cd backend && python scripts/verify_live_ai.py
```

The automated tests use deterministic fake embeddings and a scripted LLM (with a real ChromaDB and a real HTTP adapter), so they prove the pipeline's behaviour (grounding, fallback, tenant isolation, streaming, permissions), **not the quality of a real model's answers**. `verify_live_ai.py` is how you check that, and it prints the similarity scores you can use to tune `RETRIEVAL_SIMILARITY_THRESHOLD` for your embedding model.

## Deployment

### Docker Compose (PostgreSQL + API + web app)

```bash
cp .env.example .env                                   # set POSTGRES_PASSWORD, LLM_API_KEY, VITE_FIREBASE_*
mkdir -p backend/secrets                               # then place firebase-service-account.json inside
docker compose up --build
```

The web app is published on port 8080 and proxies `/api` to the API over the compose network; the API and database are not exposed. Put a TLS-terminating reverse proxy or load balancer in front for production, then set `PUBLIC_URL` to your https address. Add that origin to Firebase Console → Authentication → Settings → Authorized domains.

> **Honesty note:** the Dockerfiles, `nginx.conf` and `docker-compose.yml` could not be built with Docker in the environment where this project was developed. What *was* verified: the nginx configuration (syntax, SPA fallback, caching, security headers, `/api` proxying and **incremental streaming of chat replies**) running in front of the real API; the compose file's structure; and the application on PostgreSQL 16. Run `docker compose up --build` once in a staging environment before relying on it.

### Production checklist

- `ENVIRONMENT=production` (HSTS on, API docs off) and a PostgreSQL `DATABASE_URL`.
- Run **one API process** (the default `CMD`): rate limits are held in memory and the embedded ChromaDB supports a single process. To scale out, replace the rate limiter with a shared store and run Chroma in server mode or swap the `VectorStore` implementation.
- `TRUST_PROXY_HEADERS=true` **only** behind a proxy you control (it makes client IPs come from `X-Forwarded-For`).
- Persist `/data` (uploads and vector store) and the PostgreSQL volume; back both up together.
- Keep `uvicorn --no-access-log` (the app logs safe request lines itself; uvicorn's access log prints full URLs).
- Restrict `CORS_ORIGINS` to your real origin(s).
- Pin and review dependency versions before a release (`requirements.txt` is unpinned).
- Rotate any credentials that were ever shared or committed.

## Security

- Firebase ID tokens are verified on every protected route; disabled users are rejected.
- Every business route resolves ownership (or active team membership) first; other tenants' data returns 404, so its existence is not revealed.
- Retrieval is scoped three ways: a vector collection per business, a `business_id` filter on every query, and a database re-check that the source document still exists and is ready.
- Uploads: extension + MIME allow-list, size limit enforced while streaming, content signature checks, random storage names (never the client's filename).
- Customers authenticate with an unguessable per-conversation token (only its hash is stored). Team invitations use single-use, expiring tokens delivered in the URL **fragment** so servers never see them.
- Logs contain method, route template, status, timing and a request ID, never tokens, query strings, headers, customer messages or concrete IDs. Unexpected errors return a generic 500 with a request ID.
- Rate limiting on public chat, invitations acceptance and the owner preview.
- Secrets live in environment variables; `.env` files, credentials, databases and uploads are git-ignored.

## Known Limitations

- **Real-model quality is unmeasured by the automated tests.** Run `scripts/verify_live_ai.py` with your provider.
- **No notifications:** nobody is emailed or pinged about new or pending conversations; agents see them by opening the inbox (it refreshes every 10 s). Invitations are copied manually.
- **Document processing runs inside the upload request** (fine at the default 10 MB limit; very large files with a slow provider should move to a background worker).
- **No OCR:** scanned or image-only PDFs are rejected with a clear message.
- **Single API process** (see the production checklist).
- **Question grouping in analytics is keyword-based**, so it catches rewordings but not paraphrases that share no words.
- **A hosted chat page only:** embedding the chat on third-party sites would need CORS changes and a small widget script.
- Most backend code is synchronous (SQLAlchemy sync sessions); FastAPI runs it in a thread pool.

## Documentation

- [docs/RAG_ARCHITECTURE.md](docs/RAG_ARCHITECTURE.md): pipeline, vector store choice, isolation, limitations
- [docs/ANALYTICS.md](docs/ANALYTICS.md): precise definition of every metric
- [docs/DEFINITION_OF_DONE.md](docs/DEFINITION_OF_DONE.md): status of each project requirement, with evidence

## License

MIT. See [LICENSE](LICENSE).

---

**SupportPilot AI**  
*Building smarter and more efficient customer support experiences.*
