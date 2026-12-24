# Definition of Done: status and evidence

Each requirement from the project brief, how it is met, how it was checked, and what is **not** proven.
Status key: **Verified** (checked by automated tests and/or a real run), **Verified with test doubles** (the logic and the real HTTP/vector-store code are tested, but a fake model stands in for the AI provider), **Needs your check** (cannot be confirmed without credentials or an environment I do not have).

| # | Requirement | Status | Evidence | Caveats |
|---|---|---|---|---|
| 1 | A user can register and log in | Verified with test doubles | Frontend flow tests (validation, friendly errors, redirects, logout, password reset) with a controllable Firebase mock; backend token verification tests | Never run against a live Firebase project. Do one real registration + login in your environment. |
| 2 | A user can create and manage a business | Verified | API tests (create, list, get, update, delete, slugs, cross-user isolation); UI tests; business deletion also removes its files and vectors | |
| 3 | A business can upload its own documents | Verified | Upload tests for PDF/DOCX/TXT, type/MIME/signature/size validation, path-traversal filenames, drag-and-drop UI | |
| 4 | Documents are processed and stored | Verified | Extraction, cleaning, chunking tests; failed-document handling and retry; end-to-end run on a real database | Scanned (image-only) PDFs are rejected (no OCR). |
| 5 | Embeddings are generated and indexed | Verified with test doubles | Real ChromaDB + real HTTP adapter exercised against a local OpenAI-compatible server; indexing lifecycle tests | **Needs your check** with a real provider: `python backend/scripts/verify_live_ai.py`. |
| 6 | Customers can interact with the AI agent | Verified with test doubles | Chat API tests (sync and streaming), UI tests with a controllable stream, streaming proven incremental through nginx over real sockets | Real-model reply quality not measured. |
| 7 | AI answers are grounded in the correct business knowledge | Verified with test doubles | Threshold + fallback (LLM not called when nothing relevant), tenant isolation at three layers, stale-vector protection, prompt rules | Whether a *real* model obeys the grounding prompt, and whether the 0.3 similarity threshold suits your embedding model, needs `verify_live_ai.py`. |
| 8 | Conversation history is stored | Verified | Conversations/messages persisted with sources, grounding flag and latency; history window; resume after refresh | |
| 9 | Business owners can monitor conversations | Verified | Inbox list/search/filter/pagination/detail tests; UI tests | No push notifications; the inbox refreshes every 10 s. |
| 10 | Human handoff works | Verified | Customer-requested and agent-initiated handoff, AI silence while a human handles, hand back, resolve; customer polling picks up agent replies | |
| 11 | Analytics reflect real data | Verified | Tests with hand-computed expectations (see ANALYTICS.md); end-to-end test from real chat activity; time-zone bucketing | Metric definitions are mine; review them in ANALYTICS.md. Aggregation is in application code (fast at ~13k messages; large tenants would need rollups). |
| 12 | Authorization and business isolation work | Verified | Permission matrix tests across owner / agent / outsider / other-business agent / pending invite / removed agent for every inbox endpoint; tenant-scoped retrieval; 404 instead of 403 for foreign data | |
| 13 | Automated tests pass | Verified | Backend: 333 tests, on SQLite **and** PostgreSQL 16. Frontend: 170 tests, plus lint and a production build | Deliberate-bug ("mutation") checks were used throughout to confirm the tests can fail; several weak tests were found and fixed that way. |
| 14 | Frontend and backend integrate correctly | Verified (contract) | All 39 frontend API calls compared against the backend's OpenAPI schema: methods, paths, query parameters, body fields, required fields. nginx + API run together over real sockets | **Not** exercised in a real browser against a live Firebase project; layout and visual polish are unreviewed. |
| 15 | Setup and deployment instructions are documented | Done | `README.md`, `.env.example` files, `docker-compose.yml`, `docs/` | The Docker images were not built (no Docker in the development environment); see the README's honesty note. |

## Other requirements from the brief

| Requirement | Status |
|---|---|
| Preserve existing auth/DB; never delete the existing database or users | Met. The original user row survived every migration test; the original DB file's hash was unchanged throughout. |
| Safe migrations (Alembic), PostgreSQL-ready | Met. Five migrations, zero schema drift from the models on SQLite and PostgreSQL, tested up/down/up. |
| Provider abstractions (LLM, embeddings, vector store); no hard-coded credentials | Met. Any OpenAI-compatible API; ChromaDB behind a `VectorStore` interface; keys only from the environment. |
| Rate limiting, centralized errors, safe logging, security headers | Met. In-memory rate limiter (per process), typed error mapping, log-privacy tests, hardening tests. |
| Do not expose secrets / customer data in logs | Met and tested (tokens, query strings, headers, messages and concrete IDs never reach the app's logs). |
| Streaming responses | Met (Server-Sent Events). |
| "Use asynchronous operations where they provide real value" | **Not done.** The backend is synchronous (FastAPI runs it in a thread pool). Streaming works; high concurrency was not load-tested. |
| One professional commit per file, capitalized messages, no prefixes, no secrets in Git | Met. Audited at each phase: no commit touches more than one file, no message violates the format, no `.env`, credentials, database or upload is tracked. |

## Known gaps worth planning for

- Real-model answer quality and the similarity threshold (run `verify_live_ai.py`).
- Email/push notifications for new or pending conversations.
- Background processing for very large documents; OCR for scans.
- Multi-process deployment (shared rate limiter, server-mode vector store).
- Dependency versions are unpinned in `requirements.txt`.
- Visual review in a real browser, and one real Firebase sign-in.
