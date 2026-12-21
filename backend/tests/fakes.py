"""Deterministic test doubles for the external AI services.

``HashingEmbedder`` is a real (if crude) embedding model: texts that share
vocabulary get high cosine similarity. It lets tests exercise the genuine
vector store and retrieval maths without any network or API key.
"""

import hashlib
import math
import re
from collections.abc import Callable, Iterator

from app.core.exceptions import ProviderError
from app.rag.embeddings import EmbeddingProvider
from app.rag.llm import ChatMessage, LLMProvider

DIMENSIONS = 256
STOPWORDS = frozenset(
    "a an the is are was were be do does did i you we it my your our to of for in on at and or "
    "what how when where who can could would should will with about this that me us".split()
)


class HashingEmbedder(EmbeddingProvider):
    model = "test-hashing-embedder"

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vector(t) for t in texts]

    @staticmethod
    def _vector(text: str) -> list[float]:
        vector = [0.0] * DIMENSIONS
        words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]
        for word in words or ["__empty__"]:
            bucket = int(hashlib.md5(word.encode()).hexdigest(), 16) % DIMENSIONS
            vector[bucket] += 1.0
        norm = math.sqrt(sum(x * x for x in vector))
        return [x / norm for x in vector]


class FailingEmbedder(EmbeddingProvider):
    model = "failing"

    def embed(self, texts):
        raise ProviderError("The AI provider timed out")


class ScriptedLLM(LLMProvider):
    """Returns ``reply`` (a string or a function of the messages) and records calls."""

    model = "test-llm"

    def __init__(self, reply: str | Callable[[list[ChatMessage]], str] = "Scripted answer [1]") -> None:
        self._reply = reply
        self.calls: list[list[ChatMessage]] = []

    def _text(self, messages: list[ChatMessage]) -> str:
        self.calls.append(messages)
        return self._reply(messages) if callable(self._reply) else self._reply

    def complete(self, messages, *, temperature=0.1, max_tokens=None) -> str:
        return self._text(messages)

    def stream(self, messages, *, temperature=0.1, max_tokens=None) -> Iterator[str]:
        text = self._text(messages)
        for word in re.findall(r"\S+\s*", text):
            yield word
