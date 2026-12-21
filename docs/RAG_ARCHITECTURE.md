# RAG Architecture

SupportPilot AI answers customer questions strictly from each business's own
uploaded documents (Retrieval-Augmented Generation).

## Pipeline

```
Ingestion (on upload / reprocess)            Answering (per customer question)
---------------------------------            ----------------------------------
file -> validate -> store on disk            question (+ previous question)
  -> extract text (PDF/DOCX/TXT)               -> embed question
  -> clean + normalise                         -> vector search in THIS business only
  -> chunk (size/overlap, boundary aware)      -> drop hits below similarity threshold
  -> embed chunks (batched)                    -> drop hits whose document is gone / not ready
  -> upsert vectors to the vector store        -> nothing left?  return the fallback message
  -> save chunks + status "ready" (one commit)    (the LLM is NOT called)
                                               -> build grounded prompt with numbered passages
                                               -> LLM -> answer + [n] citations
                                               -> return answer, grounded flag, sources
```

Code lives in `backend/app/rag/`: `extraction`, `text_cleaning`, `chunking`
(ingestion); `embeddings`, `llm`, `vector_store`, `chroma_store`, `factory`
(replaceable infrastructure); `indexing`, `retrieval`, `prompt`, `pipeline`
(orchestration). Document processing and answer generation are separate
modules and never call each other.

## Choices

| Concern | Default | Why | How to replace |
|---|---|---|---|
| Vector store | **ChromaDB** (embedded, persisted to `VECTOR_STORE_PATH`) | No extra service to run for an MVP, cosine similarity, metadata filtering, trivial local setup | Implement `VectorStore` (4 methods) and return it from `factory.get_vector_store()`, e.g. pgvector or Qdrant |
| Embeddings | Any **OpenAI-compatible** `/embeddings` API | One interface covers OpenAI, Azure-style proxies, Groq-hosted, Ollama, vLLM, LM Studio | Implement `EmbeddingProvider` |
| LLM | Any **OpenAI-compatible** `/chat/completions` API (streaming supported) | Same as above | Implement `LLMProvider` |

No credentials are defaulted. With no `LLM_API_KEY` configured, documents fail
to index with a clear "not configured" message and the preview endpoint returns
HTTP 503. Nothing pretends to work.

## Tenant isolation (three layers)

1. One Chroma collection per business (`biz<id>_<model>`).
2. Every query also filters on a `business_id` metadata field that callers
   cannot override.
3. Retrieved hits are re-checked against the database: the document must exist,
   belong to the business and be `ready`. A stale vector can never be served.

## Anti-hallucination measures

* Similarity threshold (`RETRIEVAL_SIMILARITY_THRESHOLD`): unrelated questions
  retrieve nothing, and in that case the LLM is never called.
* The prompt restricts the model to the numbered passages, defines an exact
  fallback reply, treats passage and customer text as data rather than
  instructions, and requires `[n]` citations. Owner guidance is added before the
  hard rules so it cannot override them.
* Responses report `grounded: false` and no sources when the model itself says
  the passages do not answer the question.
* Only the passages actually cited are returned as sources.

## Consistency guarantees

* Embeddings are computed before any database write (no DB transaction is held
  open during network calls).
* Vectors are written before the final commit, so a `ready` document always has
  vectors. Any failure marks the document `failed` with a readable reason and
  removes its vectors.
* Deleting a document, knowledge base or business removes vectors first; if the
  vector store is unavailable the deletion fails (HTTP 503) rather than leaving
  deleted content searchable.

## Known limitations

* **Changing `EMBEDDING_MODEL`** creates a new, empty vector namespace. Existing
  documents must be reprocessed (`POST .../documents/{id}/reprocess`). Old
  vectors are removed when the document or business is deleted.
* Embedded Chroma is intended for a single API process. For multi-worker or
  multi-host deployments use Chroma's server mode or another `VectorStore`
  implementation.
* Document processing currently runs inside the upload request. Very large
  documents with slow embedding providers should move to a background worker.
* Scanned / image-only PDFs have no text layer and are rejected (no OCR).
* The default similarity threshold (0.3) suits typical OpenAI-style embeddings;
  tune it per model.
* Retrieval quality and answer quality with a real provider have not been
  measured; the automated tests use a deterministic hashing embedder and a
  scripted LLM, plus a local OpenAI-compatible server to verify the HTTP paths.
