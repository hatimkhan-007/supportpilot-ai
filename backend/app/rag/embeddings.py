
"""Embedding model abstraction and an OpenAI-compatible implementation."""

import math
from abc import ABC, abstractmethod

import httpx

from app.core.exceptions import ProviderError
from app.rag.provider_http import build_headers, post_json


class EmbeddingProvider(ABC):
    """Turns text into vectors."""

    model: str

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per input, in order."""

    def embed_query(self, text: str) -> list[float]:
        return self.embed([text])[0]


class OpenAICompatibleEmbeddings(EmbeddingProvider):

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        batch_size: int = 64,
        timeout: float = 60.0,
        max_retries: int = 2,
        backoff_seconds: float = 0.5,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self._url = f"{base_url.rstrip('/')}/embeddings"
        self._headers = build_headers(api_key)
        self._batch_size = batch_size
        self._max_retries = max_retries
        self._backoff = backoff_seconds
        self._client = client or httpx.Client(timeout=timeout)

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []

        for start in range(0, len(texts), self._batch_size):
            batch = texts[start:start + self._batch_size]
            vectors.extend(self._embed_batch(batch))

        return vectors

    def _embed_batch(self, batch: list[str]) -> list[list[float]]:
        response = post_json(
            self._client,
            self._url,
            headers=self._headers,
            payload={"model": self.model, "input": batch},
            max_retries=self._max_retries,
            backoff_seconds=self._backoff,
        )

        try:
            data = response.json()["data"]

            # Some providers omit the index field.
            if all("index" in item for item in data):
                data = sorted(data, key=lambda item: item["index"])

            vectors = [
                [float(value) for value in item["embedding"]]
                for item in data
            ]

        except (ValueError, KeyError, TypeError) as exc:
            raise ProviderError(
                "The embedding provider returned an unexpected response"
            ) from exc

        if (
            len(vectors) != len(batch)
            or any(
                not vector
                or not all(math.isfinite(value) for value in vector)
                for vector in vectors
            )
        ):
            raise ProviderError(
                "The embedding provider returned incomplete embeddings"
            )

        return vectors
