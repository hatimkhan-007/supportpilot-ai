#!/usr/bin/env python
"""Check SupportPilot's AI pipeline against YOUR configured provider.

Run from the backend/ directory with the same settings the API uses
(LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, EMBEDDING_MODEL, ... in the environment or backend/.env):

    python scripts/verify_live_ai.py

It uses a throwaway database and vector store, never your real data. It sends a few
short requests to your provider (a few cents at most with hosted models) and checks:

  1. the embedding and chat endpoints respond;
  2. questions covered by two sample documents get grounded answers with sources;
  3. an unrelated question gets the fallback message instead of an invented answer;
  4. a second, empty business cannot see the first business's documents;
  5. the reply streams in several fragments.

The automated tests use fake models; THIS script is how you confirm real-model quality.
Exit code 0 = every check passed.
"""

import io
import os
import sys
import tempfile
import time
from pathlib import Path

workdir = tempfile.mkdtemp(prefix="supportpilot-verify-")
os.environ["DATABASE_URL"] = f"sqlite:///{workdir}/verify.db"
os.environ["UPLOAD_DIR"] = f"{workdir}/uploads"
os.environ["VECTOR_STORE_PATH"] = f"{workdir}/chroma"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from starlette.datastructures import Headers, UploadFile  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.exceptions import AppError  # noqa: E402
from app.database.migrate import run_migrations  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models.user import User  # noqa: E402
from app.rag import factory  # noqa: E402
from app.rag.pipeline import answer_question, prepare_answer  # noqa: E402
from app.rag.prompt import AgentProfile  # noqa: E402
from app.rag.retrieval import retrieve  # noqa: E402
from app.schemas.business import BusinessCreate  # noqa: E402
from app.schemas.knowledge_base import KnowledgeBaseCreate  # noqa: E402
from app.services import business as business_service  # noqa: E402
from app.services import document as document_service  # noqa: E402
from app.services import knowledge_base as kb_service  # noqa: E402

DOCS = {
    "refund-policy.txt": "Refund policy: customers may request a full refund within 30 days of purchase. "
    "Refunds are paid back to the original payment method within 5 business days. A receipt is required.",
    "shipping.txt": "Shipping: standard delivery takes 3 to 5 business days within the country. "
    "Express delivery takes 1 to 2 business days and costs 15 dollars. We do not ship internationally.",
}
CHECKS = [  # (question, text the answer must contain)
    ("How long do I have to ask for a refund?", "30"),
    ("How much does express shipping cost?", "15"),
]
OFF_TOPIC = "Do you offer zebra grooming services?"

results: list[bool] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"\n        {detail}" if detail else ""))


def main() -> int:
    settings = get_settings()
    print(f"LLM:        {settings.llm_model} @ {settings.llm_base_url}")
    print(f"Embeddings: {settings.embedding_model} @ {settings.resolved_embedding_base_url}")
    print(f"Retrieval:  top_k={settings.retrieval_top_k}, similarity threshold={settings.retrieval_similarity_threshold}\n")

    try:
        started = time.perf_counter()
        vector = factory.get_embedding_provider().embed(["hello"])[0]
        check("embedding endpoint responds", len(vector) > 0, f"{len(vector)} dimensions, {time.perf_counter() - started:.2f}s")
        started = time.perf_counter()
        reply = factory.get_llm_provider().complete([{"role": "user", "content": "Reply with the single word: OK"}])
        check("chat endpoint responds", bool(reply.strip()), f"replied {reply.strip()[:40]!r} in {time.perf_counter() - started:.2f}s")
    except AppError as exc:
        print(f"FAIL  the AI provider is not usable: {exc.detail}")
        return 1

    run_migrations()
    db = SessionLocal()
    owner = User(firebase_uid="verify", email="verify@example.com")
    db.add(owner)
    db.commit()
    business = business_service.create_business(db, BusinessCreate(name="Verify Shop"), owner)
    other = business_service.create_business(db, BusinessCreate(name="Empty Shop"), owner)
    kb = kb_service.create_knowledge_base(db, business, KnowledgeBaseCreate(title="Policies"))
    for filename, text in DOCS.items():
        upload = UploadFile(io.BytesIO(text.encode()), filename=filename, headers=Headers({"content-type": "text/plain"}))
        document = document_service.create_document(db, kb, upload)
        check(f"indexed {filename}", document.status == "ready", document.error_message or f"{document.chunk_count} chunk(s)")

    profile = AgentProfile()
    print("\nRetrieval scores (what the similarity threshold is compared against):")
    for question in [q for q, _ in CHECKS] + [OFF_TOPIC]:
        top = retrieve(db, business.id, question, top_k=3, similarity_threshold=0.0)
        print(f"  {question!r}: " + ", ".join(f"{c.filename} {c.score:.2f}" for c in top))
    print()

    for question, expected in CHECKS:
        started = time.perf_counter()
        result = answer_question(db, business_id=business.id, business_name=business.name, question=question, profile=profile)
        ok = result.grounded and expected in result.answer and bool(result.sources)
        check(f"grounded answer: {question}", ok, f"{result.answer!r} sources={[s.filename for s in result.sources]} ({time.perf_counter() - started:.2f}s)")

    result = answer_question(db, business_id=business.id, business_name=business.name, question=OFF_TOPIC, profile=profile)
    check("off-topic question gets the fallback, not an invented answer", not result.grounded and result.answer == profile.fallback_message, repr(result.answer[:90]))

    result = answer_question(db, business_id=other.id, business_name=other.name, question=CHECKS[0][0], profile=profile)
    check("another business cannot see these documents", not result.grounded, repr(result.answer[:90]))

    prepared = prepare_answer(db, business_id=business.id, business_name=business.name, question=CHECKS[0][0], profile=profile)
    fragments = list(factory.get_llm_provider().stream(prepared.messages)) if prepared.messages else []
    check("reply streams in fragments", len(fragments) > 1, f"{len(fragments)} fragments")

    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    code = main()
    sys.exit(code)
