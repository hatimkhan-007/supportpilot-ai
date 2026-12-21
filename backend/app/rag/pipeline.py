"""Answer generation: retrieval -> grounded prompt -> LLM -> sources.

Split into ``prepare_answer`` (retrieval + prompt) and ``finalize_answer``
(post-processing) so the chat layer can stream the LLM output in between.
"""

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.rag import factory
from app.rag.llm import ChatMessage
from app.rag.prompt import AgentProfile, build_messages, select_context
from app.rag.retrieval import RetrievedChunk, retrieve

_CITATION = re.compile(r"\[(\d+)\]")
_SNIPPET_CHARS = 300
MAX_QUESTION_CHARS = 2000


@dataclass(frozen=True)
class RagSource:
    ref: int  # the [n] number used in the answer text
    document_id: int
    filename: str
    chunk_index: int
    snippet: str
    score: float


@dataclass(frozen=True)
class RagAnswer:
    answer: str
    grounded: bool  # False when the knowledge base could not answer
    sources: list[RagSource]


@dataclass(frozen=True)
class PreparedAnswer:
    """Result of the retrieval phase. ``messages`` is None when nothing relevant was found."""

    chunks: list[RetrievedChunk]
    messages: list[ChatMessage] | None
    profile: AgentProfile


def build_retrieval_query(question: str, history: list[ChatMessage] | None) -> str:
    """Make short follow-ups ("how much is it?") retrievable by adding the
    customer's previous question as context."""
    previous = next(
        (m["content"] for m in reversed(history or []) if m["role"] == "user" and m["content"].strip()),
        "",
    )
    return f"{previous}\n{question}".strip() if previous else question


def prepare_answer(
    db: Session,
    *,
    business_id: int,
    business_name: str,
    question: str,
    profile: AgentProfile,
    history: list[ChatMessage] | None = None,
) -> PreparedAnswer:
    question = question.strip()[:MAX_QUESTION_CHARS]
    retrieved = retrieve(db, business_id, build_retrieval_query(question, history))
    chunks = select_context(retrieved, get_settings().max_context_chars)
    if not chunks:
        return PreparedAnswer(chunks=[], messages=None, profile=profile)
    messages = build_messages(question, chunks, profile, business_name, history)
    return PreparedAnswer(chunks=chunks, messages=messages, profile=profile)


def _to_sources(chunks: list[RetrievedChunk], refs: list[int]) -> list[RagSource]:
    return [
        RagSource(
            ref=ref,
            document_id=chunks[ref - 1].document_id,
            filename=chunks[ref - 1].filename,
            chunk_index=chunks[ref - 1].chunk_index,
            snippet=chunks[ref - 1].text[:_SNIPPET_CHARS],
            score=round(chunks[ref - 1].score, 4),
        )
        for ref in refs
    ]


def fallback_answer(profile: AgentProfile) -> RagAnswer:
    return RagAnswer(answer=profile.fallback_message, grounded=False, sources=[])


def finalize_answer(prepared: PreparedAnswer, llm_text: str) -> RagAnswer:
    """Turn raw LLM output into an answer with the sources it actually used."""
    text = llm_text.strip()
    if prepared.profile.fallback_message.strip() in text:
        # The model itself reported that the passages don't answer the question.
        return fallback_answer(prepared.profile)

    cited = sorted(
        {int(n) for n in _CITATION.findall(text) if 1 <= int(n) <= len(prepared.chunks)}
    )
    refs = cited or list(range(1, len(prepared.chunks) + 1))
    return RagAnswer(answer=text, grounded=True, sources=_to_sources(prepared.chunks, refs))


def answer_question(
    db: Session,
    *,
    business_id: int,
    business_name: str,
    question: str,
    profile: AgentProfile,
    history: list[ChatMessage] | None = None,
) -> RagAnswer:
    """Answer ``question`` from the business's knowledge base.

    When retrieval finds nothing relevant the LLM is *not* called: the
    configured fallback message is returned, so the model has no opportunity
    to invent business information.
    """
    prepared = prepare_answer(
        db,
        business_id=business_id,
        business_name=business_name,
        question=question,
        profile=profile,
        history=history,
    )
    if prepared.messages is None:
        return fallback_answer(profile)
    llm_text = factory.get_llm_provider().complete(prepared.messages)
    return finalize_answer(prepared, llm_text)
