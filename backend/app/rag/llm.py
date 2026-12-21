"""LLM abstraction and an OpenAI-compatible chat-completions implementation."""

import json
from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import TypedDict

import httpx

from app.core.exceptions import ProviderError
from app.rag.provider_http import build_headers, post_json, raise_for_status


class ChatMessage(TypedDict):
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMProvider(ABC):
    """Generates text from a chat transcript. Implement to plug in another LLM."""

    model: str

    @abstractmethod
    def complete(
        self, messages: list[ChatMessage], *, temperature: float = 0.1, max_tokens: int | None = None
    ) -> str:
        """Return the full assistant reply."""

    @abstractmethod
    def stream(
        self, messages: list[ChatMessage], *, temperature: float = 0.1, max_tokens: int | None = None
    ) -> Iterator[str]:
        """Yield the assistant reply incrementally as text fragments."""


class OpenAICompatibleLLM(LLMProvider):
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        max_retries: int = 2,
        backoff_seconds: float = 0.5,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._headers = build_headers(api_key)
        self._max_retries = max_retries
        self._backoff = backoff_seconds
        self._client = client or httpx.Client(timeout=timeout)

    def _payload(self, messages, temperature, max_tokens, stream: bool) -> dict:
        payload: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        return payload

    def complete(self, messages, *, temperature=0.1, max_tokens=None) -> str:
        response = post_json(
            self._client,
            self._url,
            headers=self._headers,
            payload=self._payload(messages, temperature, max_tokens, stream=False),
            max_retries=self._max_retries,
            backoff_seconds=self._backoff,
        )
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError("The AI provider returned an unexpected response") from exc
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("The AI provider returned an empty response")
        return content.strip()

    def stream(self, messages, *, temperature=0.1, max_tokens=None) -> Iterator[str]:
        # Streams are not retried: once output may have reached the user,
        # replaying the request would duplicate text.
        payload = self._payload(messages, temperature, max_tokens, stream=True)
        try:
            with self._client.stream(
                "POST", self._url, headers=self._headers, json=payload
            ) as response:
                if response.status_code >= 400:
                    response.read()
                    raise_for_status(response)
                emitted = False
                for line in response.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line.removeprefix("data:").strip()
                    if data == "[DONE]":
                        break
                    try:
                        delta = json.loads(data)["choices"][0]["delta"].get("content")
                    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                        raise ProviderError("The AI provider sent a malformed stream") from exc
                    if delta:
                        emitted = True
                        yield delta
                if not emitted:
                    raise ProviderError("The AI provider returned an empty response")
        except httpx.TimeoutException as exc:
            raise ProviderError("The AI provider timed out") from exc
        except httpx.TransportError as exc:
            raise ProviderError("The AI provider could not be reached") from exc
