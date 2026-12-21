"""Shared HTTP plumbing for OpenAI-compatible AI providers."""

import logging
import time

import httpx

from app.core.exceptions import ProviderError

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def build_headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def raise_for_status(response: httpx.Response) -> None:
    """Map provider HTTP errors to a safe ``ProviderError``.

    Response bodies are deliberately not included: they can echo prompts,
    which may contain customer data.
    """
    if response.status_code < 400:
        return
    code = response.status_code
    if code in (401, 403):
        message = "The AI provider rejected the credentials"
    elif code == 404:
        message = "The AI provider endpoint or model was not found"
    elif code == 429:
        message = "The AI provider rate limit was reached. Please try again shortly"
    else:
        message = f"The AI provider returned an error (HTTP {code})"
    raise ProviderError(message)


def post_json(
    client: httpx.Client,
    url: str,
    *,
    headers: dict[str, str],
    payload: dict,
    max_retries: int,
    backoff_seconds: float = 0.5,
) -> httpx.Response:
    """POST ``payload`` and retry transient failures with exponential backoff."""
    attempt = 0
    while True:
        try:
            response = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            failure: ProviderError = ProviderError("The AI provider timed out")
            cause: Exception = exc
        except httpx.TransportError as exc:
            failure = ProviderError("The AI provider could not be reached")
            cause = exc
        else:
            if response.status_code not in _RETRYABLE_STATUS:
                raise_for_status(response)
                return response
            try:
                raise_for_status(response)
            except ProviderError as exc:
                failure, cause = exc, exc

        if attempt >= max_retries:
            raise failure from cause
        logger.warning("Transient AI provider failure (attempt %d), retrying", attempt + 1)
        time.sleep(backoff_seconds * (2**attempt))
        attempt += 1
